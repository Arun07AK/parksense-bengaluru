"""
forecast.py — Stage 4 of the ParkSense Bengaluru pipeline (PS1).

Predictive risk-window layer. For each hotspot we learn WHEN illegal parking
is most likely, so enforcement can be scheduled proactively instead of guessed.

Approach: build a (hotspot x hour x day-of-week) panel of historical violation
counts, train a LightGBM regressor on log1p(count) with cyclical time features
+ hotspot context (impact, severity, station volume), and predict the expected
violation intensity for every (hotspot, hour, dow) slot. The top slots per
hotspot become its recommended patrol windows.

Why a model and not just the raw histogram: the model smooths sparse cells,
borrows strength across similar hotspots, and yields a calibrated intensity
surface we can rank. We validate it against one city-wide mean; baselines.py
compares it with harder rules.

Output: cache/risk_windows.parquet  (hotspot_id, hour, dow, pred_intensity)

Run:  python3 forecast.py   (after impact.py)
"""

import os

import numpy as np
import pandas as pd
import lightgbm as lgb
from sklearn.metrics import mean_absolute_error

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache")
VIOL = os.path.join(CACHE, "violations.parquet")
SCORES = os.path.join(CACHE, "hotspot_scores.parquet")
OUT = os.path.join(CACHE, "risk_windows.parquet")

SEED = 42
GRID = 0.001


def assign_hotspot(df, hot):
    """Nearest-centroid hotspot assignment (same as impact.py)."""
    vlat, vlon = df["latitude"].to_numpy(), df["longitude"].to_numpy()
    hlat, hlon = hot["lat"].to_numpy(), hot["lon"].to_numpy()
    out = np.empty(len(df), dtype=np.int32)
    CH = 20000
    cosf = np.cos(np.radians(13.0))
    for s in range(0, len(df), CH):
        e = min(s + CH, len(df))
        dlat = vlat[s:e, None] - hlat[None, :]
        dlon = (vlon[s:e, None] - hlon[None, :]) * cosf
        out[s:e] = (dlat * dlat + dlon * dlon).argmin(axis=1)
    return out


def main():
    df = pd.read_parquet(VIOL)
    hot = pd.read_parquet(SCORES).reset_index(drop=True)
    print(f"[load] {len(df):,} violations, {len(hot):,} hotspots")

    df["h_idx"] = assign_hotspot(df, hot)
    hot_meta = hot.reset_index().rename(columns={"index": "h_idx"})

    # --- build (hotspot x hour x dow) panel of counts ---------------------
    n_days = df["date"].nunique()
    panel = (
        df.groupby(["h_idx", "hour", "dow"])
        .size().rename("count").reset_index()
    )
    # complete the grid so zero-violation slots exist (real "low risk" signal)
    full = pd.MultiIndex.from_product(
        [range(len(hot)), range(24), range(7)],
        names=["h_idx", "hour", "dow"]).to_frame(index=False)
    panel = full.merge(panel, on=["h_idx", "hour", "dow"], how="left")
    panel["count"] = panel["count"].fillna(0.0)
    # normalise to per-day rate (data spans ~n_days, dow appears ~n_days/7 times)
    panel["rate"] = panel["count"] / max(1, n_days / 7.0)
    print(f"[panel] {len(panel):,} (hotspot x hour x dow) slots over {n_days} days")

    # --- features ---------------------------------------------------------
    panel = panel.merge(
        hot_meta[["h_idx", "impact_score", "severity", "wvolume",
                  "rush_share", "c_junction"]], on="h_idx", how="left")
    panel["hr_sin"] = np.sin(2 * np.pi * panel["hour"] / 24)
    panel["hr_cos"] = np.cos(2 * np.pi * panel["hour"] / 24)
    panel["dow_sin"] = np.sin(2 * np.pi * panel["dow"] / 7)
    panel["dow_cos"] = np.cos(2 * np.pi * panel["dow"] / 7)
    panel["is_weekend"] = (panel["dow"] >= 5).astype(int)
    panel["log_wvol"] = np.log1p(panel["wvolume"])

    feats = ["hour", "hr_sin", "hr_cos", "dow_sin", "dow_cos", "is_weekend",
             "impact_score", "severity", "log_wvol", "rush_share",
             "c_junction", "h_idx"]
    y = np.log1p(panel["rate"].to_numpy())

    # --- validation: split by hotspot so we test generalisation ----------
    rng = np.random.default_rng(SEED)
    holdout = set(rng.choice(len(hot), size=max(1, len(hot) // 5),
                             replace=False).tolist())
    is_val = panel["h_idx"].isin(holdout).to_numpy()
    Xtr, ytr = panel.loc[~is_val, feats], y[~is_val]
    Xva, yva = panel.loc[is_val, feats], y[is_val]

    model = lgb.LGBMRegressor(
        n_estimators=400, learning_rate=0.05, num_leaves=31,
        min_child_samples=40, subsample=0.8, colsample_bytree=0.8,
        random_state=SEED, n_jobs=-1, verbose=-1)
    model.fit(Xtr, ytr, categorical_feature=["h_idx"])

    pred_va = model.predict(Xva)
    # baseline: held-out hotspots have no mean in the training data, so every
    # one of them gets the same city-wide mean
    base = panel.loc[~is_val].groupby("h_idx")["rate"].mean()
    base_pred = np.log1p(panel.loc[is_val, "h_idx"].map(base)
                         .fillna(panel.loc[~is_val, "rate"].mean()).to_numpy())
    mae_model = mean_absolute_error(yva, pred_va)
    mae_base = mean_absolute_error(yva, base_pred)
    print(f"[valid] held out {len(holdout)} hotspots | "
          f"LightGBM MAE(log-rate)={mae_model:.4f}  "
          f"naive-mean MAE={mae_base:.4f}  "
          f"(model {'<' if mae_model < mae_base else '>='} baseline)")

    # --- refit on all data, predict every slot ----------------------------
    model.fit(panel[feats], y, categorical_feature=["h_idx"])
    panel["pred_rate"] = np.expm1(model.predict(panel[feats])).clip(min=0)
    # intensity 0-100 per hotspot (relative risk across its own week)
    panel["pred_intensity"] = (
        panel.groupby("h_idx")["pred_rate"]
        .transform(lambda s: 100 * s / s.max() if s.max() > 0 else 0)
        .round(1))

    out = panel.merge(hot_meta[["h_idx", "hotspot_id"]], on="h_idx")[
        ["hotspot_id", "hour", "dow", "pred_rate", "pred_intensity"]]
    out.to_parquet(OUT, index=False)

    # feature importance (talking point for the deck)
    imp = pd.Series(model.feature_importances_, index=feats).sort_values(
        ascending=False)
    print(f"\n[done] wrote {OUT}: {len(out):,} predicted risk slots")
    print("\n[feature importance]")
    print(imp.head(8).to_string())
    print("\n[example: top-3 risk windows for top hotspot]")
    top_h = hot.iloc[0]["hotspot_id"]
    ex = out[out["hotspot_id"] == top_h].sort_values(
        "pred_intensity", ascending=False).head(3)
    dows = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    for _, r in ex.iterrows():
        print(f"  {top_h}: {dows[int(r['dow'])]} {int(r['hour']):02d}:00 "
              f"-> intensity {r['pred_intensity']:.0f}")


if __name__ == "__main__":
    main()
