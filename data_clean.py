"""
data_clean.py — Stage 1 of the ParkSense Bengaluru pipeline (PS1).

Loads the raw Bengaluru Traffic Police parking-violation log (~298K rows),
parses the messy `violation_type` JSON-array strings, converts UTC -> IST,
derives severity weights + time features, filters to Bengaluru bounds, and
writes a slim, submittable cache/violations.parquet.

Everything downstream (hotspots/impact/forecast/enforce) consumes this parquet
so the stages stay comparable — same cache-contract discipline as Round 1.

Run:  python3 data_clean.py
Input: ../round 2 dataset/jan to may police violation_anonymized791b166.csv
"""

import ast
import json
import os

import numpy as np
import pandas as pd

# --- paths -----------------------------------------------------------------
HERE = os.path.dirname(os.path.abspath(__file__))
RAW_CSV = os.path.join(
    HERE, "..", "round 2 dataset",
    "jan to may police violation_anonymized791b166.csv",
)
CACHE = os.path.join(HERE, "cache")
OUT = os.path.join(CACHE, "violations.parquet")

# --- Bengaluru bounding box (drop GPS noise / out-of-city points) ----------
LAT_MIN, LAT_MAX = 12.70, 13.30
LON_MIN, LON_MAX = 77.40, 77.80
IST_OFFSET = pd.Timedelta(hours=5, minutes=30)  # data timestamps are UTC

# --- severity weights: direct carriageway / pedestrian impact ranks higher --
# Grounded in the operational meaning of each violation, not arbitrary tuning.
# A car on a MAIN ROAD or FOOTPATH blocks flow far more than a generic NO PARKING.
SEVERITY = {
    "PARKING IN A MAIN ROAD": 3.0,
    "PARKING ON FOOTPATH": 3.0,
    "PARKING NEAR ROAD CROSSING": 2.5,
    "PARKING NEAR BUSTOP/SCHOOL/HOSPITAL ETC": 2.5,
    "DOUBLE PARKING": 2.5,
    "WRONG PARKING": 1.5,
    "NO PARKING": 1.0,
}
DEFAULT_SEVERITY = 1.0  # any non-listed (incl. non-parking) violation


def parse_violation_list(raw):
    """`violation_type` is a stringified JSON/py list like '["WRONG PARKING"]'.
    Return a clean python list of upper-cased violation strings (or [])."""
    if raw is None or (isinstance(raw, float) and np.isnan(raw)):
        return []
    s = str(raw).strip()
    if not s or s in ("[]", "nan", "None"):
        return []
    parsed = None
    for loader in (json.loads, ast.literal_eval):
        try:
            parsed = loader(s)
            break
        except Exception:
            continue
    if parsed is None:
        # last-ditch: strip brackets/quotes and split on comma
        parsed = [p.strip().strip('"').strip("'")
                  for p in s.strip("[]").split(",")]
    if isinstance(parsed, str):
        parsed = [parsed]
    return [str(v).strip().upper() for v in parsed if str(v).strip()]


def main():
    os.makedirs(CACHE, exist_ok=True)
    print(f"[load] reading {os.path.basename(RAW_CSV)} ...")
    df = pd.read_csv(RAW_CSV, low_memory=False)
    n0 = len(df)
    print(f"[load] {n0:,} raw rows, {df.shape[1]} cols")

    # --- timestamps: UTC -> IST -------------------------------------------
    dt_utc = pd.to_datetime(df["created_datetime"], errors="coerce", utc=True)
    df = df[dt_utc.notna()].copy()
    dt_utc = dt_utc[dt_utc.notna()]
    dt_ist = dt_utc.dt.tz_localize(None) + IST_OFFSET
    df["dt_ist"] = dt_ist.values
    df["hour"] = df["dt_ist"].dt.hour
    df["dow"] = df["dt_ist"].dt.dayofweek          # 0=Mon
    df["date"] = df["dt_ist"].dt.date.astype(str)
    print(f"[time]  parsed datetimes; dropped {n0 - len(df):,} unparseable. "
          f"IST range {df['dt_ist'].min()} .. {df['dt_ist'].max()}")

    # --- geo filter --------------------------------------------------------
    df = df.dropna(subset=["latitude", "longitude"])
    n_geo = len(df)
    in_box = (
        df["latitude"].between(LAT_MIN, LAT_MAX)
        & df["longitude"].between(LON_MIN, LON_MAX)
    )
    df = df[in_box].copy()
    print(f"[geo]   kept {len(df):,} inside Bengaluru box "
          f"(dropped {n_geo - len(df):,} out-of-box / null)")

    # --- parse violations + severity --------------------------------------
    df["violations"] = df["violation_type"].apply(parse_violation_list)
    df["n_violations"] = df["violations"].apply(len)
    df["primary_violation"] = df["violations"].apply(
        lambda lst: lst[0] if lst else "UNSPECIFIED")

    def row_severity(lst):
        if not lst:
            return DEFAULT_SEVERITY
        return max(SEVERITY.get(v, DEFAULT_SEVERITY) for v in lst)
    df["severity"] = df["violations"].apply(row_severity)
    df["is_parking"] = df["violations"].apply(
        lambda lst: any("PARKING" in v for v in lst))

    # --- tidy categorical text --------------------------------------------
    for col in ("police_station", "junction_name", "vehicle_type"):
        df[col] = df[col].fillna("Unknown").astype(str).str.strip()
    df["has_junction"] = (df["junction_name"].str.upper() != "NO JUNCTION") & \
                         (df["junction_name"] != "Unknown")

    # --- slim, submittable output -----------------------------------------
    keep = [
        "id", "latitude", "longitude", "police_station", "junction_name",
        "has_junction", "vehicle_type", "primary_violation", "n_violations",
        "severity", "is_parking", "dt_ist", "hour", "dow", "date",
    ]
    out = df[keep].reset_index(drop=True)

    # integrity asserts
    assert out["latitude"].between(LAT_MIN, LAT_MAX).all()
    assert out["longitude"].between(LON_MIN, LON_MAX).all()
    assert out["severity"].notna().all()
    assert out["hour"].between(0, 23).all()

    out.to_parquet(OUT, index=False)
    size_mb = os.path.getsize(OUT) / 1e6
    print(f"\n[done]  wrote {OUT}")
    print(f"        {len(out):,} rows, {size_mb:.1f} MB")
    print(f"        parking share: {out['is_parking'].mean():.1%}")
    print(f"        stations: {out['police_station'].nunique()} | "
          f"with real junction: {out['has_junction'].mean():.1%}")
    print(f"        severity mean: {out['severity'].mean():.2f} "
          f"(p50={out['severity'].median():.1f}, "
          f"p95={out['severity'].quantile(.95):.1f})")
    print("\n[top primary violations]")
    print(out["primary_violation"].value_counts().head(8).to_string())


if __name__ == "__main__":
    main()
