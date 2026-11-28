# WindSight: day-ahead wind forecast intelligence

WindSight is built for a UK utility's day-ahead trading desk. For any delivery day it shows the GB wind
generation forecast that was actually available at the day-ahead decision deadline, compares it with what
the wind fleet delivered, and measures how wrong those forecasts were, so a trader can size extra cover
(for example thermal) with a known historical error margin. It covers purchase decisions made in January
2026 (delivery days 2 January to 1 February), using public Elexon BMRS data.

**It is a backtest, not a forecast of the future:** it replays past decisions, because forecast accuracy can
only be measured once actual generation is known.

**Live app:** https://windsight-rwkjni.vercel.app

## Key findings

Decision-deadline forecasts, 744 delivery hours. Error = forecast − actual.

| Metric | Value |
|---|---|
| MAE | 1,996 MW |
| RMSE | 2,499 MW |
| Bias (mean error) | +1,728 MW (over-forecast) |
| nMAE (MAE ÷ mean actual) | 17.7% |
| Planning buffer P90 | **4,184 MW** (covers 89.9% of hours, in-sample) |
| Planning buffer P95 | 5,319 MW (covers 94.9% of hours, in-sample) |

**The forecast runs high, and by more when it forecasts more wind.**

| Forecast level (GW) | Hours | Bias (MW) | MAE (MW) |
|---|---|---|---|
| 2.5–5 | 31 | +201 | 1,257 |
| 5–7.5 | 85 | +384 | 1,221 |
| 7.5–10 | 125 | +1,066 | 1,566 |
| 10–12.5 | 121 | +1,641 | 1,744 |
| 12.5–15 | 85 | +1,151 | 1,329 |
| 15–17.5 | 93 | +1,697 | 1,749 |
| 17.5–20 | 160 | +2,844 | 2,846 |
| 20–22.5 | 44 | +4,641 | 4,641 |

The trend is clear but not strictly monotonic (the 12.5–15 GW bucket dips).

**Accuracy decays with lead time.** MAE rises from 1,685 MW at a 1 h horizon to 2,216 MW at 42 h (both over
all 744 hours). At 48 h it is 2,301 MW, but over only 589 hours, so that point is not like-for-like.

These numbers describe one month. They are not evidence about other seasons or years.

## Phase 2: bias-corrected forecast

A simple linear correction of the decision forecast, tested **out-of-sample**: every prediction comes from a
model that had never seen that day. Test range: delivery days **10 January to 1 February** (23 days,
552 hours), identical for every model.

| Model | MAE (MW) | RMSE (MW) | Bias (MW) | Mean P90 buffer (MW) | Realised P90 coverage | Realised P95 coverage |
|---|---|---|---|---|---|---|
| Raw forecast | 2,103 | 2,630 | +1,856 | 4,136 | 85.1% | 88.9% |
| Constant offset | 1,501 | 1,962 | +303 | 2,583 | 85.1% | 88.9% |
| **Linear** | **1,266** | **1,685** | **+264** | **2,198** | **89.1%** | **90.9%** |

- **Raw → linear: MAE 2,103 → 1,266 MW, 40% lower** (RMSE 36% lower). Linear was better on 19 of the 23 days.
- **Honest buffer coverage (target 90%):** the raw forecast's P90 buffer covered only 85.1% of unseen hours;
  the linear model's covered 89.1%, with a buffer about half the size. P95 buffers fall short for both.
- The raw MAE here (2,103) differs from the headline 1,996 because it covers only the test days.

**Method.** Corrected = max(0, a + b × forecast), fitted by ordinary least squares on decision-mode pairs and
refitted for every delivery day D (walk-forward, expanding window). **No peeking:** training uses only
delivery days ≤ D−2, because D−1 is unfinished at the 11:00 deadline, and needs at least 7 such days, so the
first test day is 10 January. The buffer for D is the P90/P95 of the model's training errors (clamped at
zero); coverage is measured on D. "Constant" subtracts the mean training error instead.

**Caveats.** One month of data. A straight line cannot capture non-linear curtailment perfectly. The
coefficients drift considerably as the window grows (a ranges from 356 to 2,227 MW and b from 0.70 to 0.86
across the test days). The corrected
forecast still runs high on average. This is a pilot model, not a production forecast.

## Methodology

- **Decision deadline (default view).** For delivery day D, each hour uses the latest forecast published at
  or before **11:00 Europe/London on D-1**. A publish exactly at the deadline counts. In this dataset that
  is always the 09:30 publish, giving lead times of 14.5 to 37.5 hours.
