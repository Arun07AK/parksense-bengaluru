"""
enforce.py — Stage 5 (final pipeline stage) of ParkSense Bengaluru (PS1).

Turns scored hotspots + predicted risk windows into a concrete, prioritized
ENFORCEMENT PLAN a traffic-control room can act on, and exports a slim
dashboard_data.json for the single-file HTML dashboard.

For each hotspot it produces:
  - priority tier + impact score (from impact.py)
  - recommended patrol windows (top predicted risk slots from forecast.py),
    collapsed into human-readable day/time bands
  - a suggested patrol resourcing level (Low/Med/High/Critical -> officer band),
    a transparent tier->resource map, NOT a black box
  - the responsible police station

It also rolls up a station-level summary (hotspot count, total volume, worst
hotspot) so the dashboard can answer "which station, what to do first".

Output:
  cache/enforcement_plan.parquet
  dashboard_data.json   (consumed by dashboard.html)

Run:  python3 enforce.py   (after forecast.py)
"""

import json
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache")
SCORES = os.path.join(CACHE, "hotspot_scores.parquet")
RISK = os.path.join(CACHE, "risk_windows.parquet")
VIOL = os.path.join(CACHE, "violations.parquet")
OUT_PARQUET = os.path.join(CACHE, "enforcement_plan.parquet")
OUT_JSON = os.path.join(HERE, "dashboard_data.json")

DOWS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

# tier -> recommended patrol resourcing. Transparent, defensible bands a
# control room can staff against; tune to BTP capacity, shown on a slide.
TIER_RESOURCE = {
    "Critical": {"officers": 3, "patrols_per_day": 4, "color": "#ef4444"},
    "High":     {"officers": 2, "patrols_per_day": 3, "color": "#f59e0b"},
    "Medium":   {"officers": 1, "patrols_per_day": 2, "color": "#eab308"},
    "Low":      {"officers": 1, "patrols_per_day": 1, "color": "#22c55e"},
}


def patrol_windows(risk_h, top_n=3):
    """Collapse the highest predicted-intensity (dow,hour) slots into readable
    windows like 'Sun 09:00-11:00'. Merge contiguous hours on the same day."""
    top = risk_h.sort_values("pred_intensity", ascending=False).head(top_n * 2)
    by_day = {}
    for _, r in top.iterrows():
        if r["pred_intensity"] < 1:
            continue
        by_day.setdefault(int(r["dow"]), []).append(int(r["hour"]))
    windows = []
    for dow, hours in sorted(by_day.items()):
        for lo, hi in _contiguous(sorted(set(hours))):
            windows.append({"day": DOWS[dow], "start": lo, "end": hi + 1})
    # rank windows by the intensity of their peak hour, keep top_n
    def win_peak(w):
        d = DOWS.index(w["day"])
        sl = risk_h[(risk_h["dow"] == d) &
                    (risk_h["hour"].between(w["start"], w["end"] - 1))]
        return sl["pred_intensity"].max() if len(sl) else 0
    windows.sort(key=win_peak, reverse=True)
    return windows[:top_n]


def _contiguous(hours):
    if not hours:
        return []
    runs, lo, prev = [], hours[0], hours[0]
    for h in hours[1:]:
        if h == prev + 1:
            prev = h
        else:
            runs.append((lo, prev)); lo = prev = h
    runs.append((lo, prev))
    return runs


