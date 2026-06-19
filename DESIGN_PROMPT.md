=========================================================================
PASTE-READY PROMPT FOR CLAUDE DESIGN — "ParkSense Bengaluru" UI UPGRADE
=========================================================================

You are upgrading an existing, working single-file dashboard into a genuinely
designed traffic-control-command-center instrument. Do not rebuild from scratch
and do not change behavior — re-skin and re-compose the existing UI to the spec
below. The output stays one self-contained `dashboard.html` that loads
`dashboard_data.json`, uses Leaflet for the map, is double-clickable with NO
build step, and keeps the current 3-column layout and every feature.

---------------------------------------------------------------------
0. PRODUCT, AUDIENCE, AND THE ONE MEMORABLE IDEA
---------------------------------------------------------------------
PRODUCT: "ParkSense Bengaluru" — an illegal-parking intelligence console for the
Bengaluru Traffic Police. It analyzes 298,445 real geo-tagged violations
(Nov 2023–Apr 2024), ranks 258 hotspots into 13 Critical / 39 High / 77 Medium /
129 Low, scores congestion impact 0–100, and uses a LightGBM forecast to predict
WHEN each hotspot peaks (hour × day-of-week), producing a per-hotspot enforcement
plan (officers, patrols/day, patrol windows) and 54 police-station rollups.

AUDIENCE: Bengaluru Traffic Police leadership + Flipkart engineers. It must read
as a deployed operational instrument — an ASTraM-grade ops console on a control-
room wall — NOT a consumer app, NOT a marketing site, NOT a SaaS dashboard.

FRAME OF MIND: This is a PANEL, not a dashboard. It is an ANALYSIS + FORECASTING
console over a CLOSED HISTORICAL WINDOW (Nov 2023–Apr 2024) — it is NOT a real-time
feed. Drop every "live" pretense: no "LIVE" label, no fake real-time pulse. Use the
state language "DATA WINDOW" and "FORECAST" instead. Credibility comes from looking
like a calibrated analytical instrument, not from faking a stream. Every pixel must
carry, label, or separate a number.

THE ONE MEMORABLE IDEA — RED SCARCITY:
A dark tactical city map where the 13 Critical hotspots are the ONLY things in alarm
red, while all 245 others sit in cool steel / cyan / orange, beside a hard-edged
PRIORITY LADDER with H002 Shivajinagar at rank 01 showing 18,590 in large mono.
ONE color = danger, used 13 times out of 258. The restraint IS the design. Critical
hotspots are distinguished by FORM, not motion — a double hairline ring + a small
solid red center dot, and they are the only markers carrying a permanent label.
Stillness + the only red + the only labels = unmissable, with no screensaver motion.

---------------------------------------------------------------------
1. COLOR SYSTEM (exact hex + semantic meaning)
---------------------------------------------------------------------
SUBSTRATE (cool near-black, ascending lightness — separation is by one lightness
step + a hairline, NEVER by shadow):
  --void:     #070A0F   page background / dead zones
  --surface:  #0C111A   panel background
  --raised:   #131B29   raised record / hover target
  --hover:    #1B2533   active hover state
  --hairline: #26323F   primary 1px structural rule (the most-used color)
  --hairline-faint: #1E2733   secondary divider / grid

INK (warm-neutral cool greys — NEVER pure white):
  --ink-hi:   #E6EDF3   primary readouts
  --ink-mid:  #9FB0C0   labels
  --ink-low:  #6C7A8A   captions, units, IDs at rest, status strip
  (Legibility floor: --ink-low is permitted ONLY on --surface/--raised or lighter,
   NEVER on --void. See §9.)

TIER RAMP — a true cool→warm THERMAL severity axis (sequential, never rainbow).
This ordering is deliberate: it keeps all warm amber reserved for "active/selected,"
and varies BOTH hue and lightness so tiers survive projector glare and color-blindness:
  --tier-low:      #44586E   LOW       (cold steel-blue — monitored)
  --tier-medium:   #58B0C4   MEDIUM    (cool cyan-teal)
  --tier-high:     #E8852B   HIGH      (hot orange — first warm tier)
  --tier-critical: #FF3B30   CRITICAL  (alarm red)

INTERACTIVE / SELECTION ACCENT (one only):
  --signal:   #FBBF24   active / selected / forecast-peak marker, cursor, selected-
                        row underline, the LightGBM peak-cell outline. Warm amber —
                        it can never be confused with a tier because no tier is amber.

