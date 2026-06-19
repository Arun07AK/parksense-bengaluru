"""
impact.py — Stage 3 of the ParkSense Bengaluru pipeline (PS1).

Assigns each hotspot a Congestion-Impact Score (0-100) — the differentiator
that turns a raw violation count into an enforcement priority. The score is a
TRANSPARENT, data-grounded composite, not a black box:

    impact_raw = volume_norm
               * severity_factor          (avg violation severity, normalised)
               * temporal_concentration    (peaking in rush hours hurts flow more)
               * junction_factor           (violations at junctions choke more)
               * recency_factor            (still-active hotspots score higher)

Each component is normalised against the hotspot distribution's own
percentiles so "why is H001 #1?" always has a data answer. Final score is the
percentile rank of impact_raw, scaled 0-100 (interpretable as "worse than X% of
hotspots").

Output: cache/hotspot_scores.parquet  (hotspots + components + impact_score)

Run:  python3 impact.py   (after hotspots.py)
"""

import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache")
VIOL = os.path.join(CACHE, "violations.parquet")
HOT = os.path.join(CACHE, "hotspots.parquet")
OUT = os.path.join(CACHE, "hotspot_scores.parquet")

GRID = 0.001
# Bengaluru rush-hour bands (IST) — when a blocked carriageway costs the most.
# Morning 8-11, evening 17-21 (data peaks land here once UTC->IST corrected).
RUSH_HOURS = set(range(8, 12)) | set(range(17, 22))


def assign_hotspot(df, hot):
    """Map each violation to its nearest hotspot via the shared ~100m grid.
    Hotspot centroids are snapped to grid cells; we match on the cell, then
    fall back to nearest-centroid for cells not owned by any hotspot."""
    # Build a grid-cell -> hotspot_id map from the *seed* logic: a violation
    # belongs to the hotspot whose centroid grid-cell it shares, else nearest.
    hy = np.round(hot["lat"].to_numpy() / GRID).astype(int)
    hx = np.round(hot["lon"].to_numpy() / GRID).astype(int)
    # For robustness, assign every violation to nearest hotspot centroid
    # (vectorised haversine-lite on small lat/lon deltas is fine at city scale).
    vlat = df["latitude"].to_numpy()
    vlon = df["longitude"].to_numpy()
    hlat = hot["lat"].to_numpy()
    hlon = hot["lon"].to_numpy()
    # chunk to keep memory sane (298K x 258)
    out = np.empty(len(df), dtype=np.int32)
    CH = 20000
    for s in range(0, len(df), CH):
        e = min(s + CH, len(df))
        dlat = vlat[s:e, None] - hlat[None, :]
        dlon = (vlon[s:e, None] - hlon[None, :]) * np.cos(np.radians(13.0))
        d2 = dlat * dlat + dlon * dlon
        out[s:e] = d2.argmin(axis=1)
    return out


def main():
    df = pd.read_parquet(VIOL)
    hot = pd.read_parquet(HOT).reset_index(drop=True)
    print(f"[load] {len(df):,} violations, {len(hot):,} hotspots")

    # --- assign each violation to nearest hotspot, build temporal profile --
    df["h_idx"] = assign_hotspot(df, hot)

    # per-hotspot hour histogram (0..23) -> temporal concentration & rush share
    rush = df.groupby("h_idx")["hour"].apply(
        lambda h: h.isin(RUSH_HOURS).mean())
    # Herfindahl-style concentration of the 24h histogram: 1 = all in one hour,
    # ~1/24 = perfectly flat. A peaky hotspot disrupts a narrow window hard.
    def concentration(h):
        c = np.bincount(h.to_numpy(), minlength=24).astype(float)
        p = c / c.sum()
        return float((p * p).sum())
    conc = df.groupby("h_idx")["hour"].apply(concentration)

    hot["rush_share"] = hot.index.map(rush).fillna(rush.mean()).values
    hot["hour_concentration"] = hot.index.map(conc).fillna(conc.mean()).values

    # --- components (all 0..1, grounded in this hotspot distribution) ------
    def pct_rank(s):
        return s.rank(pct=True)

    vol_norm = pct_rank(hot["wvolume"])                       # weighted volume
    sev_factor = (hot["severity"] / 3.0).clip(0, 1)           # 1..3 -> .33..1
    # temporal: blend rush-hour share with peaking concentration
    temporal = 0.5 * pct_rank(hot["rush_share"]) + \
               0.5 * pct_rank(hot["hour_concentration"])
    # junction: hotspots whose dominant location is a real BTP junction choke
    # an intersection -> higher multiplier (1.0 vs 0.6 for "No Junction").
    is_junc = (~hot["dom_junction"].str.upper().str.startswith("NO JUNCTION")) \
        & (hot["dom_junction"] != "Unknown")
    junction_factor = np.where(is_junc, 1.0, 0.6)
    # recency: decays over the data window (~150 days); still-active = ~1.0
    recency_factor = np.exp(-hot["days_since"].clip(lower=0) / 60.0)

    hot["c_volume"] = vol_norm.values
    hot["c_severity"] = sev_factor.values
    hot["c_temporal"] = temporal.values
    hot["c_junction"] = junction_factor
    hot["c_recency"] = recency_factor.values

    impact_raw = (
        hot["c_volume"]
        * (0.5 + 0.5 * hot["c_severity"])    # severity modulates, never zeroes
        * (0.6 + 0.4 * hot["c_temporal"])    # temporal modulates
        * hot["c_junction"]
        * (0.5 + 0.5 * hot["c_recency"])     # recency modulates
    )
    hot["impact_raw"] = impact_raw
    # final score = percentile rank, 0-100 (interpretable & robust to outliers)
    hot["impact_score"] = (impact_raw.rank(pct=True) * 100).round(1)

    # priority tier from score (for the enforcement stage + dashboard colours)
    hot["tier"] = pd.cut(
        hot["impact_score"], bins=[-0.1, 50, 80, 95, 100.1],
        labels=["Low", "Medium", "High", "Critical"])

    hot = hot.sort_values("impact_score", ascending=False).reset_index(drop=True)

    # integrity
    assert hot["impact_score"].between(0, 100).all()
    assert hot["c_volume"].between(0, 1).all()

    hot.to_parquet(OUT, index=False)
    print(f"\n[done] wrote {OUT}: {len(hot):,} scored hotspots")
    print("\n[tier counts]")
    print(hot["tier"].value_counts().reindex(
        ["Critical", "High", "Medium", "Low"]).to_string())
    print("\n[top 10 by impact score]")
    show = hot.head(10)[["hotspot_id", "impact_score", "tier", "volume",
                         "severity", "rush_share", "dom_station",
                         "dom_violation"]]
    print(show.to_string(index=False))


if __name__ == "__main__":
    main()
