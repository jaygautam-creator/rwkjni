const TIME_ZONE = 'Europe/London'

const whole = new Intl.NumberFormat('en-GB', { maximumFractionDigits: 0 })

function formatter(options: Intl.DateTimeFormatOptions) {
  return new Intl.DateTimeFormat('en-GB', { timeZone: TIME_ZONE, ...options })
}

const timeOnly = formatter({ hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })
const dayMonth = formatter({ day: 'numeric', month: 'short' })
const dayTime = formatter({
  day: 'numeric',
  month: 'short',
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
})

export const number = (value: number | null | undefined) =>
  value == null ? '–' : whole.format(Math.round(value) || 0)

export const signed = (value: number | null | undefined) =>
  value == null ? '–' : `${Math.round(value) > 0 ? '+' : ''}${number(value)}`

export const mw = (value: number | null | undefined) => `${number(value)} MW`

export const percent = (value: number | null | undefined) =>
  value == null ? '–' : `${value.toFixed(1)}%`

export const gigawatts = (value: number) => `${(value / 1000).toLocaleString('en-GB')}`

export const ukTime = (value: number | string) => timeOnly.format(new Date(value))
export const ukDay = (value: number | string) => dayMonth.format(new Date(value))
export const ukDayTime = (value: number | string) => dayTime.format(new Date(value))