THE SINGLE ALARM ACCENT — red `--tier-critical #FF3B30` — is RESERVED and ABSOLUTE.
It appears in EXACTLY these places and nowhere else: (1) the 13 Critical map markers,
(2) Critical-tier rows/chips in the priority ladder, (3) the impact bar/numeral when
impact ≥ 85, (4) an OVERDUE/uncovered Critical patrol window. Never on buttons, hovers,
axes, chart fills, or decoration.

OPERATIONAL STATE COLORS (dispatch loop, §4):
  --state-assigned: #3FB37F   ASSIGNED / covered
  --state-open:     #6C7A8A   UNASSIGNED (deliberately dim, = --ink-low)
  --state-overdue:  #FF3B30   uncovered Critical window (borrows alarm — justified)
No other greens anywhere.

GLOBAL TIER CUTOFFS (define once, reuse for heat ramp, time-matrix cells, impact band,
and markers): Critical impact ≥85 (or Critical flag) → red; High 60–84 → orange;
Medium 35–59 → cyan; Low <35 → steel-blue.

COLOR-BLIND REDUNDANCY (non-negotiable for a police tool): tier is ALWAYS encoded by
a SECOND channel besides color — marker ring weight (Low 1px / Medium 1.5px / High 2px /
Critical double-ring) AND a single mono tier letter glyph (L / M / H / C) in ledger rows.
Severity must be legible to a deuteranope and at 3m on a washed-out projector.

---------------------------------------------------------------------
2. TYPOGRAPHY (specific fonts, free + Google-Fonts-loadable, exact roles)
---------------------------------------------------------------------
All families load from Google Fonts so what's designed is what ships. No paid foundry
fonts, no "(or)" fallbacks that punt the decision.

  • IBM Plex Mono — EVERY number that is data: all counts, impact scores, coords,
    timestamps, officer/patrol figures, axis ticks, ranks, units. Tabular, right-
    aligned, columns align to the pixel. ALSO used for every label below 12px (10–11px
    mono caps, +0.06em tracking) — condensed faces are unreadable that small at wall
    distance, so small caps live in Plex Mono. Weights: 400 body figures, 500
    emphasized readouts, 600 for the rank-01 count and the one big impact numeral.
    `font-variant-numeric: tabular-nums` wherever figures appear.

  • Saira Semi Condensed — labels ≥12px ONLY: panel titles (UPPERCASE, +0.06em),
    station/place names, button text, KPI labels. 500/600 weight, 700 for section
    headers only.

  • Saira 700 (non-condensed) — the masthead wordmark ONLY. One use.

  • Public Sans — prose ONLY: the "why this rank" explanation, tooltips, station
    notes. Never for data, never for labels.

TYPE SCALE (tight): 10 / 11 / 12 / 13 / 16 / 22 / 34. The panel lives at 11–13.
Large type is reserved for EXACTLY two things: the selected hotspot's impact numeral
(34px) and the rank-01 count (22px). Line-height 1.25 on data, 1.5 on prose.

---------------------------------------------------------------------
3. LAYOUT (refinements to the existing 3-column control room)
---------------------------------------------------------------------
Keep the 3-column structure. Everything sits inside one 1px --hairline frame; top rail
+ bottom status strip make it one continuous console. CORNERS ARE SQUARE: 0px on
structural panels, 2px max on chips/buttons only. ZERO outer page margin. Separation is
ALWAYS hairline + one lightness step — never gaps + shadows. The MAP is the dominant
column and the gravitational center (it is the city); the rails are gauges reading off it.

  • LEFT RAIL (300px fixed) — "City State": tier legend as a COUNT LEDGER (swatch ·
    LABEL · right-aligned mono count); then the TIME-RISK panel (§5); then the scrollable
    STATION LEDGER (station name left / violation count + critical-count right). A 1px
    hairline between every row.

  • CENTER (fluid, dominant) — the Leaflet map (§4). Always the largest object on screen.

  • RIGHT RAIL (360px fixed) — "Action": PRIORITY LADDER on top (hero), per-hotspot
    DETAIL/ACTION panel below.

