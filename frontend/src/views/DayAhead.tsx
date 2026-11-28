import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Area, CartesianGrid, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { fetchCorrectionSummary, fetchDay, type Day, type Meta } from '../api/client'
import { AsyncView } from '../components/AsyncView'
import { ChartCard, Kpi, type LegendItem } from '../components/Card'
import { ChartTooltip, type TooltipContent } from '../components/ChartTooltip'
import { useAsync } from '../hooks/useAsync'
import { isSelectableDay, shiftDay, shortDay } from '../lib/dates'
import { gigawatts, mw, number, signed, ukDayTime, ukTime } from '../lib/format'
import { AXIS, COLORS } from '../lib/theme'

interface Row {
  t: number
  forecast?: number
  actual?: number
  corrected?: number
  band?: [number, number]
  [vintage: `v${number}`]: number | undefined
}

function toRows(day: Day): Row[] {
  const rows = new Map<number, Row>()
  const at = (time: string) => {
    const t = Date.parse(time)
    let row = rows.get(t)
    if (!row) rows.set(t, (row = { t }))
    return row
  }
  for (const a of day.actuals) at(a.start_time).actual = a.actual_mw
  for (const f of day.decision_forecast) {
    const row = at(f.start_time)
    row.forecast = f.forecast_mw
    if (f.band_low_mw != null && f.band_high_mw != null) row.band = [f.band_low_mw, f.band_high_mw]
  }
  for (const p of day.corrected?.points ?? []) at(p.start_time).corrected = p.corrected_mw
  day.vintages.forEach((vintage, i) => {
    for (const p of vintage.points) at(p.start_time)[`v${i}`] = p.forecast_mw
  })
  return [...rows.values()].sort((a, b) => a.t - b.t)
}

function describe(row: Row): TooltipContent {
  const rows: [string, string][] = []
  if (row.forecast !== undefined) rows.push(['Decision forecast', mw(row.forecast)])
  if (row.corrected !== undefined) rows.push(['Corrected forecast', mw(row.corrected)])
  if (row.actual !== undefined) rows.push(['Actual', mw(row.actual)])
  if (row.band) rows.push(['80% band', `${number(row.band[0])}–${mw(row.band[1])}`])
  return { title: ukDayTime(row.t), rows }
}

function DayChart({ day, showVintages, showCorrected }: {
  day: Day
  showVintages: boolean
  showCorrected: boolean
}) {
  const rows = useMemo(() => toRows(day), [day])
  const legend: LegendItem[] = [
    { label: 'Decision forecast', color: COLORS.forecast },
    { label: 'Actual (half-hourly)', color: COLORS.actual },
    { label: '80% historical error band (in-sample)', color: COLORS.band, shape: 'box' },
  ]
  if (showCorrected) legend.splice(1, 0, { label: 'Corrected forecast', color: COLORS.corrected })
  if (showVintages) legend.push({ label: 'Other forecast vintages', color: COLORS.vintage })

  return (
    <ChartCard title="Wind generation for the delivery day" subtitle="Axis in GW, values in MW, UK time" legend={legend} height={400}>
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={rows} margin={{ top: 4, right: 12, bottom: 0, left: 0 }}>
          <CartesianGrid stroke={COLORS.grid} vertical={false} />
          <XAxis dataKey="t" type="number" scale="time" domain={['dataMin', 'dataMax']} tickFormatter={ukTime} {...AXIS} minTickGap={32} />
          <YAxis tickFormatter={gigawatts} unit=" GW" width={68} {...AXIS} />
          <Tooltip content={<ChartTooltip describe={describe} />} />
          <Area dataKey="band" stroke="none" fill={COLORS.band} fillOpacity={0.4} connectNulls isAnimationActive={false} activeDot={false} />
          {showVintages &&
            day.vintages.map((vintage, i) => (
              <Line key={vintage.publish_time} dataKey={`v${i}`} stroke={COLORS.vintage} strokeWidth={1} strokeOpacity={0.55} dot={false} activeDot={false} connectNulls isAnimationActive={false} />
            ))}
          <Line dataKey="actual" stroke={COLORS.actual} strokeWidth={2} dot={false} isAnimationActive={false} />
          <Line dataKey="forecast" stroke={COLORS.forecast} strokeWidth={3} dot={false} connectNulls isAnimationActive={false} />
          {showCorrected && (
            <Line dataKey="corrected" stroke={COLORS.corrected} strokeWidth={2.5} dot={false} connectNulls isAnimationActive={false} />
          )}
        </ComposedChart>
      </ResponsiveContainer>
    </ChartCard>
  )
}

function ForecastUsed({ day }: { day: Day }) {
  const points = day.decision_forecast
  if (!points.length) return <Kpi label="Forecast used" value="–" note="No forecast before the deadline" />
  const published = [...new Set(points.map((p) => p.publish_time))].sort()
  const leads = points.map((p) => p.lead_time_hours)
  return (
    <Kpi
      label="Forecast used"
      value={ukDayTime(published[published.length - 1])}
      note={
        <>
          Published (UK time), lead time {Math.min(...leads)}–{Math.max(...leads)} h
          {published.length > 1 && `; ${published.length} publishes used`}
        </>
      }
    />
  )
}

