# WindSight — Project Specification (source of truth)

Read this whole file before writing any code. If something here conflicts with your own idea, follow this file.

## 1. Product in one line
A web app for a UK utility's day-ahead trading desk: shows the wind generation forecast that was available at
the day-ahead decision deadline, and quantifies how wrong those forecasts were, so traders can size the extra
power (e.g. thermal) to buy with a known error margin.

## 2. Data sources (Elexon BMRS, no API key needed)
Base URL: `https://data.elexon.co.uk/bmrs/api/v1`

### Actuals — FUELHH
`GET /datasets/FUELHH/stream?publishDateTimeFrom=...&publishDateTimeTo=...&fuelType=WIND`
Row example:
```json
{"dataset":"FUELHH","publishTime":"2026-01-01T02:00:00Z","startTime":"2026-01-01T01:30:00Z",
 "settlementDate":"2026-01-01","settlementPeriod":4,"fuelType":"WIND","generation":14077}
```
- 30-minute resolution. `generation` is in MW.
- Always filter `fuelType == "WIND"` in code too (defensive).
- If the same `startTime` appears more than once, keep the row with the latest `publishTime`.

### Forecasts — WINDFOR
`GET /datasets/WINDFOR/stream?publishDateTimeFrom=...&publishDateTimeTo=...`
- **Hourly** `startTime` resolution. `generation` is in MW.
- Published about 9 times a day (observed publish times UTC: 02:30, 04:30, 07:30, 09:30, 11:30, 12:25, 15:30, 18:30, 22:30).
  Each publish covers roughly the next 3 days.
- Deduplicate on (`publishTime`, `startTime`).
- A full month comes back in a single request (about 20k rows). No pagination is needed, but the HTTP timeout must be at least 60 s.

## 3. Core domain logic

### 3.1 Scope
"Purchase decisions made in January 2026" means **decision days D-1 from 2026-01-01 to 2026-01-31**, so
**delivery days D from 2026-01-02 to 2026-02-01** (UK local days, Europe/London; in January UK time = UTC).

Fetch windows (with buffer):
- WINDFOR publishTime: 2025-12-28T00:00Z → 2026-02-02T00:00Z (each publish only reaches ~21:00 UTC two days ahead, so horizons beyond ~40 h
  do not cover every hour: h=48 has 589/744 points. The UI flags such points as not like-for-like)
- FUELHH publishTime: 2026-01-01T12:00Z → 2026-02-02T12:00Z. Then keep startTime within the delivery days.

### 3.2 Two forecast-selection modes (the heart of the app)
For each target `startTime` T (hourly, the forecast grid):

**Mode A: `decision` (default, the business view)**
- Delivery day D = the Europe/London date of T.
- Decision deadline = **11:00 Europe/London on D-1** (the GB day-ahead auction gate closure). Keep this a single configurable constant.
- The selected forecast = the row for T with the **latest `publishTime` ≤ deadline**.
- In practice this is usually the 09:30 UTC publish on D-1, so the lead time is about 14.5 h to 38.5 h.

**Mode B: `horizon` (analyst view, parameter `horizon_hours` with h between 0 and 72)**
- The selected forecast = the row for T with the **latest `publishTime` ≤ T − h**.

In both modes, if no forecast qualifies for T, skip T (do not invent values). Return
`lead_time_hours = (T − publishTime)` with every selected forecast.

### 3.3 Aligning actuals with forecasts
Forecasts are hourly and actuals are half-hourly. Compare at forecast `startTime`s only, using the actual whose
`startTime` equals T exactly. Pairs with a missing actual are dropped. Document this choice in the README.

### 3.4 Error metrics (error = forecast − actual, in MW)
- Positive error = **over-forecast**: wind came in lower than predicted, so the desk is **short** of power. This is the risky side for the client.
- Report: count, MAE, RMSE, mean error (bias), median absolute error, max over-forecast, max under-forecast,
  nMAE % = MAE / mean(actual) × 100, error percentiles P5, P10, P25, P50, P75, P90, P95.
- **Planning buffer** (key client-facing number): P90 and P95 of **all** errors (forecast − actual), clamped at ≥ 0.
  Meaning: if you buy `forecast − buffer` worth of wind cover, the actual wind falls short of that in only 10% (5%) of hours.
  Phrased as: "Hold X MW of extra cover to be protected in 90% of hours." Also return `coverage_pct` = the empirical
  share of hours where error ≤ buffer (a self-check that should come out at about 90/95).
