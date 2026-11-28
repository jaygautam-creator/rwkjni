export const COLORS = {
  forecast: '#2563eb',
  actual: '#1e293b',
  corrected: '#16a34a',
  band: '#93c5fd',
  vintage: '#94a3b8',
  over: '#d97706', // positive error: over-forecast, desk is short
  under: '#0d9488', // negative error
  spread: '#cbd5e1',
  grid: '#e2e8f0',
  axis: '#64748b',
  rmse: '#7c3aed',
}

export const errorColor = (value: number) => (value >= 0 ? COLORS.over : COLORS.under)

export const AXIS = { tick: { fill: COLORS.axis, fontSize: 12 }, stroke: COLORS.grid }
