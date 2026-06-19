"""
hotspots.py — Stage 2 of the ParkSense Bengaluru pipeline (PS1).

Detects illegal-parking hotspots from the cleaned violation log. Two-step:
  1. Bin to a ~100m grid (capture dense cells precisely).
  2. DBSCAN (haversine) over dense cells to merge adjacent cells into organic,
     human-meaningful hotspot clusters (a junction isn't a perfect square).

Each hotspot gets: centroid lat/lon, total/weighted volume, dominant violation
type, dominant police station / junction, recency, and a peak hour.

Output: cache/hotspots.parquet

Run:  python3 hotspots.py   (after data_clean.py)
"""

import os

import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache")
IN = os.path.join(CACHE, "violations.parquet")
OUT = os.path.join(CACHE, "hotspots.parquet")

# ~100m grid: 0.001 deg lat ~= 111m; lon at Bengaluru (~13N) ~= 108m. Good enough.
GRID = 0.001
# DBSCAN: merge grid cells whose centres are within ~150m, needing a small
# neighbourhood to count as a cluster core. eps in radians (haversine).
EPS_METERS = 150.0
EARTH_R = 6_371_000.0
EPS_RAD = EPS_METERS / EARTH_R
MIN_SAMPLES = 2          # a hotspot is >=2 adjacent dense cells (or 1 very dense)
# A cell must clear this weighted-volume floor to be a hotspot seed. Grounded in
# the data: keeps cells that carry real enforcement signal, drops long-tail noise.
CELL_MIN_PERCENTILE = 0.90   # top 10% of populated cells by weighted volume


def mode_or_first(s):
    m = s.mode()
    return m.iloc[0] if len(m) else (s.iloc[0] if len(s) else "Unknown")


def main():
    df = pd.read_parquet(IN)
    print(f"[load] {len(df):,} violations")

    # --- 1. grid binning ---------------------------------------------------
    df["gy"] = np.round(df["latitude"] / GRID).astype(int)
    df["gx"] = np.round(df["longitude"] / GRID).astype(int)

    cell = (
        df.groupby(["gy", "gx"])
        .agg(
            lat=("latitude", "mean"),
            lon=("longitude", "mean"),
            volume=("id", "size"),
            wvolume=("severity", "sum"),       # severity-weighted volume
            severity=("severity", "mean"),
            last_seen=("dt_ist", "max"),
            peak_hour=("hour", mode_or_first),
            dom_violation=("primary_violation", mode_or_first),
            dom_station=("police_station", mode_or_first),
            dom_junction=("junction_name", mode_or_first),
        )
        .reset_index()
    )
    print(f"[grid] {len(cell):,} populated ~100m cells")

    # keep dense cells as hotspot seeds
    thresh = cell["wvolume"].quantile(CELL_MIN_PERCENTILE)
    seeds = cell[cell["wvolume"] >= thresh].copy().reset_index(drop=True)
    print(f"[seed] {len(seeds):,} dense cells (>= p{int(CELL_MIN_PERCENTILE*100)} "
          f"weighted vol = {thresh:.1f}); they hold "
          f"{seeds['volume'].sum()/cell['volume'].sum():.1%} of all violations")

    # --- 2. DBSCAN merge adjacent dense cells -> hotspots -----------------
    coords = np.radians(seeds[["lat", "lon"]].to_numpy())
    labels = DBSCAN(eps=EPS_RAD, min_samples=MIN_SAMPLES,
                    metric="haversine").fit_predict(coords)
    seeds["cluster"] = labels
    # DBSCAN noise (-1) = isolated-but-dense cell; keep each as its own hotspot.
    noise = seeds["cluster"] == -1
    next_id = labels.max() + 1
    seeds.loc[noise, "cluster"] = range(next_id, next_id + noise.sum())
    print(f"[dbscan] {seeds['cluster'].nunique():,} hotspot clusters "
          f"({(labels == -1).sum():,} singleton dense cells)")

    # --- 3. aggregate clusters -> hotspot table ---------------------------
    def agg_cluster(g):
        w = g["wvolume"]
        return pd.Series({
            "lat": np.average(g["lat"], weights=w),
            "lon": np.average(g["lon"], weights=w),
            "n_cells": len(g),
            "volume": int(g["volume"].sum()),
            "wvolume": float(g["wvolume"].sum()),
            "severity": float(np.average(g["severity"], weights=w)),
            "last_seen": g["last_seen"].max(),
            "peak_hour": int(g.loc[g["volume"].idxmax(), "peak_hour"]),
            "dom_violation": g.loc[g["volume"].idxmax(), "dom_violation"],
            "dom_station": mode_or_first(g["dom_station"]),
            "dom_junction": g.loc[g["volume"].idxmax(), "dom_junction"],
        })

    hot = (
        seeds.groupby("cluster", group_keys=False)
        .apply(agg_cluster, include_groups=False)
        .reset_index(drop=True)
    )
    hot = hot.sort_values("wvolume", ascending=False).reset_index(drop=True)
    hot["hotspot_id"] = ["H%03d" % i for i in range(1, len(hot) + 1)]

    # recency in days from the dataset's last day (for the impact stage)
    last_day = pd.to_datetime(df["dt_ist"]).max()
    hot["days_since"] = (last_day - pd.to_datetime(hot["last_seen"])).dt.days

    cols = ["hotspot_id", "lat", "lon", "n_cells", "volume", "wvolume",
            "severity", "peak_hour", "days_since", "dom_violation",
            "dom_station", "dom_junction", "last_seen"]
    hot = hot[cols]

    # integrity
    assert hot["lat"].between(12.70, 13.30).all()
    assert hot["lon"].between(77.40, 77.80).all()
    assert (hot["volume"] > 0).all()

    hot.to_parquet(OUT, index=False)
    print(f"\n[done] wrote {OUT}: {len(hot):,} hotspots, "
          f"covering {hot['volume'].sum()/len(df):.1%} of all violations")
    print("\n[top 10 hotspots by weighted volume]")
    show = hot.head(10)[["hotspot_id", "lat", "lon", "volume", "wvolume",
                         "dom_violation", "dom_station"]]
    print(show.to_string(index=False))


if __name__ == "__main__":
    main()
