import { useCallback } from 'react'
import { fetchAccuracy, fetchCorrectionSummary, fetchSeries, type Accuracy as Report, type Mode } from '../api/client'
import { AsyncView } from '../components/AsyncView'
import { Card, Kpi } from '../components/Card'
import { useAsync } from '../hooks/useAsync'
import { useDebounced } from '../hooks/useDebounced'
import { mw, number, percent, signed } from '../lib/format'
import { AccuracyCharts } from './AccuracyCharts'

const MAX_SLIDER_HOURS = 48
const TOTAL_HOURS = 744 // 31 delivery days x 24 h

export interface AccuracySettings {
  mode: Mode
  horizon: number
}

function BiasCallout({ bias }: { bias: number | null }) {
  if (bias == null) return null
  const text =
    bias > 0
      ? `The forecast over-states delivered wind, most strongly on windy days. A naive buyer would be short by ${mw(bias)} on average.`
      : `On average the forecast does not over-state delivered wind (bias ${signed(bias)} MW).`
  return (
    <div className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-sm font-medium text-amber-900 shadow-sm">
      {text}
    </div>
  )
}

/** The in-sample buffer's honest counterpart, shown for the decision view only. */
function OutOfSampleNote({ onOpen }: { onOpen: () => void }) {
  const summary = useAsync(fetchCorrectionSummary).data
  const coverage = summary?.models.find((m) => m.model === 'raw')?.coverage_p90_pct
  if (coverage == null) return null
  return (
    <p className="mt-2 text-xs text-slate-700">
      In-sample figure. A buffer set this way on past days covered only {percent(coverage)} of unseen
      hours (10 Jan – 1 Feb).{' '}
      <button type="button" onClick={onOpen} className="font-semibold text-blue-700 underline">
        See Bias Correction
      </button>
      .
    </p>
  )
}

function Kpis({ report, onOpenCorrection }: { report: Report; onOpenCorrection: () => void }) {
  const { summary: s, planning_buffer: buffer } = report
  return (
    <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
      <Kpi label="MAE" value={number(s.mae_mw)} unit="MW" note="Mean absolute error" />
      <Kpi label="RMSE" value={number(s.rmse_mw)} unit="MW" note="Penalises large misses" />
      <Kpi label="Bias" value={signed(s.bias_mw)} unit="MW" note="Positive = over-forecast" />
      <Kpi label="nMAE" value={percent(s.nmae_pct)} note="MAE ÷ mean actual" />
      <Card className="border-blue-300 bg-blue-50 md:col-span-2 lg:col-span-4">
        <p className="text-xs font-semibold uppercase tracking-wide text-blue-800">Planning buffer (P90)</p>
        <p className="mt-1 text-3xl font-semibold text-slate-900">{mw(buffer.p90_mw)}</p>
        <p className="mt-1 text-sm text-slate-800">{buffer.message}</p>
        <p className="mt-1 text-xs text-slate-600">
          Covered {percent(buffer.coverage_pct)} of hours (in-sample). P95: {mw(buffer.p95_mw)}, covering{' '}
          {percent(buffer.coverage_p95_pct)}.
        </p>
        {report.mode === 'decision' && <OutOfSampleNote onOpen={onOpenCorrection} />}
      </Card>
    </div>
  )
}

export function Accuracy({ settings, onChange, onOpenCorrection }: {
  settings: AccuracySettings
  onChange: (settings: AccuracySettings) => void
  onOpenCorrection: () => void
}) {
  const { mode, horizon } = settings
  const debounced = useDebounced(horizon, 300)
  // The horizon is irrelevant in decision mode, so keep it from triggering reloads there.
  const requested = mode === 'horizon' ? debounced : 0
  const state = useAsync(
    useCallback(
      async (signal: AbortSignal) => {
        const [report, series] = await Promise.all([
          fetchAccuracy(mode, requested, signal),
          fetchSeries(mode, requested, signal),
        ])
        return { report, series }
      },
      [mode, requested],
    ),
  )

  const button = (value: Mode, label: string) => (
    <button
      type="button"
      aria-pressed={mode === value}
      onClick={() => onChange({ mode: value, horizon })}
      className={`rounded-md px-3 py-1.5 text-sm font-medium ${
        mode === value ? 'bg-blue-600 text-white shadow-sm' : 'text-slate-600 hover:bg-slate-100'
      }`}
    >
      {label}
    </button>
  )

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-4">
        <div className="inline-flex rounded-lg border border-slate-200 bg-white p-1 shadow-sm">
          {button('decision', 'Decision deadline (11:00 D-1)')}
          {button('horizon', 'Custom horizon')}
        </div>
        {mode === 'horizon' && (
          <label className="flex items-center gap-3 text-sm text-slate-700">
            Horizon
            <input
              type="range"
              min={0}
              max={MAX_SLIDER_HOURS}
              value={horizon}
              onChange={(e) => onChange({ mode, horizon: Number(e.target.value) })}
              className="w-56"
            />
            <span className="w-12 font-semibold tabular-nums">{horizon} h</span>
          </label>
        )}
      </div>
      <AsyncView state={state}>
        {({ report, series }) => (
          <div className="space-y-4">
            <BiasCallout bias={report.summary.bias_mw} />
            {report.mode === 'horizon' && report.summary.count < TOTAL_HOURS && (
              <p role="note" className="rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900">
                {number(report.summary.count)} of {TOTAL_HOURS} hours have a forecast this old (
                {report.horizon_hours} h), so these figures are not like-for-like with shorter horizons.
              </p>
            )}
            <Kpis report={report} onOpenCorrection={onOpenCorrection} />
            <p className="text-xs text-slate-500">
              Based on {number(report.summary.count)} hours
              {report.mode === 'horizon' && ` at a horizon of ${report.horizon_hours} h`}.
            </p>
            <AccuracyCharts report={report} series={series} />
          </div>
        )}
      </AsyncView>
    </div>
  )
}
