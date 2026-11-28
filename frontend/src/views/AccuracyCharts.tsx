import { useMemo } from 'react'
import { Area, Bar, BarChart, CartesianGrid, ComposedChart, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { Accuracy, DayStats, ForecastLevelStats, HistogramBin, HourStats, SeriesPoint } from '../api/client'
import { ChartCard, type LegendItem } from '../components/Card'
import { ChartTooltip } from '../components/ChartTooltip'
import { gigawatts, mw, number, signed, ukDay, ukDayTime } from '../lib/format'
import { withGaps } from '../lib/series'
import { AXIS, COLORS, errorColor } from '../lib/theme'

const HOUR_MS = 3_600_000
const MARGIN = { top: 4, right: 12, bottom: 0, left: 0 }
const ERROR_LEGEND: LegendItem[] = [
  { label: 'Over-forecast (short)', color: COLORS.over, shape: 'box' },
  { label: 'Under-forecast', color: COLORS.under, shape: 'box' },
]

const shortDate = (isoDate: string) => ukDay(`${isoDate}T12:00:00Z`)
const grid = <CartesianGrid stroke={COLORS.grid} vertical={false} />
const gwAxis = <YAxis tickFormatter={gigawatts} unit=" GW" width={68} {...AXIS} />

function MonthChart({ series }: { series: SeriesPoint[] }) {
  const rows = useMemo(
    () => withGaps(series.map((p) => ({ ...p, t: Date.parse(p.start_time) })), HOUR_MS),
    [series],
  )
  return (
    <ChartCard
      title="Forecast against actual over the month"
      subtitle="Hourly, axis in GW, UK time"
      className="lg:col-span-2"
      legend={[
        { label: 'Forecast', color: COLORS.forecast },
        { label: 'Actual', color: COLORS.actual },
      ]}
    >
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={rows} margin={MARGIN}>
          {grid}
          <XAxis dataKey="t" type="number" scale="time" domain={['dataMin', 'dataMax']} tickFormatter={ukDay} minTickGap={40} {...AXIS} />
          {gwAxis}
          <Tooltip
            content={
              <ChartTooltip<(typeof rows)[number]>
                describe={(r) => ({
                  title: ukDayTime(r.t),
                  rows:
                    'forecast_mw' in r
                      ? [
                          ['Forecast', mw(r.forecast_mw)],
                          ['Actual', mw(r.actual_mw)],
                          ['Error', `${signed(r.forecast_mw - r.actual_mw)} MW`],
                        ]
                      : [['No forecast this old', '']],
                })}
              />
            }
          />
          <Line dataKey="forecast_mw" stroke={COLORS.forecast} strokeWidth={1.5} dot={false} isAnimationActive={false} />
          <Line dataKey="actual_mw" stroke={COLORS.actual} strokeWidth={1.5} dot={false} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </ChartCard>
  )
}

function HourChart({ data }: { data: HourStats[] }) {
  const rows = data.map((d) => ({ ...d, spread: [d.p10_mw, d.p90_mw], fill: errorColor(d.bias_mw) }))
  return (
    <ChartCard
      title="Error by hour of day"
      subtitle="Bars: mean error (bias). Shading: P10–P90 error. UK hour."
      legend={[...ERROR_LEGEND, { label: 'P10–P90 range', color: COLORS.spread, shape: 'box' }]}
    >
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={rows} margin={MARGIN}>
          {grid}
          <XAxis dataKey="hour" {...AXIS} />
          {gwAxis}
          <Tooltip
            content={
              <ChartTooltip<HourStats>
                describe={(r) => ({
                  title: `${String(r.hour).padStart(2, '0')}:00`,
                  rows: [
                    ['Bias', `${signed(r.bias_mw)} MW`],
                    ['MAE', mw(r.mae_mw)],
                    ['P10 error', `${signed(r.p10_mw)} MW`],
                    ['P90 error', `${signed(r.p90_mw)} MW`],
                    ['Hours', number(r.count)],
                  ],
                })}
              />
            }
          />
          <Area dataKey="spread" stroke="none" fill={COLORS.spread} fillOpacity={0.6} isAnimationActive={false} activeDot={false} />
          <Bar dataKey="bias_mw" barSize={8} radius={[3, 3, 0, 0]} isAnimationActive={false} />
          <ReferenceLine y={0} stroke={COLORS.axis} />
        </ComposedChart>
      </ResponsiveContainer>
    </ChartCard>
  )
}

function Histogram({ data }: { data: HistogramBin[] }) {
  const rows = data.map((d) => ({ ...d, fill: errorColor(d.bin_start_mw) }))
  return (
    <ChartCard title="Distribution of errors" subtitle="Hours per 500 MW bin (forecast − actual)" legend={ERROR_LEGEND}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} margin={MARGIN} barCategoryGap={1}>
          {grid}
          <XAxis dataKey="bin_start_mw" tickFormatter={gigawatts} unit=" GW" minTickGap={16} {...AXIS} />
          <YAxis allowDecimals={false} width={40} {...AXIS} />
          <Tooltip
            content={
              <ChartTooltip<HistogramBin>
                describe={(r) => ({
                  title: `${signed(r.bin_start_mw)} to ${signed(r.bin_end_mw)} MW`,
                  rows: [['Hours', number(r.count)]],
                })}
              />
            }
          />
          <Bar dataKey="count" isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </ChartCard>
  )
}

