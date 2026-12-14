import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { INDOOR, OUTDOOR } from '../src/lib/charts/temperatureForecast.js'
import { prepareModalTemperature, createIndoorOverlay } from '../src/server/presentation/modalTemperature.js'
import { prepareThermalModel } from '../src/server/presentation/thermalModel.js'
import { createLastWeatherForecast } from '../src/server/presentation/lastWeatherForecast.js'

const original = JSON.parse(await readFile(new URL('./fixtures/shared-state-multiday.json', import.meta.url)))
const start = Date.parse(original.forecast.origin)
const options = { sharedStateEnabled: true, nowMs: start + 60000 }
const indoor = [{ name: INDOOR }]
const unavailable = () => {
  const state = structuredClone(original)
  state.forecast.bundle_id = 'a'.repeat(64)
  state.forecast.origin = new Date(start + 300000).toISOString()
  state.forecast.available_at = new Date(start + 360000).toISOString()
  state.forecast.products = state.forecast.products.filter(p => !['air_temperature','mass_temperature'].includes(p.target))
  state.forecast.component_status = { thermal: { available: false, reason: 'selected_thermal_inputs_unavailable' } }
  return state
}
function setup() {
  const retained = createLastWeatherForecast({ now: () => options.nowMs })
  const model = prepareThermalModel(original, options)
  const overlay = createIndoorOverlay(retained)
  overlay.remember(original, model, options.nowMs)
  retained.remember([{ name: 'thermal-model', value: model }])
  const read = (state, nowMs = start + 420000, series = indoor) =>
    prepareModalTemperature(series, { ...options, nowMs, state, overlay })
  return { read, overlay, model }
}
test('first missed issue uses only historical points from the selected thermal card', () => {
  const { read, model } = setup()
  const previous = read(original, options.nowMs)
  const held = read(unavailable())
  assert.equal(previous.points.length, 24)
  assert.deepEqual(held.points, previous.points)
  assert.match(held.description, /Last forecast.*issued/i)
  assert.match(held.description, /unavailable/i)
  assert.equal(held.provenance.historical, true)
  assert.equal(held.provenance.bundleId, model.provenance.bundleId)
  assert.equal(held.provenance.sourceValidUntil, model.provenance.sourceValidUntil)
  assert.equal(held.validUntil, null)
  assert.equal(read(original).provenance.historical, undefined)
})
test('withdrawal, absent state, other products and a closed owner cannot reuse a hallway curve', () => {
  const { read, overlay } = setup()
  const state = unavailable()
  assert.equal(read(null).points.length, 0)
  assert.notEqual(read(state, start + 420000, [{ name: OUTDOOR }]).provenance.historical, true)
  state.applicability = { products: { air_temperature: { available: false } } }
  assert.equal(read(state).points.length, 0)
  overlay.clear()
  assert.equal(read(unavailable()).points.length, 0)
})
test('historical projection keeps original expiry and drops elapsed points', () => {
  const { read } = setup()
  const state = unavailable()
  state.forecast.valid_until = new Date(start + 26*3600000).toISOString()
  assert.equal(read(state, start + 3600001).points.length, 23)
  assert.equal(read(state, start + 25*3600000).points.length, 0)
})

test('unconfirmed, mismatched or missing archive evidence cannot supply a previous curve', () => {
  const model = prepareThermalModel(original, options)
  for (const archived of [null, { historical: false }, { historical: true, provenance: {
    ...model.provenance, bundleId: 'b'.repeat(64),
  } }]) {
    const overlay = createIndoorOverlay({ read: () => archived })
    overlay.remember(original, model, options.nowMs)
    assert.equal(overlay.read(unavailable(), start + 420000), null)
  }
})

test('clock boundaries, other refusals and same-issue conflict stay unavailable', () => {
  const { overlay } = setup()
  const state = unavailable()
  for (const when of [start + 359999, start + 900000]) assert.equal(overlay.read(state, when), null)
  state.forecast.origin = original.forecast.origin
  assert.equal(overlay.read(state, start + 420000), null)
  const conflict = unavailable()
  conflict.forecast.component_status.thermal.reason = 'policy_changed'
  assert.equal(overlay.read(conflict, start + 420000), null)
})
