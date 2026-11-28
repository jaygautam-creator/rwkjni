/** No imports, so Node can test it directly. */

/**
 * Insert an empty row wherever consecutive times are more than `stepMs` apart, so a line chart
 * breaks there instead of drawing across hours that have no data.
 */
export function withGaps<T extends { t: number }>(rows: T[], stepMs: number): (T | { t: number })[] {
  return rows.flatMap((row, i) => {
    const previous = rows[i - 1]
    return previous && row.t - previous.t > stepMs ? [{ t: previous.t + stepMs }, row] : [row]
  })
}
