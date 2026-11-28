import { useCallback } from 'react'
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import {
  fetchCorrectionByDay,
  fetchCorrectionParams,
  fetchCorrectionSeries,
  fetchCorrectionSummary,
  type CorrectionDayStats,
  type CorrectionHour,
  type CorrectionModel,
  type CorrectionParams,
  type CorrectionSummary,
} from '../api/client'
import { AsyncView } from '../components/AsyncView'
import { Card, ChartCard } from '../components/Card'
import { ChartTooltip } from '../components/ChartTooltip'
import { useAsync } from '../hooks/useAsync'
import { shortDay } from '../lib/dates'
import { gigawatts, mw, number, percent, signed, ukDay, ukDayTime } from '../lib/format'
import { AXIS, COLORS } from '../lib/theme'

const MARGIN = { top: 4, right: 12, bottom: 0, left: 0 }
const grid = <CartesianGrid stroke={COLORS.grid} vertical={false} />

const MODEL_NAMES: Record<CorrectionModel, string> = {
  raw: 'Raw forecast',
  constant: 'Constant offset',
  linear: 'Linear correction',
}

const RAW = { label: 'Raw forecast', color: COLORS.forecast }
const CORRECTED = { label: 'Corrected (linear)', color: COLORS.corrected }

function Headline({ summary }: { summary: CorrectionSummary }) {
  const gain = summary.mae_improvement_pct
  if (gain == null || !summary.test_start || !summary.test_end) return null
  const text =
    gain > 0
      ? `Correcting the forecast cuts the typical error by ${gain.toFixed(0)}% on days the model had never seen.`
      : 'On days the model had never seen, correcting the forecast did not reduce the typical error.'
  return (
    <div className="rounded-xl border border-green-300 bg-green-50 px-4 py-3 shadow-sm">
      <p className="text-base font-semibold text-green-900">{text}</p>
      <p className="mt-1 text-xs text-green-900">
        Typical error means MAE. Tested on {summary.test_days} delivery days (
        {shortDay(summary.test_start)} – {shortDay(summary.test_end)}), {number(summary.test_hours)}{' '}
        hours, identical for every model. These figures differ from the Forecast Accuracy tab, which
        covers the whole month.
      </p>
    </div>
  )
}

