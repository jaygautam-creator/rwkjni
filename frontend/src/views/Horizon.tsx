import { CartesianGrid, Line, LineChart, ReferenceArea, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { fetchHorizonCurve, type HorizonPoint } from '../api/client'
import { AsyncView } from '../components/AsyncView'
import { Card, ChartCard } from '../components/Card'
import { ChartTooltip } from '../components/ChartTooltip'
import { useAsync } from '../hooks/useAsync'
import { gigawatts, mw, number, signed } from '../lib/format'
import { AXIS, COLORS } from '../lib/theme'

// Lead times in decision mode: 09:30 on D-1 to the start and end of delivery day D.
const DECISION_LEAD_HOURS = { from: 14.5, to: 38.5 }

function insight(points: HorizonPoint[]): string {
  const valid = points.filter((p) => p.mae_mw != null)
  const first = valid.find((p) => p.horizon_hours >= 1)
  const last = valid[valid.length - 1]
  if (!first || !last) return 'Not enough data to describe the trend.'
  const verb = last.mae_mw! >= first.mae_mw! ? 'rises' : 'falls'
  return `MAE ${verb} from ${mw(first.mae_mw)} at ${first.horizon_hours} h to ${mw(last.mae_mw)} at ${last.horizon_hours} h.`
}

function Curve({ points }: { points: HorizonPoint[] }) {
  const full = Math.max(...points.map((p) => p.count))
  const partial = points.filter((p) => p.count < full)
  return (
    <div className="space-y-4">
      <Card className="border-blue-300 bg-blue-50">
        <p className="text-sm font-semibold text-slate-900">{insight(points)}</p>
      </Card>
      <ChartCard
        title="How forecast quality decays with lead time"
        subtitle="Error (axis in GW) against horizon in hours"
        height={380}
        legend={[
          { label: 'MAE', color: COLORS.forecast },
          { label: 'RMSE', color: COLORS.rmse },
          { label: `Decision-mode lead times (${DECISION_LEAD_HOURS.from}–${DECISION_LEAD_HOURS.to} h)`, color: COLORS.band, shape: 'box' },
        ]}
      >
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={points} margin={{ top: 4, right: 12, bottom: 0, left: 0 }}>
            <CartesianGrid stroke={COLORS.grid} vertical={false} />
            <XAxis dataKey="horizon_hours" type="number" domain={[0, 48]} ticks={[0, 6, 12, 18, 24, 30, 36, 42, 48]} unit=" h" {...AXIS} />
            <YAxis tickFormatter={gigawatts} unit=" GW" width={68} {...AXIS} />
            <ReferenceArea x1={DECISION_LEAD_HOURS.from} x2={DECISION_LEAD_HOURS.to} fill={COLORS.band} fillOpacity={0.25} />
            <Tooltip
              content={
                <ChartTooltip<HorizonPoint>
                  describe={(p) => ({
                    title: `Horizon ${p.horizon_hours} h`,
                    rows: [
                      ['MAE', mw(p.mae_mw)],
                      ['RMSE', mw(p.rmse_mw)],
                      ['Bias', `${signed(p.bias_mw)} MW`],
                      ['Hours', number(p.count)],
                    ],
                  })}
                />
              }
            />
            <Line dataKey="mae_mw" stroke={COLORS.forecast} strokeWidth={2} dot={{ r: 4 }} isAnimationActive={false} />
            <Line dataKey="rmse_mw" stroke={COLORS.rmse} strokeWidth={2} dot={{ r: 4 }} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </ChartCard>
      {partial.length > 0 && (
        <p className="text-xs text-slate-500">
          Not like-for-like: {partial.map((p) => `${p.horizon_hours} h covers ${number(p.count)} of ${number(full)} hours`).join('; ')},
          because the published forecasts do not reach that far ahead for every hour.
        </p>
      )}
    </div>
  )
}

export function Horizon() {
  const state = useAsync(fetchHorizonCurve)
  return <AsyncView state={state}>{(points) => <Curve points={points} />}</AsyncView>
}