- **Systematic bias finding (verified by the planner):** the forecast over-states delivered wind by about 1.7 GW on average,
  and the bias grows with the forecast level (≈ +0.2 GW when the forecast is < 5 GW, ≈ +4.6 GW when it is > 20 GW; actuals peak about 17.8 GW
  while decision forecasts reach about 21.4 GW). The likely cause is that FUELHH is metered output *after* curtailment / grid-constraint actions,
  while WINDFOR is not. This is a real data property, not a bug, and a key client insight. Add a breakdown:
  - **by forecast level**: buckets of 2,500 MW on the forecast value → count, bias, MAE, P10/P90 error
- Breakdowns:
  - by hour of day (0–23, UK local): MAE, bias, P10/P90 error
  - error histogram: fixed bins of 500 MW
  - **horizon curve**: for h in {0,1,2,3,4,6,8,12,16,20,24,30,36,42,48}, MAE / RMSE / bias / count in horizon mode
  - by delivery day: MAE and bias per day (to show which days were bad)

### 3.5 Uncertainty band for the forecast chart
For each target T shown in decision mode, band = forecast − P90(error at that hour of day) to forecast − P10(error at that hour of day),
computed over the whole January dataset. Clip at 0. Label it in the UI as "80% historical error band (in-sample)".

## 4. Architecture
```
app/                         # repo root
  api/index.py               # Vercel serverless entry: `from backend.app.main import app`
  backend/
    app/
      __init__.py
      main.py                # FastAPI app, routes under /api
      config.py              # constants: base URL, windows, deadline hour, timezone
      elexon.py              # HTTP client (httpx), fetch + parse + dedupe
      data_store.py          # loads data once: live fetch → fall back to snapshot JSON; in-memory cache
      selection.py           # pure functions: decision/horizon forecast selection, alignment
      metrics.py             # pure functions: all metrics in 3.4/3.5
      schemas.py             # pydantic response models
    data/snapshot.json       # committed snapshot of the January data (fallback + tests)
    scripts/build_snapshot.py
    tests/                   # pytest
    requirements.txt
  frontend/                  # Vite + React + TypeScript + Recharts + Tailwind
  Dockerfile                 # multi-stage: build frontend, serve with FastAPI (uvicorn) on :8000
  docker-compose.yml
  vercel.json
  requirements.txt           # root copy for Vercel (= backend/requirements.txt)
  README.md
```
Rules:
- Python 3.11+, FastAPI, httpx, pydantic v2. **No pandas or numpy** (keeps Vercel cold starts small). The stdlib is enough for 20k rows.
- `selection.py` and `metrics.py` must be **pure** (no I/O) and fully unit-tested.
- Times: parse everything as timezone-aware UTC datetimes; use `zoneinfo.ZoneInfo("Europe/London")` for the deadline and local hour.
- Data loading: on first request, try the live Elexon fetch (timeout 60 s). On failure, load `backend/data/snapshot.json`.
  An env var `DATA_SOURCE=snapshot|live|auto` (default `auto`) controls this. Cache the result in-process.
  On Vercel, default to `snapshot` to avoid slow cold starts.
- In Docker, FastAPI also serves the built frontend (static files) so a single container runs everything.

## 5. API contract (all JSON, all under `/api`)
| Method & path | Params | Returns |
|---|---|---|
| GET `/api/health` | – | `{status, data_source, actual_rows, forecast_rows}` |
| GET `/api/meta` | – | delivery date range, decision deadline rule text, list of publish times, available horizons |
| GET `/api/series` | `mode=decision\|horizon`, `horizon_hours`, `start`, `end` (dates, optional) | list of `{start_time, actual_mw, forecast_mw, publish_time, lead_time_hours, band_low_mw, band_high_mw}`; band fields only in decision mode |
| GET `/api/day` | `delivery_date=YYYY-MM-DD` | decision forecast, actuals (half-hourly), **all forecast vintages** for that day `[{publish_time, points:[{start_time, forecast_mw}]}]`, day summary (forecast energy MWh, actual energy MWh, MAE, bias) |
| GET `/api/accuracy` | `mode`, `horizon_hours` | the summary metrics, planning buffer, by-hour, histogram, by-day |
| GET `/api/horizon-curve` | – | list per horizon from 3.4 |