function DailyChart({ data }: { data: DayStats[] }) {
  return (
    <ChartCard title="MAE by delivery day" subtitle="Axis in GW; taller bars are worse days">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={MARGIN} barCategoryGap={2}>
          {grid}
          <XAxis dataKey="delivery_date" tickFormatter={shortDate} minTickGap={24} {...AXIS} />
          {gwAxis}
          <Tooltip
            content={
              <ChartTooltip<DayStats>
                describe={(r) => ({
                  title: shortDate(r.delivery_date),
                  rows: [
                    ['MAE', mw(r.mae_mw)],
                    ['Bias', `${signed(r.bias_mw)} MW`],
                    ['Hours', number(r.count)],
                  ],
                })}
              />
            }
          />
          <Bar dataKey="mae_mw" fill={COLORS.forecast} radius={[3, 3, 0, 0]} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </ChartCard>
  )
}

function LevelChart({ data }: { data: ForecastLevelStats[] }) {
  const rows = data.map((d) => ({
    ...d,
    label: `${gigawatts(d.bucket_start_mw)}–${gigawatts(d.bucket_end_mw)}`,
    fill: errorColor(d.bias_mw),
  }))
  return (
    <ChartCard title="Bias by forecast level" subtitle="Mean error by size of the forecast (GW buckets)" legend={ERROR_LEGEND}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} margin={MARGIN}>
          {grid}
          <XAxis dataKey="label" interval="preserveStartEnd" {...AXIS} />
          {gwAxis}
          <Tooltip
            content={
              <ChartTooltip<(typeof rows)[number]>
                describe={(r) => ({
                  title: `Forecast ${r.label} GW`,
                  rows: [
                    ['Bias', `${signed(r.bias_mw)} MW`],
                    ['MAE', mw(r.mae_mw)],
                    ['P10 error', `${signed(r.p10_mw)} MW`],
                    ['P90 error', `${signed(r.p90_mw)} MW`],
                    ['Hours', number(r.count)],
                  ],
                })}
              />
            }
          />
          <ReferenceLine y={0} stroke={COLORS.axis} />
          <Bar dataKey="bias_mw" radius={[3, 3, 0, 0]} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </ChartCard>
  )
}

export function AccuracyCharts({ report, series }: { report: Accuracy; series: SeriesPoint[] }) {
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <MonthChart series={series} />
      <HourChart data={report.by_hour} />
      <Histogram data={report.histogram} />
      <DailyChart data={report.by_day} />
      <LevelChart data={report.by_forecast_level} />
    </div>
  )
}