- **Horizon mode.** For a target time T and a horizon h (0–72 h), the latest forecast published at or before
  T − h. Hours with no qualifying forecast are skipped, never filled in.
- **Alignment.** Forecasts are hourly and actuals half-hourly. They are compared only at the forecast start
  time, using the actual with exactly the same start time. Hours without an actual are dropped. Day energy
  totals use every available point (forecast MW × 1 h, actual MW × 0.5 h).
- **Sign convention.** Error = forecast − actual, in MW. **Positive = over-forecast**: wind came in lower
  than predicted, so the desk is short.
- **Planning buffer.** P90 and P95 of *all* errors, clamped at zero. `coverage_pct` is the share of hours
  whose error was within the buffer. Percentiles use linear interpolation.
- **Error band.** Forecast − P90 to forecast − P10 of the errors for that UK hour of day, floored at zero.
  It is **in-sample**: computed from the whole month, including the day being shown.
- **Long-horizon coverage.** Each WINDFOR publish stops at 21:00 UTC two days after it is made. All 744 hours
  are covered up to 43 h; from 44 h coverage falls (713 hours at 44 h, 589 at 48 h, none at 72 h). The UI
  flags these points.
- **Why the bias (likely, not verified).** FUELHH actuals are metered output *after* curtailment and
  grid-constraint actions, while the WINDFOR forecast is not. That would explain a gap that widens on windy
  days. We have not confirmed it against curtailment data.

## Architecture

```
Elexon BMRS (FUELHH actuals, WINDFOR forecasts)
        │  elexon.py: fetch, parse, dedupe
        ▼
data_store.py ◄── backend/data/snapshot.json (fallback)
        │  loaded once, cached in-process
        ▼
selection.py ──► metrics.py, correction.py   pure functions, composed by analysis.py
        │
        ▼
FastAPI (main.py, schemas.py)  /api/*
        │  JSON
        ▼
React + Recharts (frontend/)
```

- **No database.** The dataset is small (about 22k rows) and historical, so it fits in memory.
- **Snapshot fallback.** The app still works if Elexon is slow or down, and tests never touch the network.
- **Pure functions.** Selection and metrics have no I/O, so they are tested on hand-computed data.
- **No pandas or numpy.** The standard library is enough, and it keeps cold starts small.

`DATA_SOURCE` controls loading: `auto` (live, then snapshot; the default), `live`, or `snapshot` (the default
on Vercel). `STATIC_DIR` (default `frontend/dist`) is the built frontend that FastAPI serves if present.

## API

All responses are JSON. Interactive docs are at `/docs` when running locally or in Docker.

| Method and path | Parameters | Returns |
|---|---|---|
| `GET /api/health` | none | status, data source, row counts |
| `GET /api/meta` | none | delivery date range, deadline rule, publish times, horizons |
| `GET /api/series` | `mode`, `horizon_hours`, `start`, `end` | aligned forecast/actual points (band in decision mode) |
| `GET /api/day` | `delivery_date` | decision forecast, half-hourly actuals, all forecast vintages, day summary, `corrected` block (null before 10 Jan) |
| `GET /api/accuracy` | `mode`, `horizon_hours` | summary, planning buffer, by hour, histogram, by day, by forecast level |
| `GET /api/horizon-curve` | none | MAE, RMSE, bias and count per horizon |
| `GET /api/correction/summary` | none | out-of-sample metrics, buffers and coverage for raw, constant and linear |
| `GET /api/correction/series` | `model` = `linear` (default) or `constant` | per-hour walk-forward predictions |
| `GET /api/correction/params` | none | per-day `a`, `b` and training size of the linear model |
| `GET /api/correction/by-day` | none | daily MAE, raw and linear |

`mode` is `decision` (default) or `horizon`; `horizon_hours` is a whole number from 0 to 72, required in
horizon mode. Bad parameters return 422; unavailable data returns 503.

## Repository map

| Path | What it is |
|---|---|
| `README.md` | this file |
| `docs/SPEC.md` | the specification the app was built from |
| `api/index.py` | Vercel serverless entry point |
| `backend/` | FastAPI service, snapshot, scripts and tests |
| `frontend/` | Vite + React + TypeScript app |
| `Dockerfile` | multi-stage build: frontend, then Python runtime serving both |
| `docker-compose.yml` | the single `windsight` service on port 8000 |
| `vercel.json` | Vercel build, function and rewrite settings |
| `requirements.txt` | runtime Python dependencies |
| `requirements-dev.txt` | runtime plus pytest and ruff |
| `ruff.toml` | lint settings |
| `.dockerignore`, `.vercelignore`, `.gitignore` | exclusion lists |