function Comparison({ summary }: { summary: CorrectionSummary }) {
  const head = ['Model', 'MAE (MW)', 'RMSE (MW)', 'Bias (MW)', 'P90 buffer (MW)', 'Realised P90 coverage']
  return (
    <Card className="min-w-0">
      <h3 className="text-sm font-semibold text-slate-900">Out-of-sample comparison</h3>
      <p className="text-xs text-slate-500">
        Buffer: mean of the daily buffers, each set from earlier days only. Coverage: share of hours
        that buffer actually covered (target 90%).
      </p>
      <div className="mt-3 overflow-x-auto">
        <table className="w-full min-w-[36rem] text-sm tabular-nums">
          <thead>
            <tr className="border-b border-slate-200 text-xs text-slate-500">
              {head.map((title, i) => (
                <th key={title} scope="col" className={`px-2 py-2 font-medium ${i ? 'text-right' : 'text-left'}`}>
                  {title}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {summary.models.map((m) => (
              <tr
                key={m.model}
                className={`border-b border-slate-100 text-right ${m.model === 'linear' ? 'bg-green-50 font-semibold text-slate-900' : ''}`}
              >
                <th scope="row" className="px-2 py-2 text-left font-[inherit]">
                  {MODEL_NAMES[m.model]}
                </th>
                <td className="px-2">{number(m.mae_mw)}</td>
                <td className="px-2">{number(m.rmse_mw)}</td>
                <td className="px-2">{signed(m.bias_mw)}</td>
                <td className="px-2">{number(m.buffer_p90_mw)}</td>
                <td className="px-2">{percent(m.coverage_p90_pct)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="mt-2 text-xs text-slate-500">
        The constant offset has the same coverage as the raw forecast because shifting the forecast
        shifts its buffer by the same amount.
      </p>
    </Card>
  )
}

function DailyMae({ data }: { data: CorrectionDayStats[] }) {
  const worse = data.filter((d) => d.linear_mae_mw >= d.raw_mae_mw).length
  return (
    <ChartCard
      title="MAE by delivery day"
      subtitle={`Axis in GW. The correction did not help on ${worse} of ${data.length} days.`}
      legend={[{ ...RAW, shape: 'box' }, { ...CORRECTED, shape: 'box' }]}
      className="lg:col-span-2"
    >
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={MARGIN} barGap={1} barCategoryGap="20%">
          {grid}
          <XAxis dataKey="delivery_date" tickFormatter={shortDay} minTickGap={16} {...AXIS} />
          <YAxis tickFormatter={gigawatts} unit=" GW" width={68} {...AXIS} />
          <Tooltip
            content={
              <ChartTooltip<CorrectionDayStats>
                describe={(r) => ({
                  title: shortDay(r.delivery_date),
                  rows: [
                    ['Raw MAE', mw(r.raw_mae_mw)],
                    ['Corrected MAE', mw(r.linear_mae_mw)],
                  ],
                })}
              />
            }
          />
          <Bar dataKey="raw_mae_mw" fill={COLORS.forecast} isAnimationActive={false} />
          <Bar dataKey="linear_mae_mw" fill={COLORS.corrected} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </ChartCard>
  )
}

function MonthSeries({ data }: { data: CorrectionHour[] }) {
  const rows = data.map((d) => ({ ...d, t: Date.parse(d.start_time) }))
  return (
    <ChartCard
      title="Actual, raw and corrected over the test range"
      subtitle="Hourly, axis in GW, UK time"
      legend={[{ label: 'Actual', color: COLORS.actual }, RAW, CORRECTED]}
      className="lg:col-span-2"
      height={320}
    >
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={rows} margin={MARGIN}>
          {grid}
          <XAxis dataKey="t" type="number" scale="time" domain={['dataMin', 'dataMax']} tickFormatter={ukDay} minTickGap={40} {...AXIS} />
          <YAxis tickFormatter={gigawatts} unit=" GW" width={68} {...AXIS} />
          <Tooltip
            content={
              <ChartTooltip<(typeof rows)[number]>
                describe={(r) => ({
                  title: ukDayTime(r.t),
                  rows: [
                    ['Actual', mw(r.actual_mw)],
                    ['Raw forecast', mw(r.forecast_mw)],
                    ['Corrected', mw(r.corrected_mw)],
                  ],
                })}
              />
            }
          />
          <Line dataKey="forecast_mw" stroke={COLORS.forecast} strokeWidth={1.25} dot={false} isAnimationActive={false} />
          <Line dataKey="corrected_mw" stroke={COLORS.corrected} strokeWidth={1.5} dot={false} isAnimationActive={false} />
          <Line dataKey="actual_mw" stroke={COLORS.actual} strokeWidth={1.25} dot={false} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </ChartCard>
  )
}

/** a (MW) and b (a ratio) have different scales, so each gets its own chart. */
function Drift({ data, field, title, subtitle, format }: {
  data: CorrectionParams[]
  field: 'a' | 'b'
  title: string
  subtitle: string
  format: (value: number) => string
}) {
  return (
    <ChartCard title={title} subtitle={subtitle} height={220}>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={MARGIN}>
          {grid}
          <XAxis dataKey="delivery_date" tickFormatter={shortDay} minTickGap={24} {...AXIS} />
          <YAxis domain={['auto', 'auto']} tickFormatter={format} width={68} {...AXIS} />
          <Tooltip
            content={
              <ChartTooltip<CorrectionParams>
                describe={(r) => ({
                  title: `Model for ${shortDay(r.delivery_date)}`,
                  rows: [
                    ['a', mw(r.a)],
                    ['b', r.b.toFixed(3)],
                    ['Trained on', `${r.train_days} days, ${number(r.train_hours)} h`],
                  ],
                })}
              />
            }
          />
          <Line dataKey={field} stroke={COLORS.corrected} strokeWidth={2} dot={{ r: 3 }} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </ChartCard>
  )
}

function Limits({ summary }: { summary: CorrectionSummary }) {
  const linear = summary.models.find((m) => m.model === 'linear')
  return (
    <Card>
      <h3 className="text-sm font-semibold text-slate-900">How this works, and its limits</h3>
      <p className="mt-2 text-sm text-slate-600">
        Corrected = a + b × forecast, never below zero. For each delivery day the model is trained
        only on days whose results were fully known before the decision: nothing later than two days
        before delivery, because the previous day is not finished at 11:00. It needs at least{' '}
        {summary.min_train_days} such days.
      </p>
      <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-slate-600">
        <li>One month of data.</li>
        <li>A straight line cannot capture non-linear curtailment perfectly.</li>
        <li>The coefficients drift as the training window grows (see above).</li>
        <li>This is a pilot model, not a production forecast.</li>
        <li>
          It still runs high on average ({signed(linear?.bias_mw)} MW), and its P95 buffer covered
          only {percent(linear?.coverage_p95_pct)} of hours.
        </li>
      </ul>
    </Card>
  )
}

export function Correction() {
  const state = useAsync(
    useCallback(async (signal: AbortSignal) => {
      const [summary, series, params, byDay] = await Promise.all([
        fetchCorrectionSummary(signal),
        fetchCorrectionSeries(signal),
        fetchCorrectionParams(signal),
        fetchCorrectionByDay(signal),
      ])
      return { summary, series, params, byDay }
    }, []),
  )
  return (
    <AsyncView state={state}>
      {({ summary, series, params, byDay }) => (
        <div className="space-y-4">
          <Headline summary={summary} />
          <Comparison summary={summary} />
          <div className="grid gap-4 lg:grid-cols-2">
            <DailyMae data={byDay} />
            <MonthSeries data={series} />
            <Drift data={params} field="a" title="Coefficient drift: a (offset)" subtitle="MW, by delivery day" format={(v) => number(v)} />
            <Drift data={params} field="b" title="Coefficient drift: b (slope)" subtitle="MW of actual per MW of forecast" format={(v) => v.toFixed(2)} />
          </div>
          <p className="text-xs text-slate-500">
            Walk-forward: the model is refitted for each delivery day, adding one more day of history
            each time. Each point is the model that was used for that day.
          </p>
          <Limits summary={summary} />
        </div>
      )}
    </AsyncView>
  )
}
