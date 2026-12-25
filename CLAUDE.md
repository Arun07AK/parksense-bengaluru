# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

**ParkSense Bengaluru** — a solution to the **Flipkart Gridlock Hackathon 2.0 Round 2 (Prototype Phase), Problem Statement 1**: *"How can AI-driven parking intelligence detect illegal parking hotspots and quantify their impact on traffic flow to enable targeted enforcement?"* (Deadline Jun 21 2026; top 10 → onsite finale at Flipkart HQ Bengaluru Jul 3 2026, which requires a **live working-prototype demo** before Bengaluru Traffic Police + Flipkart judges.)

It turns a reactive parking-violation log into a proactive, prioritized enforcement system: detect hotspots → score congestion impact → forecast when each peaks → emit a patrol plan, surfaced in a single-file control-room dashboard.

This is **not** a Round 1 continuation — the parent `../CLAUDE.md` documents the separate Round 1 traffic-demand regression task. They share no code.

## The input data (decides everything)

The provided dataset lives **outside the repo** at `../round 2 dataset/jan to may police violation_anonymized791b166.csv` — a **298,450-row** Bengaluru Traffic Police parking-violation log (Nov 2023 – Apr 2024, 100% geo-tagged, 54 stations, ~98% parking). It is the pipeline **input only**; it is gitignored and **never committed or submitted** (105 MB, and the rules cap submitted files at 50 MB). Quirks the code handles: timestamps are **UTC** (converted to IST +5:30); `violation_type` is a **JSON-array string** (e.g. `'["WRONG PARKING"]'`) that must be parsed; `closed_datetime`/`action_taken_timestamp` are entirely null (so resolution time is unmodelable — don't promise it).

**Only the provided dataset may be used for analytics** (external data = disqualification). Map *tiles* (CARTO basemap) for display are fine; live OSM/MapMyIndia *data joins* are not.

## Pipeline architecture (cache-based data contract)

Five standalone scripts that communicate **only through frozen `cache/*.parquet` files**, never by importing each other — the same discipline as the Round 1 winning pipeline. Run in order; each prints sanity stats and asserts integrity (bounds, no-NaN). Deterministic (seed 42), reproducible from a wiped cache.

```bash
pip install -r requirements.txt          # pandas, numpy, scikit-learn, lightgbm, pyarrow (all preinstalled)
python3 data_clean.py   # 298K CSV → cache/violations.parquet   (parse, UTC→IST, geo-filter, severity weight)
python3 hotspots.py     #            → cache/hotspots.parquet    (~100m grid → DBSCAN merge → 258 ranked hotspots)
python3 impact.py       #            → cache/hotspot_scores.parquet (0–100 congestion-impact score + tier)
python3 forecast.py     #            → cache/risk_windows.parquet (LightGBM hour×dow risk, hotspot-split validated)
python3 enforce.py      #            → cache/enforcement_plan.parquet + dashboard_data.json (+ .js mirror)
open dashboard.html     # the prototype (also: explainer/parksense_explainer.html)
```

Each stage's role and the key design choice baked into it:

- **`data_clean.py`** — assigns a per-row **severity weight** = `max` of its violation tags (MAIN ROAD / FOOTPATH = 3.0, CROSSING/BUSTOP/DOUBLE = 2.5, WRONG PARKING = 1.5, NO PARKING = 1.0). `max` not `sum` — severity models worst harm to flow, not a tally. Everything downstream ranks on `wvolume` (sum of severities), not raw counts.
- **`hotspots.py`** — bin to ~100m grid → keep top 10% densest cells (they hold ~77% of violations) → **DBSCAN** (haversine, eps 150m, min_samples 2) merges adjacent dense cells into organic clusters (a junction isn't a grid square). DBSCAN noise = isolated-dense cell kept as its own hotspot. Outputs H001…H258 ranked by `wvolume`.
- **`impact.py`** — assigns each violation to its nearest hotspot, then a **transparent composite** (every constant grounded in the hotspot distribution's own percentiles, not tuned): `impact_raw = c_volume × (0.5+0.5·c_severity) × (0.6+0.4·c_temporal) × c_junction × (0.5+0.5·c_recency)`. `c_junction` (0.6/1.0) and `c_volume` can gut the score; severity/temporal/recency only modulate (floors of 0.5/0.6). Final `impact_score` = percentile rank ×100. Volume-driven (Spearman ≈0.93) but meaningfully reordered by recency/junction — defensible, e.g. H055 (545 violations) is Critical because it's an active junction hotspot in rush hour.
- **`forecast.py`** — completes the full (hotspot×hour×dow) panel (43,344 slots, zero-violation slots kept as real low-risk signal), LightGBM on `log1p(rate)` with cyclical time features. **Validated by hotspot-split** (hold out 51 whole hotspots → measures generalization, not memorization): MAE 0.159 vs 0.293 for one city-wide mean (held-out hotspots have no mean of their own in the training data).
- **`enforce.py`** — `TIER_RESOURCE` map (Critical 3 officers/4 patrols/day … Low 1/1, transparent, defensible), merges top forecast slots into readable patrol windows (`Sun 08:00–12:00`), rolls up per station, exports `dashboard_data.json`.

## The data contract (do not break)

`dashboard.html` and `explainer/` consume `dashboard_data.json`. Its shape is fixed — `enforce.py` produces it, the frontends read it: keys `meta`, `tier_counts{Critical/High/Medium/Low}`, `hourly_profile[{hour,pct}]`, `hotspots[{hotspot_id, lat, lon, impact_score, tier, volume, severity, rush_share, peak_hour, dom_violation, dom_station, dom_junction, officers, patrols_per_day, color, patrol_windows[{day,start,end}]}]`, `stations[...]`. **`enforce.py` also writes a `dashboard_data.js` mirror** (`window.PARKSENSE_DATA=...`) because browsers block `fetch()` of local JSON under `file://`; the HTML prefers the embedded copy and falls back to `fetch` over HTTP. If you change a JSON key in `enforce.py`, update both frontends.

## Frontends

- **`dashboard.html`** — the prototype/demo asset. Single self-contained file (Leaflet + leaflet.heat + Google Fonts via CDN, no build step). "ASTraM ops-console" design: dark, **red-scarcity** (only the 13 Critical hotspots are red), survey-ring markers, 7×24 time-risk matrix, priority ladder, station ledger, per-hotspot action panel. `DESIGN_PROMPT.md` is the design brief that produced it; `dashboard_v1_backup.html` is the pre-redesign original (gitignored).
- **`explainer/parksense_explainer.html`** — an interactive learn-the-system walkthrough (study-prep dark theme, 4-phase teaching + live JS demos per stage). Generated by `explainer/build_explainer.py` from `explainer/_content.json` (both build inputs gitignored; the self-contained HTML is the deliverable).

## Verifying changes

There is no test suite. Verify end-to-end by (1) running the 5 stages from a wiped `cache/` and checking each stage's printed stats + asserts pass; (2) rendering the frontends **headless and inspecting them** — Chrome is available at `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome`; use `--headless --screenshot` against `file://$PWD/dashboard.html`, and confirm interactivity (hotspot selection populates the action panel) by injecting a `select(...)` call or reading canvas/DOM state. Truth-check outputs against the raw CSV (top hotspot's volume/station/violation must match). Never claim it works without rendering it.

## Submission & git

- Submit via the HackerEarth web UI (no CLI exists; don't scrape browser creds). Each submitted file < 50 MB; **never submit the raw CSV** — submit `parksense_source.zip` (code + slim cache + dashboard + docs, ~6 MB).
- Repo: `parksense-bengaluru` (private, `Arun07AK`, branch `main`). **Per the user's cross-project rule, never add `Co-Authored-By` lines to commits.**
- Numbers to keep honest everywhere (deck, dashboard, explainer): **298,445** violations · **258** hotspots · **13/39/77/129** tiers · **54** stations · forecast **MAE 0.159 vs 0.293** for one city-wide mean, never "per-hotspot mean" (that is 0.201). A simple formula gets 0.124, and on later dates the model gets 0.140 vs 0.148 for repeating the past; `baselines.py` prints all of these. Compute every stated figure from the data; never fabricate.
