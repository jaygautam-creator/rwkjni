// Types mirror backend/app/schemas.py. Dates and datetimes arrive as ISO strings.

export type Mode = 'decision' | 'horizon'

export interface Meta {
  delivery_start: string
  delivery_end: string
  timezone: string
  decision_deadline_hour_local: number
  decision_deadline_rule: string
  publish_times: string[]
  publish_times_of_day_utc: string[]
  available_horizons: number[]
  max_horizon_hours: number
}

export interface SeriesPoint {
  start_time: string
  actual_mw: number
  forecast_mw: number
  publish_time: string
  lead_time_hours: number
  /** Band fields are only present in decision mode. */
  band_low_mw?: number | null
  band_high_mw?: number | null
}

export interface ForecastPoint {
  start_time: string
  forecast_mw: number
}

export interface DecisionPoint extends ForecastPoint {
  publish_time: string
  lead_time_hours: number
  band_low_mw: number | null
  band_high_mw: number | null
}

export interface ActualPoint {
  start_time: string
  actual_mw: number
}

export interface Vintage {
  publish_time: string
  points: ForecastPoint[]
}

export interface DaySummary {
  forecast_energy_mwh: number | null
  actual_energy_mwh: number | null
  mae_mw: number | null
  bias_mw: number | null
  forecast_hours: number
  actual_periods: number
  compared_hours: number
}

export interface CorrectedPoint {
  start_time: string
  corrected_mw: number
}

export interface CorrectedDay {
  model: 'linear'
  buffer_p90_mw: number
  buffer_p95_mw: number
  energy_mwh: number
  mae_mw: number
  bias_mw: number
  points: CorrectedPoint[]
}

export interface Day {
  delivery_date: string
  decision_deadline: string
  decision_forecast: DecisionPoint[]
  actuals: ActualPoint[]
  vintages: Vintage[]
  summary: DaySummary
  /** Null outside the correction test range. */
  corrected: CorrectedDay | null
}

export interface Summary {
  count: number
  mae_mw: number | null
  rmse_mw: number | null
  bias_mw: number | null
  median_abs_error_mw: number | null
  max_over_forecast_mw: number | null
  max_under_forecast_mw: number | null
  nmae_pct: number | null
  percentiles_mw: Record<string, number | null>
}

export interface PlanningBuffer {
  p90_mw: number | null
  p95_mw: number | null
  coverage_pct: number | null
  coverage_p95_pct: number | null
  message: string | null
}

export interface HourStats {
  hour: number
  count: number
  mae_mw: number
  bias_mw: number
  p10_mw: number
  p90_mw: number
}

export interface ForecastLevelStats {
  bucket_start_mw: number
  bucket_end_mw: number
  count: number
  bias_mw: number
  mae_mw: number
  p10_mw: number
  p90_mw: number
}

export interface HistogramBin {
  bin_start_mw: number
  bin_end_mw: number
  count: number
}

export interface DayStats {
  delivery_date: string
  count: number
  mae_mw: number
  bias_mw: number
}

export interface Accuracy {
  mode: Mode
  horizon_hours: number | null
  summary: Summary
  planning_buffer: PlanningBuffer
  by_hour: HourStats[]
  histogram: HistogramBin[]
  by_day: DayStats[]
  by_forecast_level: ForecastLevelStats[]
}

export interface HorizonPoint {
  horizon_hours: number
  count: number
  mae_mw: number | null
  rmse_mw: number | null
  bias_mw: number | null
}

export type CorrectionModel = 'raw' | 'constant' | 'linear'

export interface ModelSummary {
  model: CorrectionModel
  count: number
  mae_mw: number | null
  rmse_mw: number | null
  bias_mw: number | null
  nmae_pct: number | null
  buffer_p90_mw: number | null
  buffer_p95_mw: number | null
  coverage_p90_pct: number | null
  coverage_p95_pct: number | null
}

export interface CorrectionSummary {
  test_start: string | null
  test_end: string | null
  test_days: number
  test_hours: number
  min_train_days: number
  models: ModelSummary[]
  mae_improvement_pct: number | null
  rmse_improvement_pct: number | null
}

export interface CorrectionHour {
  start_time: string
  delivery_date: string
  forecast_mw: number
  corrected_mw: number
  actual_mw: number
  buffer_p90_mw: number
  buffer_p95_mw: number
}

export interface CorrectionParams {
  delivery_date: string
  a: number
  b: number
  train_days: number
  train_hours: number
}

export interface CorrectionDayStats {
  delivery_date: string
  count: number
  raw_mae_mw: number
  linear_mae_mw: number
}

async function get<T>(
  path: string,
  params: Record<string, string | number> = {},
  signal?: AbortSignal,
): Promise<T> {
  const query = new URLSearchParams(
    Object.entries(params).map(([key, value]) => [key, String(value)]),
  ).toString()
  const response = await fetch(`/api/${path}${query ? `?${query}` : ''}`, { signal })
  if (!response.ok) {
    throw new Error(`Request to /api/${path} failed (HTTP ${response.status})`)
  }
  return (await response.json()) as T
}

function modeParams(mode: Mode, horizonHours: number): Record<string, string | number> {
  return mode === 'horizon' ? { mode, horizon_hours: horizonHours } : { mode }
}

export const fetchMeta = (signal?: AbortSignal) => get<Meta>('meta', {}, signal)

export const fetchDay = (deliveryDate: string, signal?: AbortSignal) =>
  get<Day>('day', { delivery_date: deliveryDate }, signal)

export const fetchSeries = (mode: Mode, horizonHours: number, signal?: AbortSignal) =>
  get<SeriesPoint[]>('series', modeParams(mode, horizonHours), signal)

export const fetchAccuracy = (mode: Mode, horizonHours: number, signal?: AbortSignal) =>
  get<Accuracy>('accuracy', modeParams(mode, horizonHours), signal)

export const fetchHorizonCurve = (signal?: AbortSignal) =>
  get<HorizonPoint[]>('horizon-curve', {}, signal)

export const fetchCorrectionSummary = (signal?: AbortSignal) =>
  get<CorrectionSummary>('correction/summary', {}, signal)

export const fetchCorrectionSeries = (signal?: AbortSignal) =>
  get<CorrectionHour[]>('correction/series', { model: 'linear' }, signal)

export const fetchCorrectionParams = (signal?: AbortSignal) =>
  get<CorrectionParams[]>('correction/params', {}, signal)

export const fetchCorrectionByDay = (signal?: AbortSignal) =>
  get<CorrectionDayStats[]>('correction/by-day', {}, signal)
