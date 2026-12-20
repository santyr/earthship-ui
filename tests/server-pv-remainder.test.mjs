import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { prepareEnergyForecast } from '../src/server/presentation/energyForecast.js'
import { selectedDailyPv } from '../src/lib/energy/selectedDailyPv.js'

const fixture = JSON.parse(await readFile(new URL('./fixtures/shared-state-full-forecast.json', import.meta.url)))
const options = { sharedStateEnabled: true, nowMs: Date.parse('2026-10-31T12:01:00Z') }
function inputs() {
  const state = structuredClone(fixture)
  const get = target => state.forecast.products.find(p => p.target === target)
  return { state, pv: get('potential_pv'), today: get('remaining_day_potential_pv') }
}

test('an inconsistent child cannot override the selected daily array energy', () => {
  const { state, today } = inputs()
  assert.equal(prepareEnergyForecast(state, options).data.remainingLabel, '18.0 kWh potential left')
  today.intervals[0].value += 5
  assert.equal(selectedDailyPv(state, options).days[0].potentialKwh, 18)
  const view = prepareEnergyForecast(state, options)
  assert.equal(view.data.remainingLabel, null)
  assert.equal(view.data.periods.length, 8)
  assert.ok(!view.provenance.lineage.products.some(p => p.productId === today.product_id))
})

test('offsetting incorrect intervals and sub-millisecond grid shifts are refused', () => {
  for (const change of [
    rows => { rows[0].value += 0.5; rows[1].value -= 0.5 },
    rows => { rows[0].end = rows[1].start = '2026-10-31T13:00:00.000001Z' },
  ]) {
    const { state, today } = inputs()
    change(today.intervals)
    assert.equal(prepareEnergyForecast(state, options).data.remainingLabel, null)
  }
})

test('a native step crossing midnight contributes only its elapsed fraction', () => {
  const { state, pv, today } = inputs()
  pv.intervals[17].end = pv.intervals[18].start = '2026-11-01T06:30:00Z'
  pv.intervals[17].value = 1.5
  assert.equal(prepareEnergyForecast(state, options).data.remainingLabel, '18.0 kWh potential left')
  today.intervals[17].value = 1.5
  assert.equal(prepareEnergyForecast(state, options).data.remainingLabel, null)
})