def main():
    hot = pd.read_parquet(SCORES)
    risk = pd.read_parquet(RISK)
    viol = pd.read_parquet(VIOL)
    print(f"[load] {len(hot):,} hotspots, {len(risk):,} risk slots")

    # --- per-hotspot enforcement plan -------------------------------------
    plans = []
    for _, h in hot.iterrows():
        tier = str(h["tier"])
        res = TIER_RESOURCE[tier]
        rh = risk[risk["hotspot_id"] == h["hotspot_id"]]
        wins = patrol_windows(rh)
        plans.append({
            "hotspot_id": h["hotspot_id"],
            "lat": round(float(h["lat"]), 6),
            "lon": round(float(h["lon"]), 6),
            "impact_score": float(h["impact_score"]),
            "tier": tier,
            "volume": int(h["volume"]),
            "severity": round(float(h["severity"]), 2),
            "rush_share": round(float(h["rush_share"]), 3),
            "peak_hour": int(h["peak_hour"]),
            "dom_violation": h["dom_violation"],
            "dom_station": h["dom_station"],
            "dom_junction": h["dom_junction"],
            "officers": res["officers"],
            "patrols_per_day": res["patrols_per_day"],
            "color": res["color"],
            "patrol_windows": wins,
        })
    plan_df = pd.DataFrame(plans)
    plan_df.to_parquet(OUT_PARQUET, index=False)

    # --- station roll-up ---------------------------------------------------
    station = (
        plan_df.groupby("dom_station")
        .agg(hotspots=("hotspot_id", "size"),
             total_volume=("volume", "sum"),
             avg_impact=("impact_score", "mean"),
             critical=("tier", lambda s: (s == "Critical").sum()),
             high=("tier", lambda s: (s == "High").sum()),
             officers_needed=("officers", "sum"))
        .reset_index().sort_values("total_volume", ascending=False))
    station["avg_impact"] = station["avg_impact"].round(1)

    # --- city-wide hourly profile (for the dashboard chart) ---------------
    hourly = viol.groupby("hour").size().reindex(range(24), fill_value=0)
    hourly_pct = (hourly / hourly.sum() * 100).round(2)

    # --- assemble dashboard_data.json -------------------------------------
    payload = {
        "meta": {
            "title": "ParkSense Bengaluru — Illegal Parking Intelligence",
            "source": "Bengaluru Traffic Police violation log (Nov 2023-Apr 2024)",
            "total_violations": int(len(viol)),
            "n_hotspots": int(len(plan_df)),
            "n_stations": int(viol["police_station"].nunique()),
            "date_range": [str(viol["date"].min()), str(viol["date"].max())],
            "tier_resource": TIER_RESOURCE,
        },
        "tier_counts": plan_df["tier"].value_counts().to_dict(),
        "hourly_profile": [
            {"hour": int(h), "pct": float(hourly_pct[h])} for h in range(24)],
        "hotspots": plan_df.to_dict(orient="records"),
        "stations": station.to_dict(orient="records"),
    }
    with open(OUT_JSON, "w") as f:
        json.dump(payload, f, separators=(",", ":"))
    # also emit as a JS global so dashboard.html works when opened via file://
    # (browsers block fetch() of local json under file://). The HTML prefers
    # this embedded copy and falls back to fetch when served over http.
    with open(os.path.join(HERE, "dashboard_data.js"), "w") as f:
        f.write("window.PARKSENSE_DATA=")
        json.dump(payload, f, separators=(",", ":"))
        f.write(";")

    size_kb = os.path.getsize(OUT_JSON) / 1024
    print(f"\n[done] wrote {OUT_PARQUET}")
    print(f"       wrote {OUT_JSON} ({size_kb:.0f} KB)")
    print(f"\n[summary] {payload['tier_counts']}")
    print("\n[top 5 stations by violation volume]")
    print(station.head(5)[["dom_station", "hotspots", "total_volume",
                           "critical", "officers_needed"]].to_string(index=False))
    print("\n[sample plan — top hotspot]")
    p = plans[0]
    wins = ", ".join(f"{w['day']} {w['start']:02d}:00-{w['end']:02d}:00"
                     for w in p["patrol_windows"])
    print(f"  {p['hotspot_id']} ({p['dom_station']}, {p['dom_violation']}) "
          f"tier={p['tier']} score={p['impact_score']}")
    print(f"    -> {p['officers']} officers x {p['patrols_per_day']} patrols/day")
    print(f"    -> windows: {wins}")


if __name__ == "__main__":
    main()