TOP RAIL (~52px): left = wordmark + a data-source affiliation line
`SRC · BENGALURU TRAFFIC POLICE` (NOT a fake "-class" certification badge); center =
KPI cluster as LABEL-over-MONO gauges, hairline-separated:
`VIOLATIONS 298,445 · HOTSPOTS 258 · CRITICAL 13 · STATIONS 54` — `CRITICAL 13` is the
ONLY red KPI; right = state tags `DATA WINDOW · NOV 2023–APR 2024` and `FORECAST · LightGBM`.
NO live pulse dot. NO running wall-clock.

BOTTOM STATUS STRIP (~24px, 10px Plex Mono --ink-low, static and factual):
`SRC: BTP VIOLATION FEED · REC: 298,445 · MODEL: LightGBM (hour × DOW) ·
DATA WINDOW: NOV 2023–APR 2024 · MAP CTR: 12.9716°N 77.5946°E`.

THE OPERATOR ACTION LOOP (domain-critical — the credibility move for this audience):
the detail/action panel is NOT read-only. It carries:
  - a DISPATCH-STATE chip per hotspot: `UNASSIGNED / ASSIGNED / PATROLLED`
    (state shown via --state-* inks + --signal selection language, never red except overdue),
  - an explicit REQUIRED-vs-AVAILABLE officers delta — `REQ 6 · AVL 4 · ▼2` — the single
    most operationally credible element on the screen,
  - action affordances `ASSIGN / ACKNOWLEDGE / MARK PATROLLED` as SQUARE hairline buttons
    (no pills, no red). These can be local-state-only toggles; they need not persist.

DENSITY IS BIMODAL: the ladders and lists are DENSE (≈36px rows, hairline dividers,
tabular mono, no card padding — a designed spreadsheet). The impact numeral and the two
deploy figures get GENEROUS whitespace — marking them as the actionable focal points.

