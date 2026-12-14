import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { INDOOR, OUTDOOR } from '../src/lib/charts/temperatureForecast.js'
import { prepareModalTemperature, createIndoorOverlay } from '../src/server/presentation/modalTemperature.js'
import { prepareThermalModel } from '../src/server/presentation/thermalModel.js'
import { createLastWeatherForecast } from '../src/server/presentation/lastWeatherForecast.js'

// Synthetic paired hourly products. No site telemetry or private release fixture.
const epoch = Date.parse('2026-11-01T07:00:00Z')
const iso = offset => new Date(epoch + offset).toISOString()
const clocks = { origin: iso(0), available_at: iso(30000), valid_until: iso(900000) }
const original = { state_id: '1'.repeat(64), forecast: {
  ...clocks, bundle_id: '2'.repeat(64), scenario_id: '3'.repeat(64),
  products: ['air_temperature', 'mass_temperature'].map((target, n) => ({
    ...clocks, target, product_id: String(n + 4).repeat(64), computed_at: iso(15000),
    unit: 'degF', quality: 'provisional', model_id: '6'.repeat(64),
    intervals: Array.from({ length: 24 }, (_, i) => ({
      start: iso(i * 3600000), end: iso((i + 1) * 3600000), value: 70 + n + i / 10,
    })),
  })),
} }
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

import { mkdtemp, writeFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

async function savedArchive(t) {
  const dir = await mkdtemp(join(tmpdir(), 'thermal-restart-'))
  t.after(() => rm(dir, { recursive: true, force: true }))
  const path = join(dir, 'last.json')
  const archive = createLastWeatherForecast({ path, now: () => options.nowMs })
  const model = prepareThermalModel(original, options)
  const overlay = createIndoorOverlay(archive)
  overlay.remember(original, model, options.nowMs)
  archive.remember([{ name: 'thermal-model', value: { ...model } }])
  await archive.settled()
  const bytes = await readFile(path, 'utf8')
  async function restart(mutate) {
    if (mutate) {
      const parsed = JSON.parse(bytes)
      mutate(parsed)
      await writeFile(path, JSON.stringify(parsed))
    }
    const next = createLastWeatherForecast({ path, now: () => start + 420000 })
    const reader = createIndoorOverlay(next)
    await next.load()
    return { next, reader }
  }
  return { restart, overlay, bytes }
}

test('restarting during a missed issue retains exact historical points without republishing them on the card', async t => {
  const { restart, overlay, bytes } = await savedArchive(t)
  const { next, reader } = await restart()
  const gap = unavailable(), at = start + 420000
  const actual = reader.read(gap, at)
  assert.equal(actual?.points.length, 24)
  assert.deepEqual(actual, overlay.read(gap, at))
  assert.equal(actual.validUntil, null)
  assert.equal(actual.provenance.historical, true)
  assert.ok(Buffer.byteLength(JSON.stringify(JSON.parse(bytes).indoor)) < 4096)
  assert.equal(JSON.stringify(next.read('thermal-model')).includes('"indoor":'), false)
  assert.equal(reader.read(original, at), null)
  gap.forecast.valid_until = new Date(start + 30*3600000).toISOString()
  assert.equal(reader.read(gap, start + 3600000).points.length, 23)
  assert.equal(reader.read(gap, start + 24*3600000), null)
  gap.applicability = { products: { mass_temperature: { available: false } } }
  assert.equal(reader.read(gap, at), null)
  reader.clear()
  assert.equal(reader.read(unavailable(), at), null)
})

test('legacy, damaged and swapped archive entries cannot restore an unrelated curve', async t => {
  const { restart } = await savedArchive(t)
  for (const mutate of [
    doc => { delete doc.indoor },
    doc => { doc.indoor.values[0] += 1 },
    doc => { doc.indoor.values.pop() },
    doc => { doc.indoor.values = null },
    doc => { doc.companions['thermal-model'].provenance.productIds[0] = 'f'.repeat(64) },
    doc => { doc.companions['thermal-model'].provenance.stateId = 'different' },
  ]) {
    const { next, reader } = await restart(mutate)
    assert.equal(next.read('thermal-model').historical, true)
    assert.equal(reader.read(unavailable(), start + 420000), null)
  }
})
