import assert from 'node:assert/strict'
import { test } from 'node:test'
import { isSelectableDay, shiftDay, shortDay } from '../src/lib/dates.ts'
import { withGaps } from '../src/lib/series.ts'

test('half-typed and out-of-range dates are not selectable', () => {
  const ok = (value: string) => isSelectableDay(value, '2026-01-02', '2026-02-01')
  assert.ok(ok('2026-01-02') && ok('2026-02-01'))
  for (const value of ['', '2026-01-01', '2026-02-02', '0002-02-01']) assert.ok(!ok(value), value)
})

test('day stepping crosses the month end', () => {
  assert.equal(shiftDay('2026-01-31', 1), '2026-02-01')
  assert.equal(shiftDay('2026-02-01', -1), '2026-01-31')
  assert.equal(shortDay('2026-02-01'), '1 Feb')
})

test('missing hours become a break in the line', () => {
  const rows = [{ t: 0 }, { t: 1 }, { t: 5 }, { t: 6 }]
  assert.deepEqual(withGaps(rows, 1), [{ t: 0 }, { t: 1 }, { t: 2 }, { t: 5 }, { t: 6 }])
  assert.deepEqual(withGaps([], 1), [])
})