function DayArrow({ label, symbol, disabled, onClick }: {
  label: string
  symbol: string
  disabled: boolean
  onClick: () => void
}) {
  return (
    <button
      type="button"
      aria-label={label}
      disabled={disabled}
      onClick={onClick}
      className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 shadow-sm hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-40"
    >
      {symbol}
    </button>
  )
}

/**
 * Uncontrolled on purpose: while a date is typed the input passes through out-of-range values,
 * and writing the old value back at that moment corrupts what the user is typing.
 */
function DateInput({ date, min, max, onDateChange }: {
  date: string
  min: string
  max: string
  onDateChange: (date: string) => void
}) {
  const input = useRef<HTMLInputElement>(null)
  // Follow changes made elsewhere (the arrow buttons).
  useEffect(() => {
    if (input.current && input.current.value !== date) input.current.value = date
  }, [date])

  return (
    <input
      ref={input}
      id="delivery-day"
      type="date"
      defaultValue={date}
      min={min}
      max={max}
      onChange={(event) => {
        if (isSelectableDay(event.target.value, min, max)) onDateChange(event.target.value)
      }}
      onBlur={(event) => {
        event.target.value = date
      }}
      className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm shadow-sm"
    />
  )
}

export function DayAhead({ meta, date, onDateChange }: {
  meta: Meta
  date: string
  onDateChange: (date: string) => void
}) {
  const [showVintages, setShowVintages] = useState(false)
  const [wantCorrected, setWantCorrected] = useState(true)
  // Only used to say when the corrected forecast starts; the view works without it.
  const testStart = useAsync(fetchCorrectionSummary).data?.test_start
  const state = useAsync(useCallback((signal: AbortSignal) => fetchDay(date, signal), [date]))

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-6">
        <div className="flex items-center gap-2">
          <label htmlFor="delivery-day" className="text-sm font-medium text-slate-700">
            Delivery day
          </label>
          <DayArrow label="Previous day" symbol="←" disabled={date <= meta.delivery_start} onClick={() => onDateChange(shiftDay(date, -1))} />
          <DateInput date={date} min={meta.delivery_start} max={meta.delivery_end} onDateChange={onDateChange} />
          <DayArrow label="Next day" symbol="→" disabled={date >= meta.delivery_end} onClick={() => onDateChange(shiftDay(date, 1))} />
        </div>
        <p className="text-xs text-slate-500">
          Available: {shortDay(meta.delivery_start)} – {shortDay(meta.delivery_end)}{' '}
          {meta.delivery_end.slice(0, 4)}
        </p>
        <label className="flex items-center gap-2 text-sm text-slate-700">
          <input type="checkbox" checked={showVintages} onChange={(e) => setShowVintages(e.target.checked)} />
          Show other forecast vintages
        </label>
        <label className="flex items-center gap-2 text-sm text-slate-700">
          <input type="checkbox" checked={wantCorrected} onChange={(e) => setWantCorrected(e.target.checked)} />
          Show corrected forecast
        </label>
      </div>
      {date === meta.delivery_end && (
        <p role="note" className="text-xs text-slate-600">
          Delivery {shortDay(date)} = decision made {shortDay(shiftDay(date, -1))}
        </p>
      )}
      {testStart && date < testStart && (
        <p className="text-xs text-slate-500">
          Corrected forecast starts {shortDay(testStart)} (needs 7 days of history)
        </p>
      )}
      <AsyncView state={state}>
        {(day) => {
          const s = day.summary
          const corrected = wantCorrected ? day.corrected : null
          return (
            <div className="space-y-4">
              <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-5">
                <Kpi label="Forecast energy" value={number(s.forecast_energy_mwh)} unit="MWh" note={`${s.forecast_hours} hourly points`} />
                <Kpi label="Actual energy" value={number(s.actual_energy_mwh)} unit="MWh" note={`${s.actual_periods} half-hour periods`} />
                <Kpi label="Day MAE" value={number(s.mae_mw)} unit="MW" note={`${s.compared_hours} hours compared`} />
                <Kpi label="Day bias" value={signed(s.bias_mw)} unit="MW" note={s.bias_mw == null ? undefined : s.bias_mw > 0 ? 'Over-forecast: short of power' : 'Under-forecast: surplus power'} />
                <ForecastUsed day={day} />
                {corrected && (
                  <>
                    <Kpi label="Corrected forecast energy" value={number(corrected.energy_mwh)} unit="MWh" note="Linear bias correction" />
                    <Kpi label="Corrected day MAE" value={number(corrected.mae_mw)} unit="MW" note={`Raw: ${mw(s.mae_mw)}`} />
                  </>
                )}
              </div>
              <DayChart day={day} showVintages={showVintages} showCorrected={corrected != null} />
            </div>
          )
        }}
      </AsyncView>
    </div>
  )
}