---------------------------------------------------------------------
4. MAP TREATMENT (Leaflet — concrete and copy-pasteable)
---------------------------------------------------------------------
  • BASEMAP: CARTO Dark Matter NO-LABELS raster tiles —
    `https://{s}.basemaps.cartocdn.com/dark_nolabels/{z}/{x}/{y}{r}.png` — a real
    label-free published tileset. Push it back with CSS on the tile pane:
    `filter: saturate(0.35) brightness(0.65) contrast(1.05);`. The city is a colorless
    substrate; only ParkSense data carries color.

  • HEAT LAYER: leaflet.heat, `max ~0.45`, single-hue ramp keyed to the §1 cutoffs:
    `{0.0:'rgba(68,88,110,0)', 0.4:'rgba(88,176,196,0.35)', 0.75:'#E8852B', 1.0:'#FF3B30'}`.
    Apply the glow via the heat canvas's own `globalCompositeOperation = 'lighter'`
    (NOT CSS mix-blend-mode, which no-ops across Leaflet's stacking context). Subtle at
    rest — ground-truth texture, not paint.

  • ZOOM-GATE the two data layers so they never muddy each other: at city zoom the heat
    wash dominates and only the 13 Critical rings show; as the user zooms in / selects,
    fade the wash down and bring the tiered rings up as the primary layer.

  • MARKERS = hairline survey RINGS, not filled balloons: tier-color stroke + small filled
    center dot. RADIUS via sqrt so H002 isn't a screen-eating blob and Low stays visible:
    `clamp(6, 6 + 5*sqrt(volume/1000), 34)` px. CRITICAL = DOUBLE ring (drawn as four short
    arcs with N/E/S/W gaps — a surveyor's registration mark, NOT a weapons reticle) + solid
    red center dot, static. High/Medium/Low = single static ring at the §1 weights.

  • SELECTION: a teal/amber --signal "registered" lock — the selected ring does ONE
    expand-pulse and two short 1px --signal ticks appear flush at the marker's N and W
    edges and snap inward ~6px (≤200ms). A tight in-place instrument lock — NOT lines
    flying in from off-screen, NOT a glow.

  • LABELS EARNED: ONLY the 13 Critical hotspots carry a permanent leader-line callout —
    a 1px line to a mono tag on a --surface chip with a 1px hairline: `H002 · 18,590`.
    Everything else reveals its tag on hover/select only. An annotated recon photo, not a
    confetti of pins.

  • Faint lat/lon graticule hairlines at fixed intervals in --hairline-faint, tying the
    map to the panel grid. Map-viewport corner ticks ONLY (L-ticks at the four map corners,
    each carrying a static corner coordinate so they are functional) — NO corner ticks on
    panels or the outer frame.

  • Cursor readout: NO per-pixel lat/lon theater. On hover, the status strip shows the
    POLICE-STATION JURISDICTION under the cursor (`JURIS: SHIVAJINAGAR PS`) — operationally
    meaningful to a cop. (If station polygons aren't available in the data, omit this rather
    than fake it.)

  • NO scanlines, NO CRT texture, NO blur, NO glass. Crisp matte LCD, like the real video
    wall it claims to be.

---------------------------------------------------------------------
5. DATA-VIZ (de-clichéd; findings COMPUTED from the real data, never hardcoded)
---------------------------------------------------------------------
Every stated "finding" caption must be COMPUTED at render time from the actual
`dashboard_data.json` records — the design provides the FORMAT, the code provides the
NUMBER. Never write a guessed statistic into the markup. Shared rules: numbers right-
aligned/tabular; axes as 1px hairlines with mono ticks; no gridlines beyond a single
baseline; no library tooltips (custom mono readouts); one ramp color per chart; no
gradient fills except the map heat layer; no rounded bar caps; no pie/donut.

  • TIME-RISK (replaces the single radial clock):
    - PRIMARY: a 7×24 DAY-OF-WEEK × HOUR heat matrix. Rows = Mon–Sun (Saira SC caps),
      cols = 00–23 (Plex Mono ticks), each cell tinted by the §1 tier ramp to violation
      intensity; the LightGBM-predicted peak cell(s) carry a thin --signal outline. This
      is the HONEST forecast viz — it preserves the hour × day-of-week axis the product's
      whole "when it peaks" claim depends on, which a single 24h clock throws away. Build
      it from `hourly_profile` and per-hotspot `peak_hour` / `patrol_windows`.
    - SECONDARY: a 24-cell horizontal HOUR STRIP (mono 00–23 labels, tier-colored cells)
      for the all-days aggregate, with a 1px dashed --ink-low MEAN line at the mean of the
      24 displayed bars (labeled `MEAN`, so peaks read as deviations), and a one-line mono
      caption stating the COMPUTED finding (e.g. `{X}% OF VIOLATIONS FALL {computed window}` —
      format fixed, value live). When a hotspot is selected the strip recomputes to that
      hotspot's profile (header tag flips `[ CITY ]` → `[ HOTSPOT ]`).
    - A radial 24-spoke "clock" is OPTIONAL flourish only — never instead of the matrix,
      and only if built as a faithful labeled instrument (concentric scale, mono rim ticks
      at 00/06/12/18).

  • PRIORITY LADDER (right hero): dense ranked rows, each ≈36px and square:
    `RANK` (mono 01–) · tier swatch + L/M/H/C glyph · `HXXX` · station name (Saira SC,
    ellipsis truncation) · right-aligned tabular count · a thin 1px tier-color magnitude
    bar UNDER the row, width ∝ count. 1px-ruled rows. Rank-01 row slightly taller, count in
    600. Critical rows carry the red left bar. Selected row → --raised background + a 1px
    --signal underline that draws L→R. Axis scale labeled ONCE at the foot of the ladder
    (`0 ──── 18,590`), never on every row.

  • IMPACT SCORE (the one big moment — DE-SPEEDOMETER-ED): a giant 34px Plex Mono numeral
    over a thin horizontal 0–100 deviation bar with hairline ticks every 10 and a single
    threshold tick at 85 (the Critical cutoff). The bar fills to the value in the tier color
    (red iff ≥85). NO needle, NO 270° arc, NO donut, NO glossy fill, NO gradient. Honest
    linear scale beats a car dashboard. (Alternatively a 20-segment horizontal bar filled in
    tier color — segmented ticks read as instrumentation. Never a radial gauge.)

  • STATS (BREAK THE SYMMETRY — not six identical boxes): lead value large (violations),
    supporting figures (officers REQ/AVL, patrols/day, rank, dom_violation, dom_station,
    dom_junction) smaller, hairline-separated, sized by importance. No uniform 2×3 grid.

  • "WHY THIS RANK" (REAL bars, not ASCII): mono-labeled factor rows
    (`VOLUME · RECENCY · CONGESTION`) each with a RENDERED 1px hairline magnitude bar in
    neutral ink (--signal only if that factor is the dominant driver). NO Unicode `████░`
    block bars — faux-terminal blocks are a slop tell.

  • PATROL-WINDOW ROSTER: a 7-day × 24h Gantt — day rows (Mon–Sun, Saira SC caps) with
    recommended windows from `patrol_windows` as solid --signal blocks; suppress hour
    gridlines except 06/12/18. State coloring per §1: ASSIGNED → --state-assigned + 1px
    check tick; UNASSIGNED → --state-open outline; an uncovered Critical window →
    --state-overdue (red). The LightGBM peak window gets a thin --signal outline, tying
    back to the §5 matrix. Officers/patrols as two DEPLOY readouts: big Saira numeral +
    mono unit (`04 OFFICERS`, `03 PATROLS/DAY`), 1px tier-colored top border — the only
    elements with generous internal whitespace.

  • STATION LEDGER: same dense ledger-table treatment + an inline single-hue mono sparkbar
    for each station's relative load. Axis-less, authored.

---------------------------------------------------------------------
6. MOTION (instrument-restrained — motion means a STATE CHANGED, never the passage of time)
---------------------------------------------------------------------
Easing `cubic-bezier(0.2, 0, 0, 1)` — fast-out, decisive settle. 120–260ms. No spring,
no bounce, no overshoot, no cascade-for-delight.

  • BOOT (~1.0–1.2s, "calibration," NOT an odometer): hairline frame draws in
    (rail → side rules → bottom strip); map base fades, heat blooms 0→0.45; markers stroke
    on in tier order Low→Medium→High→CRITICAL LAST so the eye lands on red; ladder rows
    rule-in top→bottom and magnitude bars wipe to width ONCE. KPI readouts do a fast HARD
    reveal — show `----` then SNAP to value (a self-test flash), NOT a 0→N count-up tween.
    (Exception: the single `298,445` total may roll up exactly ONCE on first load, ≤600ms.)

  • SELECTION: pan (never zoom) ~220ms; the in-place marker lock (§4); detail content swaps
    in 120ms (no slide); the impact bar fills 0→value ONCE (~400ms) — the single earned
    "satisfying" motion. The hero numeral SNAPS to value on selection (never re-spins — an
    instrument does not re-roll the odometer on every click).

  • NO ambient breathing / heartbeat. Critical markers are distinguished by FORM, not pulse.
    Reserve any pulse for a genuine alarm condition only (e.g. a Critical hotspot whose
    forecast peak falls inside the selected time window blinks ONCE, slowly, on selection).
    Perpetual motion is a screensaver that fatigues a wall-screen operator into ignoring
    real alerts — delete it.

  • HOVER: 120ms lightness lift (--surface → --hover) + hairline brightens. No scale, no
    shadow bloom.

  • Honor `prefers-reduced-motion`: kill all wipes/pulses, keep instant state changes.

---------------------------------------------------------------------
7. TEXTURE & ATMOSPHERE (keep the credible, cut the costume — budget of THREE, max)
---------------------------------------------------------------------
  1. ENGINEERING GRATICULE: a faint 1px coordinate grid in --hairline-faint over --void
     dead zones (header bg, inter-bay seams) and faintly near the map — major lines ~80px
     @ 3%, minor ~16px @ 1.5%. Never over data panels or the map face.
  2. FILM GRAIN: 1.5% monochrome noise over the field to give the black tooth — one value,
     applied once. (Flat black reads unfinished; grained black reads as a screen.)
  3. CORNER VIGNETTE: ~5% radial darkening toward --void, so the lit center map feels like
     a monitor in a dim room.

HAIRLINE-AS-SKELETON is the dominant texture — commit fully: 1px --hairline rules between
every record, under every panel header, framing the masthead. Rules do the work shadows do
in SaaS. Panel headers = 10px Plex Mono caps --ink-mid + a hairline beneath + a right-aligned
FACTUAL status tag (`258 ZONES`, `FORECAST`, `[ LOCKED ]`) — NEVER a `◉ LIVE` dot.

Provenance footer along the bottom hairline, mono --ink-low:
`SOURCE · BTP FIELD REPORTS · NOV 2023–APR 2024 · 298,445 RECORDS · 100% GEO-TAGGED ·
MODEL: LightGBM`. A real chart-credit dataline — signals rigor and is photogenic for judges.

CUT ENTIRELY: scanlines / CRT texture; per-pixel cursor lat/lon; corner ticks anywhere but
the map viewport; any bright "paper" slab; any sound toggle.

---------------------------------------------------------------------
8. LEGIBILITY FLOOR (non-negotiable — this is judged on a bright projector)
---------------------------------------------------------------------
This screen will be shown on a washed-out conference-room projector to police leadership;
the near-black aesthetic must not disappear in glare.
  • All DATA text ≥ 4.5:1 against its panel; all LABELS/units ≥ 3:1.
  • --ink-low is permitted ONLY on --surface/--raised, NEVER on --void.
  • Tier colors must be distinguishable at 3m — the cool→warm ramp (§1) varies both hue
    and lightness for exactly this reason; severity also carries the redundant ring-weight +
    L/M/H/C glyph.
  • Red #FF3B30 is the one color guaranteed to punch through glare — which is precisely why
    it is rationed to true severity only.

States: empty/no-selection → the right rail shows a quiet `SELECT A HOTSPOT` prompt in mono
caps, not a blank panel. Loading → the rule-draw skeleton (no shimmer), data fills after
rules land.

---------------------------------------------------------------------
9. DO NOT — AI-SLOP TELLS TO AVOID (forbidden by name)
---------------------------------------------------------------------
  • NO purple/violet anywhere; no gradients-on-white.
  • NO glassmorphism / backdrop-blur / frosted panels.
  • NO Inter, Roboto, Poppins, system-ui, or any paid font that silently falls back
    (no Söhne, no GT/Grilli/Klim faces). Only the §2 Google fonts.
  • NO pastel multi-color or rainbow/categorical data-viz palettes.
  • NO centered hero with a gradient headline.
  • NO emoji as icons — hairline SVG / geometric glyphs only.
  • NO uniformly rounded cards with identical drop shadows; NO rounded pill buttons;
    corners are square (2px max on chips only); shadows are banned (separation = hairline
    + lightness).
  • NO the symmetric 3-feature-card row or its 2×3 identical-cell cousin.
  • NO 3D blobs / decorative illustration; NO gratuitous whitespace; NO "Lorem ipsum."
  • NO fake "LIVE" pulse dots or running clocks on historical data.
  • NO KPI count-up odometer tweens (one exception: the single total, once, on load).
  • NO CRT / scanline texture.
  • NO needle-on-arc speedometer or donut gauges.
  • NO Unicode `████` block-bar charts — render real 1px bars.
  • NO per-pixel lat/lon cursor theater.
  • NO tactical corner ticks anywhere but the map viewport; NO fake "-class" certification
    badges.
  • NO ambient / perpetual breathing motion; NO video-game HUD lines flying in from off-screen.
  • NO weapons/targeting/drone-strike language — this is civic survey/radar/console instrumentation.
  • NO green "success" gloss; the only greens are the §1 dispatch states.

---------------------------------------------------------------------
10. HARD CONSTRAINTS — PRESERVE FUNCTIONALITY & DATA CONTRACT
---------------------------------------------------------------------
  • Output stays ONE self-contained `dashboard.html` that loads `dashboard_data.json`,
    uses Leaflet for the map, is DOUBLE-CLICKABLE with NO build step / no framework /
    no bundler. CDN links (Leaflet, leaflet.heat, Google Fonts) are fine.
  • Keep the data contract EXACTLY. `dashboard_data.json` keys:
    `meta`, `tier_counts{Critical/High/Medium/Low}`, `hourly_profile[{hour,pct}]`,
    `hotspots[{hotspot_id, lat, lon, impact_score, tier, volume, severity, rush_share,
    peak_hour, dom_violation, dom_station, dom_junction, officers, patrols_per_day, color,
    patrol_windows[{day,start,end}]}]`, `stations[...]`. Read these keys; do not rename,
    add required keys, or change shapes. (You MAY ignore the per-hotspot `color` field and
    derive color from `tier` via §1 — that's a re-skin choice, not a contract change.)
  • Keep ALL current features: tier legend, 24h clock (now upgraded to the §5 matrix +
    hour strip), station list, heat map, priority queue, and detail/action panel.
  • Keep the 3-column control-room layout.
  • Use ALL REAL numbers and labels from the data — 298,445 violations, 258 hotspots,
    13/39/77/129 tiers, 54 stations, H002 Shivajinagar (impact 100, 18,590 violations,
    WRONG PARKING), etc. Compute every chart and every stated finding from the actual
    records. NEVER invent, placeholder, round-for-looks, or fake any data point, statistic,
    station name, or coordinate. If a value isn't in the data, omit the element — do not fabricate it.

=========================================================================
END OF PROMPT
=========================================================================