**`backend/`**

| Path | What it is |
|---|---|
| `app/config.py` | constants (windows, deadline hour, timezone) and environment settings |
| `app/elexon.py` | Elexon client, parsing and deduplication |
| `app/data_store.py` | live/snapshot loading and caching |
| `app/selection.py` | pure: forecast selection and alignment with actuals |
| `app/metrics.py` | pure: error metrics, planning buffer, breakdowns, band |
| `app/correction.py` | pure: walk-forward bias correction |
| `app/analysis.py` | composes selection and metrics; caches decision results |
| `app/main.py` | routes, validation, CORS, static serving |
| `app/schemas.py` | Pydantic response models |
| `data/snapshot.json` | January 2026 data snapshot |
| `scripts/build_snapshot.py` | refreshes the snapshot from Elexon |
| `tests/` | pytest suite |
| `requirements.txt` | copy of the root runtime requirements |
| `pytest.ini` | pytest settings |

**`frontend/src/`**

| Path | What it is |
|---|---|
| `main.tsx` | entry point |
| `App.tsx` | header, tabs, lazy-loaded views |
| `index.css` | Tailwind import and base styles |
| `api/client.ts` | typed API functions and response types |
| `hooks/useAsync.ts` | loading, error, data and retry state |
| `hooks/useDebounced.ts` | debounce for the horizon slider |
| `lib/format.ts` | number and UK-time formatting |
| `lib/theme.ts` | chart colours |
| `lib/dates.ts` | delivery-day stepping and validation |
| `lib/series.ts` | breaks chart lines across missing hours |
| `components/AsyncView.tsx` | spinner and error card |
| `components/ErrorBoundary.tsx` | reload prompt if a view fails to load |
| `components/Card.tsx` | cards, KPI tiles, legends |
| `components/ChartTooltip.tsx` | shared chart tooltip |
| `components/MethodologyDrawer.tsx` | methodology side drawer |
| `views/DayAhead.tsx` | Day-Ahead View |
| `views/Accuracy.tsx` | Forecast Accuracy controls and KPIs |
| `views/AccuracyCharts.tsx` | Forecast Accuracy charts |
| `views/Horizon.tsx` | Horizon Analysis |
| `views/Correction.tsx` | Bias Correction |

`frontend/tests/lib.test.ts` holds the frontend unit tests.

## How to run

### a) Docker

```bash
docker compose up --build -d
open http://localhost:8000          # or just visit it in a browser
docker compose down

DATA_SOURCE=snapshot docker compose up --build -d   # skip the live fetch
```

### b) Local development

Needs Python 3.11–3.13 and Node 20.19+ or 22.12+. Run from the repo root.

```bash
# terminal 1: API on :8000
python3.13 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
DATA_SOURCE=snapshot .venv/bin/uvicorn backend.app.main:app --reload --port 8000

# terminal 2: UI on http://localhost:5173 (proxies /api to :8000)
cd frontend
npm install
npm run dev
```

### c) Tests and lint

```bash
(cd backend && ../.venv/bin/python -m pytest -q)
.venv/bin/ruff check .
(cd frontend && npm run build && npm run lint && npm test)
```

`npm test` runs TypeScript directly with Node's test runner, so it needs Node 22.18+.

### d) Refresh the snapshot

```bash
.venv/bin/python backend/scripts/build_snapshot.py
```

This calls Elexon for the fixed January 2026 windows. Some tests assert exact coverage counts, so rerun them;
if Elexon has revised its data, those counts or the findings above may need updating.

## Limitations and next steps

- **One month, in-sample.** The buffer and band are measured on the data that set them. More months would
  allow proper out-of-sample testing and show seasonal behaviour.
- **Bias correction is a pilot.** Next: test it on more months and seasons, and try non-linear forms that
  better match curtailment.
- **Curtailment explanation unverified.** Checking it needs curtailment and constraint volumes.
- **Wind only.** Solar and other renewables would give a fuller picture of the desk's exposure.
- **No alerts.** For example, flag days when the forecast is in a high-bias range.
- **No authentication.** An auth layer is needed before exposing this beyond a demo.

## AI tools used

- **Claude Opus:** product and architecture design, the specification, review and verification.
- **Claude Sonnet:** implementation from the specification.

All code was reviewed, and the results were independently re-computed.
