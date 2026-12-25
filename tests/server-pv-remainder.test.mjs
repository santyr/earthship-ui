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

// A Denver calendar day can be shorter or longer than the rolling chart.
// Distinct hourly values make any duplicated or omitted hour observable.
for (const [origin, midnight, hours] of [
  ['2026-03-08T07:00:00Z', '2026-03-09T06:00:00Z', 23],
  ['2026-11-01T06:00:00Z', '2026-11-02T07:00:00Z', 25],
]) {
  test(`Denver ${hours}-hour day and eight rolling PV periods use the same selected steps`, () => {
    const { state, pv, today } = inputs()
    const start = Date.parse(origin)
    const at = h => new Date(start + h * 3600000).toISOString()
    const issue = { origin, available_at: origin, computed_at: origin, valid_until: at(0.25) }
    Object.assign(state.forecast, issue, { products: [pv, today] })
    Object.assign(pv, issue, {
      horizon_end: at(25),
      intervals: Array.from({ length: 25 }, (_, i) => ({ start: at(i), end: at(i + 1), value: i + 1 })),
    })
    Object.assign(today, issue, { horizon_end: midnight, intervals: pv.intervals.slice(0, hours) })
    const nowMs = start + 60000
    const calendar = selectedDailyPv(state, { nowMs })
    const day = calendar.days[0]
    assert.equal(Date.parse(day.throughAt), Date.parse(midnight))
    assert.equal(day.scope, 'full_day')
    assert.equal(day.potentialKwh, hours === 23 ? 276 : 325)
    assert.equal(calendar.days[1].potentialKwh, null)
    const { data } = prepareEnergyForecast(state, { sharedStateEnabled: true, nowMs })
    assert.equal(data.remainingLabel, `${day.potentialKwh.toFixed(1)} kWh potential left`)
    assert.deepEqual(data.periods.map(p => Number(p.valueLabel)), [6, 15, 24, 33, 42, 51, 60, 69])
    assert.deepEqual(data.periods.map(p => p.at), [0, 3, 6, 9, 12, 15, 18, 21].map(at))

    if (hours === 25) {
      // A 24-hour issue cannot promise the final hour of a fall-back day.
      pv.intervals.pop()
      pv.horizon_end = at(24)
      state.forecast.products = [pv]
      const partial = selectedDailyPv(state, { nowMs }).days[0]
      assert.equal(partial.potentialKwh, null)
      assert.equal(partial.coveredKwh, 300)
      const rolling = prepareEnergyForecast(state, { sharedStateEnabled: true, nowMs })
      assert.equal(rolling.data.remainingLabel, null)
      assert.deepEqual(rolling.data.periods, data.periods)
    }
  })
}
