import assert from 'node:assert/strict'
import { test } from 'node:test'
import { axisTop, type DayCosts, lastDays } from './costs.ts'

test('fills days without answers, oldest first', () => {
  const costs = { day: '2026-12-31' } as DayCosts
  assert.deepEqual(lastDays([costs], 3, Date.parse('2027-01-01T00:30Z')), [
    { day: '2026-12-30', costs: undefined },
    { day: '2026-12-31', costs },
    { day: '2027-01-01', costs: undefined },
  ])
})

test('axis ends at a round number', () => {
  const values = [0, 0.0000568, 0.23, 0.4, 0.458, 1, 9.1, 120]
  assert.deepEqual(values.map(axisTop), [0.01, 0.00006, 0.4, 0.4, 0.6, 1, 10, 200])
})
