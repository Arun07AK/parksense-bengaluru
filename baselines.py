"""
baselines.py — how good is the risk forecast compared with simple rules?

Prints the comparison quoted in README.md. Reads cache/, writes nothing.

1. The test forecast.py uses: 51 hotspots kept out of training, same dates.
2. The use the plan is made for: learn from early dates, score later ones.

Every figure is the mean absolute error of log1p(violation rate); lower is better.

Run:  python3 baselines.py   (after impact.py; takes a few minutes)
"""

import os

import lightgbm as lgb
import numpy as np
import pandas as pd

CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache")
SEED = 42
SLOT = ["hour", "dow"]
TIME_FEATS = ["hour", "hr_sin", "hr_cos", "dow_sin", "dow_cos", "is_weekend"]


def assign_hotspot(df, hot):
    """Nearest-centroid hotspot assignment (same as impact.py and forecast.py)."""
    cosf = np.cos(np.radians(13.0))
    out = []
    for s in range(0, len(df), 20000):
        part = df.iloc[s:s + 20000]
        dlat = part["latitude"].to_numpy()[:, None] - hot["lat"].to_numpy()
        dlon = (part["longitude"].to_numpy()[:, None] - hot["lon"].to_numpy()) * cosf
        out.append((dlat * dlat + dlon * dlon).argmin(axis=1))
    return np.concatenate(out)


def make_panel(df, n_hot):
    """Violation rate for every (hotspot, hour, day of week), zeros included."""
    slots = pd.MultiIndex.from_product([range(n_hot), range(24), range(7)],
                                       names=["h_idx", *SLOT])
    count = df.groupby(["h_idx", *SLOT]).size().reindex(slots, fill_value=0)
    panel = (count / max(1, df["date"].nunique() / 7.0)).rename("rate").reset_index()
    panel["hr_sin"] = np.sin(2 * np.pi * panel["hour"] / 24)
    panel["hr_cos"] = np.cos(2 * np.pi * panel["hour"] / 24)
    panel["dow_sin"] = np.sin(2 * np.pi * panel["dow"] / 7)
    panel["dow_cos"] = np.cos(2 * np.pi * panel["dow"] / 7)
    panel["is_weekend"] = (panel["dow"] >= 5).astype(int)
    return panel


def model_forecast(train, test, feats):
    """The LightGBM model of forecast.py (one thread, so that it is repeatable)."""
    model = lgb.LGBMRegressor(
        n_estimators=400, learning_rate=0.05, num_leaves=31,
        min_child_samples=40, subsample=0.8, colsample_bytree=0.8,
        random_state=SEED, n_jobs=1, verbose=-1)
    model.fit(train[feats], np.log1p(train["rate"]), categorical_feature=["h_idx"])
    return np.expm1(model.predict(test[feats]))


def city_shape(panel):
    """City-wide hour/day pattern: 1.0 is the average slot."""
    shape = panel.groupby(SLOT)["rate"].mean()
    return shape / shape.mean()


def report(title, actual, forecasts):
    print(f"\n{title}")
    for name, rate in forecasts.items():
        mae = np.abs(np.log1p(actual.to_numpy()) - np.log1p(rate)).mean()
        print(f"  {mae:.4f}  {name}")


def unseen_hotspots(df, hot):
    panel = make_panel(df, len(hot))
    meta = hot[["impact_score", "severity", "rush_share", "c_junction"]].assign(
        log_wvol=np.log1p(hot["wvolume"]), h_idx=range(len(hot)))
    panel = panel.merge(meta, on="h_idx")
    rng = np.random.default_rng(SEED)
    holdout = rng.choice(len(hot), size=max(1, len(hot) // 5), replace=False)
    held = panel["h_idx"].isin(holdout)
    train, test = panel[~held], panel[held]
    feats = [*TIME_FEATS, "impact_score", "severity", "log_wvol", "rush_share",
             "c_junction", "h_idx"]
    # The held-out hotspots' own totals are fair to use: the model gets them too (log_wvol).
    own_mean = test.groupby("h_idx")["rate"].transform("mean").to_numpy()
    shape = city_shape(train).loc[pd.MultiIndex.from_frame(test[SLOT])].to_numpy()
    report(f"{len(holdout)} hotspots kept out of training, same dates", test["rate"], {
        "ParkSense model": model_forecast(train, test, feats),
        "one city-wide mean for every hotspot and hour": np.full(len(test), train["rate"].mean()),
        "the hotspot's own mean": own_mean,
        "the hotspot's own mean x the city's hour/day pattern": own_mean * shape,
        "always zero": np.zeros(len(test)),
    })


def later_dates(df, n_hot, cut):
    early, late = df[df["date"] < cut], df[df["date"] >= cut]
    train, test = make_panel(early, n_hot), make_panel(late, n_hot)
    # Only what was known before the cut.
    by_hotspot = early.groupby("h_idx")["severity"]
    meta = pd.DataFrame({"log_wvol": np.log1p(by_hotspot.sum()), "severity": by_hotspot.mean()})
    meta = meta.reindex(range(n_hot), fill_value=0).rename_axis("h_idx").reset_index()
    train, test = train.merge(meta, on="h_idx"), test.merge(meta, on="h_idx")
    feats = [*TIME_FEATS, "log_wvol", "severity", "h_idx"]
    title = (f"learn from {early['date'].nunique()} days before {cut}, "
             f"score the {late['date'].nunique()} days from then on")
    report(title, test["rate"], {
        "ParkSense model, early dates only": model_forecast(train, test, feats),
        "same hotspot, hour and weekday as before": train["rate"].to_numpy(),
    })


def main():
    df = pd.read_parquet(os.path.join(CACHE, "violations.parquet"))
    hot = pd.read_parquet(os.path.join(CACHE, "hotspot_scores.parquet")).reset_index(drop=True)
    df["h_idx"] = assign_hotspot(df, hot)
    unseen_hotspots(df, hot)
    dates = sorted(df["date"].unique())
    for share in (0.7, 0.8):
        later_dates(df, len(hot), dates[int(len(dates) * share)])


if __name__ == "__main__":
    main()