Validation: return 422 for a bad mode, a horizon outside 0–72, or a date outside range.

## 6. Frontend (single page, three tabs)
1. **Day-Ahead View**: date picker (delivery day). Line chart: decision forecast (bold), actual (half-hourly),
   80% error band (shaded), and optionally the other forecast vintages (thin, toggleable). KPI cards: forecast energy,
   actual energy, day MAE, the decision forecast's publish time and lead time.
2. **Forecast Accuracy**: mode toggle (Decision deadline / Custom horizon slider 0–48 h). KPI cards: MAE, RMSE, bias,
   nMAE %, **planning buffer P90**. Charts: actual vs forecast over the month, error by hour of day (bar + P10–P90),
   error histogram, MAE per delivery day, **bias by forecast level** (bar chart). Above it, a callout:
   "The forecast over-states delivered wind, most strongly on windy days. A naive buyer would be short by X MW on average."
3. **Horizon Analysis**: MAE/RMSE vs horizon line chart. Caption: "how forecast quality decays with lead time".

Plus a short "Methodology" section/drawer explaining the deadline rule, the sign convention and the alignment.
Style: clean, professional, Tailwind, a light theme. Units always MW / MWh. Timestamps shown in UK time.
Loading and error states are required.

## 7. Quality bar
- `pytest` passes; tests cover the deadline boundary (a publish exactly at the deadline is included, 1 minute after is excluded),
  the horizon boundary, dedupe, missing actuals, metric correctness on hand-computed tiny data, and API 200/422 using the snapshot.
- `ruff` clean. Frontend `npm run build` passes with no TypeScript errors.
- README: what it is, a file/dir map, how to run (docker compose, and local dev), methodology, live URL,
  and an **"AI tools used" section** (Claude Opus for design/planning, Claude Sonnet for implementation).

## 8. Bias-corrected forecast (phase 2), designed and prototyped by the planner

### 8.1 Goal
Remove the systematic over-forecast (section 3.4) with a simple, explainable correction, and prove it **out-of-sample**.
Also give an honest, out-of-sample planning buffer, which replaces the in-sample caveat.

### 8.2 The no-peeking rule (most important)
The correction for delivery day D may only use information a trader had at the decision deadline (11:00 UK on D-1).
Actuals for D-1 are incomplete at that time, so **train only on delivery days ≤ D-2** (expanding window).
Require **at least 7 training days**, so corrected results exist for delivery days **2026-01-10 … 2026-02-01** (D-2 must leave 7 full training days: 2–8 Jan).
Every comparison (raw vs corrected) must use **exactly the same set of hours**. Never compare across different hours.

### 8.3 Models (all fitted on decision-mode pairs: forecast_mw → actual_mw)
- `raw`: the Elexon decision forecast, unchanged (the baseline).
- `constant`: forecast − mean(training error).
- `linear` (**the default product model**): ordinary least squares, actual = a + b·forecast. Prediction clipped at ≥ 0.
  Closed-form OLS in pure Python (no numpy). Refit for every delivery day (walk-forward).

### 8.4 Out-of-sample planning buffer
For each test day D: buffer_P90(D) = P90 of the model's **training** errors (same percentile function as metrics.py);
likewise P95. Realised coverage = the share of test hours where (prediction − actual) ≤ buffer for that day.
Report this for `raw` and `linear`. This is the honest version of the section 3.4 buffer.

### 8.5 Reference numbers from the planner's prototype (for verification)
Test set: delivery days 10 Jan – 1 Feb, 552 hours. Tolerance: MAE/bias/RMSE within ±1%; coverage within ±1.5 pp
(the prototype used a nearest-rank percentile, while the app uses linear interpolation).
| model | MAE | bias | RMSE | OOS P90 coverage |
|---|---|---|---|---|
| raw | 2,103 | +1,856 | 2,630 | 85.1% |
| constant | 1,501 | +303 | 1,962 | n/a |
| linear | 1,266 | +264 | 1,685 | 89.3% |
If the implementation is far outside these numbers, suspect leakage (training on D or D-1) or misaligned hours.

### 8.6 Caveats to state in the UI and README
One month of data; a linear model can't capture non-linear curtailment perfectly; coefficients drift as the window grows
(show them); this is a pilot model, not a production forecast.
