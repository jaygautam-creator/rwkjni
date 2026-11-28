export interface TooltipContent {
  title: string
  rows: [label: string, value: string][]
}

interface Props<T> {
  // Injected by Recharts.
  active?: boolean
  payload?: ReadonlyArray<{ payload?: unknown }>
  describe: (row: T) => TooltipContent
}

export function ChartTooltip<T>({ active, payload, describe }: Props<T>) {
  const row = payload?.[0]?.payload as T | undefined
  if (!active || !row) return null
  const { title, rows } = describe(row)
  return (
    <div className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs shadow-md">
      <p className="mb-1 font-semibold text-slate-900">{title}</p>
      {rows.map(([label, value]) => (
        <p key={label} className="flex justify-between gap-4 text-slate-600">
          <span>{label}</span>
          <span className="font-medium tabular-nums text-slate-900">{value}</span>
        </p>
      ))}
    </div>
  )
}
