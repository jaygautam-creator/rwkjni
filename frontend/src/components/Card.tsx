import type { ReactNode } from 'react'

const SURFACE = 'rounded-xl border border-slate-200 bg-white shadow-sm'

export function Card({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <div className={`${SURFACE} p-4 ${className}`}>{children}</div>
}

export function Kpi({ label, value, unit, note }: {
  label: string
  value: string
  unit?: string
  note?: ReactNode
}) {
  return (
    <Card>
      <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
      <p className="mt-1 text-2xl font-semibold text-slate-900">
        {value}
        {unit && <span className="ml-1 text-sm font-normal text-slate-500">{unit}</span>}
      </p>
      {note && <p className="mt-1 text-xs text-slate-500">{note}</p>}
    </Card>
  )
}

export function ChartCard({ title, subtitle, legend, children, className = '', height = 280 }: {
  title: string
  subtitle?: string
  legend?: LegendItem[]
  children: ReactNode
  className?: string
  height?: number
}) {
  return (
    <Card className={`min-w-0 ${className}`}>
      <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
      {subtitle && <p className="text-xs text-slate-500">{subtitle}</p>}
      {legend && <Legend items={legend} />}
      <div className="mt-3" style={{ height }}>
        {children}
      </div>
    </Card>
  )
}

export interface LegendItem {
  label: string
  color: string
  shape?: 'line' | 'box'
}

function Legend({ items }: { items: LegendItem[] }) {
  return (
    <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-600">
      {items.map((item) => (
        <li key={item.label} className="flex items-center gap-1.5">
          <span
            className={item.shape === 'box' ? 'size-3 rounded-sm' : 'h-0.5 w-4 rounded'}
            style={{ background: item.color }}
          />
          {item.label}
        </li>
      ))}
    </ul>
  )
}
