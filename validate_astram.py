"""
validate_astram.py — Independent validation of ParkSense hotspots (PS1).

The ParkSense "congestion-impact score" is built from the parking-violation log
alone (volume x severity x junction x recency). A fair judge will ask: does that
proxy actually line up with *real traffic disruption*?

The provided dataset answers this. Alongside the violation log it ships an ASTraM
event feed (8,205 rows) — vehicle breakdowns, road closures, accidents, signal
failures: actual flow-disruption incidents the Bengaluru Traffic Police logged.
That feed was NOT used to build the hotspots, so it is an *independent* test set.

Test: are real traffic-disruption events closer to ParkSense hotspots than chance?
  - For each ASTraM event, distance to the nearest hotspot centroid.
  - Null model: the same number of points scattered uniformly in the city's
    violation bounding box, same nearest-hotspot distance (seeded, reproducible).
  - We report the share of events within 100/250/500 m of a hotspot vs the null,
    and whether high-impact hotspots draw more events than low-impact ones.

Output: cache/astram_validation.json  (consumed by the deck / dashboard)

Run:  python3 validate_astram.py   (after enforce.py — needs cache/hotspot_scores.parquet)
"""

import json
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache")
HOTSPOTS = os.path.join(CACHE, "hotspot_scores.parquet")
# ASTraM feed lives with the provided dataset, outside the repo (gitignored input).
ASTRAM = os.path.join(
    HERE, "..", "round 2 dataset",
    "Astram event data_anonymized - Astram event data_anonymizedb40ac87.csv",
)
VIOLATIONS = os.path.join(CACHE, "violations.parquet")
OUT = os.path.join(CACHE, "astram_validation.json")

EARTH_R_M = 6_371_000.0
RINGS_M = [100, 250, 500]
SEED = 42


def haversine_m(lat1, lon1, lat2, lon2):
    """Vectorised great-circle distance in metres. Broadcasts (N,) vs (M,)."""
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = np.sin(dlat / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2) ** 2
    return 2 * EARTH_R_M * np.arcsin(np.sqrt(a))


def nearest_hotspot_dist(plat, plon, hlat, hlon):
    """For each point, metres to the nearest of the hotspot centroids."""
    # (N points, M hotspots) distance matrix, then min over hotspots.
    d = haversine_m(
        plat[:, None], plon[:, None], hlat[None, :], hlon[None, :]
    )
    idx = d.argmin(axis=1)
    return d[np.arange(len(plat)), idx], idx


def main():
    rng = np.random.default_rng(SEED)

    hs = pd.read_parquet(HOTSPOTS)
    hlat = hs["lat"].to_numpy()
    hlon = hs["lon"].to_numpy()
    print(f"[load] {len(hs)} ParkSense hotspots")

    # --- ASTraM events: clean to Bengaluru, real coords -------------------
    ev = pd.read_csv(ASTRAM, low_memory=False)
    n_raw = len(ev)
    ev = ev.dropna(subset=["latitude", "longitude"])
    ev = ev[(ev["latitude"].between(12.7, 13.25)) & (ev["longitude"].between(77.3, 77.85))]
    elat = ev["latitude"].to_numpy(dtype=float)
    elon = ev["longitude"].to_numpy(dtype=float)
    print(f"[astram] {n_raw:,} rows -> {len(ev):,} geo-valid Bengaluru events")
    if "event_cause" in ev.columns:
        top = ev["event_cause"].value_counts().head(5)
        print("[astram] top causes:", dict(top))

    # --- bounding box for the null model (from the violation footprint) ---
    vio = pd.read_parquet(VIOLATIONS)
    lat_lo, lat_hi = vio["latitude"].quantile([0.005, 0.995])
    lon_lo, lon_hi = vio["longitude"].quantile([0.005, 0.995])

    # --- real events: nearest-hotspot distance ---------------------------
    real_d, real_idx = nearest_hotspot_dist(elat, elon, hlat, hlon)

    # --- null model: uniform random points, same count, same box ---------
    n = len(elat)
    nlat = rng.uniform(lat_lo, lat_hi, n)
    nlon = rng.uniform(lon_lo, lon_hi, n)
    null_d, _ = nearest_hotspot_dist(nlat, nlon, hlat, hlon)

    rings = {}
    for r in RINGS_M:
        real_share = float((real_d <= r).mean())
        null_share = float((null_d <= r).mean())
        lift = real_share / null_share if null_share > 0 else float("nan")
        rings[str(r)] = {
            "real_pct": round(real_share * 100, 1),
            "null_pct": round(null_share * 100, 1),
            "lift": round(lift, 2),
        }
        print(
            f"[ring {r:>3}m] real {real_share*100:5.1f}%  null {null_share*100:5.1f}%"
            f"  lift x{lift:.2f}"
        )

    # --- do high-impact hotspots attract MORE events than low-impact? ----
    # Count events whose nearest hotspot is within 250m, bucketed by that
    # hotspot's tier. Normalise by #hotspots in the tier (events per hotspot).
    near = real_d <= 250
    hit_tier = hs["tier"].to_numpy()[real_idx[near]]
    tier_events = pd.Series(hit_tier).value_counts().to_dict()
    tier_counts = hs["tier"].value_counts().to_dict()
    tier_intensity = {
        t: round(tier_events.get(t, 0) / tier_counts[t], 2)
        for t in ["Critical", "High", "Medium", "Low"]
        if t in tier_counts
    }
    print("[tier] events-within-250m per hotspot, by tier:", tier_intensity)

    # rank-correlation: hotspot impact_score vs events drawn within 250m
    ev_per_hotspot = pd.Series(real_idx[near]).value_counts()
    hs2 = hs.reset_index(drop=True).copy()
    hs2["events_250m"] = hs2.index.map(ev_per_hotspot).fillna(0)
    spearman = float(hs2["impact_score"].corr(hs2["events_250m"], method="spearman"))
    print(f"[corr] Spearman(impact_score, events_within_250m) = {spearman:.3f}")

    out = {
        "n_events_total": int(n_raw),
        "n_events_geo": int(n),
        "median_dist_real_m": round(float(np.median(real_d)), 1),
        "median_dist_null_m": round(float(np.median(null_d)), 1),
        "rings": rings,
        "tier_intensity_per_hotspot": tier_intensity,
        "spearman_impact_vs_events": round(spearman, 3),
        "headline_ring_m": 250,
        "headline_real_pct": rings["250"]["real_pct"],
        "headline_lift": rings["250"]["lift"],
    }
    with open(OUT, "w") as f:
        json.dump(out, f, indent=2)
    print(f"\n[write] {OUT}")
    print(
        f"\nHEADLINE: {out['headline_real_pct']}% of real BTP traffic events fall "
        f"within 250 m of a ParkSense hotspot — {out['headline_lift']}x the "
        f"random-chance rate of {rings['250']['null_pct']}%."
    )


if __name__ == "__main__":
    main()
