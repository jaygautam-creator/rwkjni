/** Date helpers for ISO `YYYY-MM-DD` strings. No imports, so Node can test them directly. */

export function shiftDay(isoDate: string, days: number): string {
  const moved = new Date(`${isoDate}T00:00:00Z`)
  moved.setUTCDate(moved.getUTCDate() + days)
  return moved.toISOString().slice(0, 10)
}

/** False for the empty or out-of-range values a date input reports while being typed into. */
export const isSelectableDay = (value: string, min: string, max: string) =>
  value >= min && value <= max

const SHORT_DAY = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'UTC',
  day: 'numeric',
  month: 'short',
})

/** "2026-02-01" -> "1 Feb" */
export const shortDay = (isoDate: string) => SHORT_DAY.format(new Date(`${isoDate}T00:00:00Z`))
