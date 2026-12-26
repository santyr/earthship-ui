import { test } from 'node:test'
import { buildHistoryOption } from '../src/lib/charts/options.js'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { calibratedEnergy, CALIBRATED_NOW } from './fixtures/calibrated-energy.js'
import { energyObservation } from './fixtures/household-energy.js'
import { prepareStorageForecast, createLegacyStorageReader } from '../src/server/presentation/storageForecast.js'
import { storageForecastPresentation, predictedLowSoc } from '../src/lib/energy/storageForecast.js'
import { parseHouseholdState } from '../src/lib/household/state.js'
import { createLegacyEnergyReader } from '../src/server/presentation/energyForecast.js'
test('calibrated and fallback storage retain original points, earliest trough, source and expiry', () => {
  for (const calibrated of [JSON.stringify(calibratedEnergy()), null]) {
    const input = { calibrated, energy: JSON.stringify(energyObservation()) }
    const expected = storageForecastPresentation(calibrated, { fallbackRaw: input.energy, nowMs: CALIBRATED_NOW })
    const target = predictedLowSoc(expected, CALIBRATED_NOW)
    const result = prepareStorageForecast(input, { sharedStateEnabled: false, nowMs: CALIBRATED_NOW })
    assert.deepEqual(result.data.forecast, expected)
    assert.ok(result.data.lowLabel.startsWith(`Predicted low SoC ${target[1].toFixed(1)}%`))
    assert.equal(result.provenance.source, expected.source)
    assert.equal(prepareStorageForecast(input, { sharedStateEnabled: false, nowMs: expected.validUntilMs }), null)
  }
})
test('shared 72-hour storage remains bounded and does not truncate its low-before-recovery trajectory', async () => {
  const nowMs = Date.parse('2026-10-31T12:01:00Z')
  const state = await parseHouseholdState(await readFile(new URL('./fixtures/shared-state-multiday.json', import.meta.url), 'utf8'), { nowMs })
  const result = prepareStorageForecast(state, { sharedStateEnabled: true, nowMs })
  assert.equal(result.data.forecast.points.length, 73); assert.equal(result.data.forecast.horizonHours, 72)
  assert.match(result.data.lowLabel, /0.0%/); assert.match(result.data.lowTitle, /72-hour/)
  assert.equal(result.provenance.bundleId, state.forecast.bundle_id)
  assert.ok(Buffer.byteLength(JSON.stringify(result.data)) < 16384)
})
test('energy and storage acquisition share one bounded legacy read and retain independent fallback failure', async () => {
  let calls = 0, fail = false, clock = CALIBRATED_NOW
  const reader = createLegacyEnergyReader({ now: () => clock, read: async () => { calls++; if (fail) throw Error('missing'); return JSON.stringify(energyObservation()) } })
  const storage = createLegacyStorageReader({ energyReader: reader, read: async () => { throw Error('calibrated missing') } })
  const [energy, input] = await Promise.all([reader.read(), storage.read()])
  assert.equal(calls, 1); assert.equal(input.energy, energy); assert.equal(input.calibrated, null)
  fail = true; clock += 1000; await assert.rejects(reader.read(), /missing/)
  reader.close(); await assert.rejects(reader.read(), /closed/)
})

test('shared low includes the starting point even with immediate recovery and keeps the earlier tie', async () => {
  const nowMs = Date.parse('2026-10-31T12:01:00Z')
  const state = structuredClone(await parseHouseholdState(await readFile(new URL('./fixtures/shared-state-multiday.json', import.meta.url), 'utf8'), { nowMs }))
  const p = state.forecast.products.find(row => row.target === 'reported_soc')
  for (const initial of [9, 10, 12]) {
    p.initial_value = initial
    for (const row of p.intervals) row.value = 95
    const result = prepareStorageForecast(state, { sharedStateEnabled: true, nowMs })
    assert.match(result.data.lowLabel, new RegExp('^Predicted low SoC ' + initial + '\\.0%'))
    assert.match(result.data.lowTitle, /initial SoC/)
    assert.match(result.data.lowLabel, /MDT/)
    p.intervals[1].value = initial
    assert.equal(prepareStorageForecast(state, {sharedStateEnabled:true,nowMs}).data.lowLabel, result.data.lowLabel)
  }
  p.initial_value = 85
  p.intervals[1].value = 10
  p.intervals[3].value = 9
  const {data} = prepareStorageForecast(state,{sharedStateEnabled:true,nowMs})
  assert.match(data.lowLabel, /^Predicted low SoC 9\.0%/)
  assert.equal(data.forecast.points.at(-1)[1], 95)
  assert.equal(prepareStorageForecast(state,{sharedStateEnabled:true,nowMs:Date.parse(p.valid_until)}), null)
})

test('legacy low remains future-only', () => {
  const now = 5000
  assert.deepEqual(predictedLowSoc({ validUntilMs: 9000, points: [[3000, 9], [7000, 95]] }, now), [7000,95])
})

test('a native low before recovery supplements every hourly target and requires a selected PV boundary', async () => {
  const nowMs = Date.parse('2026-10-31T12:01:00Z')
  const state = structuredClone(await parseHouseholdState(await readFile(new URL('./fixtures/shared-state-multiday.json', import.meta.url), 'utf8'), { nowMs }))
  const p = state.forecast.products.find(row => row.target === 'reported_soc')
  const pv = state.forecast.products.find(row => row.target === 'potential_pv')
  p.initial_value = 85
  p.intervals.length = 24
  for (const r of p.intervals) r.value = 95
  p.horizon_end = p.intervals.at(-1).end
  const view = () => prepareStorageForecast(state, { sharedStateEnabled: true, nowMs })
  const at = '2026-10-31T12:30:00Z'
  function split(rows, value) {
    const r = rows[0]
    rows.splice(0, 1, { ...r, end: at, value }, { ...r, start: at })
  }
  split(p.intervals, 9)
  assert.equal(view(), null)
  split(pv.intervals, 0)
  const { data } = view()
  assert.match(data.lowLabel, /9\.0%.*6:30 AM MDT/)
  assert.equal(data.forecast.points.length, 26)
  const overlay = socForecast => buildHistoryOption({ socForecast, nowMs, widthPx: 500,
    series: [{ name: 'BMS_SOC', label: 'SoC' }], pointsPerSeries: [[{ time: nowMs - 60000, state: 70 }]] }).series
  const series = overlay(data.forecast)
  assert.equal(series.length, 2)
  assert.equal(series[1].lineStyle.type, 'dashed')
  assert.deepEqual(series[1].data, data.forecast.points.map(([at, value]) => [at, value, value]))
  for (const invalid of [{ productId: null }, { schema: undefined }, { points: data.forecast.points.filter((_, i) => i !== 2) },
    { points: data.forecast.points.toReversed() }, { validUntilMs: nowMs }]) {
    assert.equal(overlay({ ...data.forecast, ...invalid }).length, 1)
  }
  assert.equal(data.forecast.points.at(-1)[1], 95)
  p.intervals[0].value = 90
  assert.equal(view(), null)
  p.intervals[0].value = 9
  p.intervals.splice(1, 1)
  p.intervals[1].start = at
  assert.equal(view(), null)
})
