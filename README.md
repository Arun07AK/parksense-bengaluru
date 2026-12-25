# ParkSense Bengaluru — Illegal-Parking Intelligence

**Flipkart Gridlock Hackathon 2.0 — Round 2 (Prototype Phase)**
**Problem Statement 1:** *Poor Visibility on Parking-Induced Congestion.*

> *How can AI-driven parking intelligence detect illegal parking hotspots and
> quantify their impact on traffic flow to enable targeted enforcement?*

ParkSense turns Bengaluru Traffic Police's **reactive, patrol-based** parking-violation
log into a **proactive, prioritized enforcement system**. It detects illegal-parking
hotspots, scores each one's congestion impact, predicts *when* violations spike, and
produces a concrete deployment plan (which zone, how many officers, what patrol windows)
— all surfaced in a single-file control-room dashboard.

---

## What it does

1. **Detects hotspots** — clusters ~298K geo-tagged violations into 258 ranked hotspots.
2. **Scores congestion impact** — a transparent, data-grounded 0–100 score per hotspot.
3. **Forecasts risk windows** — a LightGBM model predicts the hour-of-week each hotspot
   peaks (**46%** lower error on held-out hotspots than one city-wide mean; see
   [How good is the forecast?](#how-good-is-the-forecast) for harder comparisons).
4. **Recommends enforcement** — officers + patrols/day + specific patrol windows per
   hotspot, rolled up to a per-police-station view.
5. **Visualizes it** — `dashboard.html`: a dark "command-center" map dashboard with a
   violation heat layer, tiered hotspot markers, a priority queue, and per-hotspot
   action cards. Double-clickable, no server needed.

## Data

- **Source (provided by HackerEarth):** `jan to may police violation_anonymized…csv`
  — Bengaluru Traffic Police parking-violation log, **298,450 rows**, Nov 2023 → Apr 2024.
- **Only the provided dataset is used** for all analytics (no external data joins — per
  the rules). The map uses a standard basemap *tile layer* for display only.
- The raw 105 MB CSV is the pipeline **input** and is intentionally **not bundled**
  (the cleaned 8 MB parquet is reproducible from it via `data_clean.py`).

## Pipeline (cache-based data contract)

Scripts are standalone and communicate through frozen artifacts in `cache/`. Run in order:

```bash
pip install -r requirements.txt
# place the provided CSV at: ../round 2 dataset/jan to may police violation_anonymized791b166.csv
python3 data_clean.py   # → cache/violations.parquet      (parse, UTC→IST, geo-filter, severity)
python3 hotspots.py     # → cache/hotspots.parquet         (~100m grid + DBSCAN clustering)
python3 impact.py       # → cache/hotspot_scores.parquet   (congestion-impact score 0–100)
python3 forecast.py     # → cache/risk_windows.parquet     (LightGBM hour×dow risk model)
python3 enforce.py      # → cache/enforcement_plan.parquet, dashboard_data.json + .js
python3 validate_astram.py  # → cache/astram_validation.json  (independent check vs ASTraM event feed)
python3 baselines.py    # prints the forecast comparison below (writes nothing)
open dashboard.html     # the control-room dashboard
open deck.html          # the pitch deck (Ctrl/Cmd+P → Save as PDF; ParkSense_Deck.pdf is the export)
```

Fixed seed (42); rerunning reproduces identical artifacts.

## Methodology notes

- **Severity weighting** (`data_clean.py`): violations that block carriageways/footpaths
  (`PARKING IN A MAIN ROAD`, `ON FOOTPATH`, `NEAR ROAD CROSSING/BUSTOP`, `DOUBLE PARKING`)
  weigh more than generic `NO PARKING` — they disrupt flow more.
- **Hotspots** (`hotspots.py`): bin to a ~100m grid, keep the densest cells (top 10% by
  weighted volume — they hold 77% of all violations), then DBSCAN-merge adjacent dense
  cells into organic clusters (a junction isn't a perfect square).
- **Congestion-Impact Score** (`impact.py`): a legible composite, every constant grounded
  in the data's own percentiles —
  `volume × severity × temporal_concentration × junction_factor × recency`, reported as a
  percentile rank (0–100). Dominated by volume (Spearman ≈ 0.93) but meaningfully reordered
  by recency and junction factor — so an active, intersection hotspot outranks a stale one.
- **Risk forecast** (`forecast.py`): LightGBM on `log1p(violation rate)` over the
  (hotspot × hour × day-of-week) panel, validated by **hotspot-split** (test generalization,
  not memorization). MAE 0.159, against 0.293 for one city-wide mean.
- **Enforcement** (`enforce.py`): tier → resourcing is a transparent, defensible map
  (Critical → 3 officers/4 patrols … Low → 1/1); patrol windows are the model's top
  predicted-risk slots, merged into readable day/time bands.
- **Independent validation** (`validate_astram.py`): the hotspots are built from the
  parking log alone, so the provided **ASTraM event feed** (8,157 real traffic-disruption
  incidents — breakdowns, potholes, waterlogging) is an *unseen* test set. Real events fall
  within 100/250/500 m of a ParkSense hotspot at **18.3× / 6.85× / 3.83×** the random-chance
  rate — the detection is confirmed by the city's own incident record. (The fine-grained
  *ranking* is not yet event-confirmed, Spearman ≈ 0.02; fusing this feed to calibrate the
  impact score is the stated next step — see the deck's "limits" slide.)

## How good is the forecast?

Error is the mean absolute error of `log1p(violation rate)`; lower is better. `baselines.py`
computes every figure from `cache/`.

**51 hotspots kept out of training, same dates**

| Forecast | Error |
|---|---|
| ParkSense model | 0.159 |
| One city-wide mean, the same for every hotspot and hour (the published baseline) | 0.293 |
| The hotspot's own mean | 0.201 |
| The hotspot's own mean × the city's hour/day pattern, no machine learning | **0.124** |

The simple formula in the last row beats the model here. Both know how many violations the hotspot
has in total: the model gets it as a feature.

**Learn from early dates, forecast later ones** (closer to how the plan is used)

| Forecast | 105 days → next 46 | 120 days → next 31 |
|---|---|---|
| ParkSense model, trained on the early dates only | **0.140** | **0.151** |
| Same hotspot, hour and weekday as in the early dates | 0.148 | 0.154 |

Here the model wins by a small margin (5% and 2%). The hotspot locations were chosen from all
dates, so this is not a fully blind test.

## Files

| File | Role |
|------|------|
| `data_clean.py` … `enforce.py` | the 5-stage pipeline |
| `baselines.py` | compares the forecast with simple rules |
| `dashboard.html` | self-contained control-room dashboard (the prototype) |
| `dashboard_data.json` / `.js` | dashboard payload (`.js` = embedded copy for `file://`) |
| `cache/*.parquet` | frozen intermediate artifacts |
| `requirements.txt` | dependencies |

## Scalability / real-world path

The pipeline runs on a laptop in seconds and is designed to ingest a live ASTraM feed:
the same stages run incrementally (append new violations → recompute hotspot scores +
risk windows nightly), and `dashboard_data.json` is the contract a control-room web app
or a BTP officer-app API would consume. Hotspot scoring and the forecast model both scale
linearly with violation volume.
