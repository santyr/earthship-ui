import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import { parseHouseholdState } from '../src/lib/household/state.js'

const fixture = JSON.parse(await readFile(new URL('./fixtures/shared-state-forecast.json', import.meta.url)))
const available = { available: true, reason: null }
const unavailable = { available: false, reason: 'thermal_preparation_unavailable' }
function identify(value, key) {
  delete value[key]
  value[key] = createHash('sha256').update(JSON.stringify(value)).digest('hex')
}

// Use a single v1 product and recompute every affected identity independently.
function parse(change = () => {}) {
  const state = structuredClone(fixture)
  const forecast = state.forecast
  state.advisories = null
  forecast.products.length = 1
  const product = forecast.products[0]
  change(state, forecast, product)
  identify(product, 'product_id')
  identify(forecast, 'bundle_id')
  identify(state, 'state_id')
  return parseHouseholdState(JSON.stringify(state))
}

test('history summaries bind nonnegative counts and original checkpoint identities', async () => {
  function checkpoint(state) {
    Object.assign(state.component_status, { history_checkpoint: available, outcome_checkpoint: available })
    state.history = { event_count: 80000, event_watermark: 'a'.repeat(64),
      outcome_count: 791, outcome_watermark: 'b'.repeat(64) }
  }
  assert.ok(await parse(checkpoint))
  for (const change of [
    s => { s.history.event_count = -1 },
    s => { s.history.event_count = true },
    s => { s.history.event_watermark = {} },
    s => { s.history.outcome_count = 0 },
    s => { s.history.outcome_watermark = null },
    s => { delete s.component_status.history_checkpoint },
    s => { delete s.component_status.outcome_checkpoint },
    s => { s.component_status.history_checkpoint = unavailable },
  ]) assert.equal(await parse(s => { checkpoint(s); change(s) }), null)
})

test('partial forecasts keep valid products while component metadata stays closed', async () => {
  const partial = await parse((s, b) => {
    b.component_status.thermal = unavailable
    s.applicability.products = { reported_soc: { available: false, reason: 'bank_configuration_changed_or_unbound' } }
  })
  assert.equal(partial.forecast.products[0].target, 'potential_pv')
  assert.equal(partial.forecast.component_status.thermal.available, false)
  for (const change of [
    s => { s.learning_status.reason = {} },
    s => { s.component_status.forecast.extra = true },
    s => { s.component_status.observation_original = unavailable },
    s => { s.applicability.products = { thermal: false } },
    (_, b) => { b.component_status.load = { available: 1, reason: null } },
    (_, b) => { b.component_status.pv = { available: false, reason: null } },
    (_, b) => { b.component_status.storage = { ...available, extra: {} } },
  ]) assert.equal(await parse(change), null)
})

test('product references, identities, units and assumptions are bounded before publication to readers', async () => {
  assert.ok(await parse())
  for (const patch of [
    { schema: 'other' }, { feature_set_id: 'unknown' }, { configuration_id: {} },
    { parent_ids: ['missing'] }, { parent_ids: Array(65).fill('a'.repeat(64)) },
    { model_id: {} }, { unit: [] }, { initial_value: false }, { temporal_kind: 'unknown' },
    { uncertainty: { qualification: 'provisional', assumptions: { nominal_bank_kwh: 0 } } },
    { uncertainty: { qualification: 'provisional', assumptions: { charge_completion_modeled: {} } } },
  ]) assert.equal(await parse((s, b, p) => Object.assign(p, patch)), null)
})

test('the public bundle retains the original microsecond cutoff', async () => {
  const later = '2026-10-31T12:00:00.000001Z'
  assert.equal(await parse((s, b) => { b.available_at = later }), null)
  assert.equal(await parse((s, b) => { b.computed_at = later }), null)
  assert.equal(await parse(s => { s.assembled_at = later }), null)
  assert.ok(await parse((s, b) => {
    s.published_at = later
    b.computed_at = later
    b.available_at = later
  }))
})
