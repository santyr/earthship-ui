import test from 'node:test'
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFile } from 'node:fs/promises'
import { parseHouseholdState } from '../src/lib/household/state.js'
import { prepareThermalModel } from '../src/server/presentation/thermalModel.js'
import { parseSharedThermalPerformance } from '../src/server/presentation/sharedThermalPerformance.js'
import { createLastWeatherForecast } from '../src/server/presentation/lastWeatherForecast.js'

const nowMs = Date.parse('2026-10-31T12:01:00Z')
const state = await parseHouseholdState(await readFile(new URL('./fixtures/shared-state-multiday.json', import.meta.url), 'utf8'), { nowMs })
const artifact = 'a'.repeat(64)
function forecast(first = artifact, second = first) {
  const copy = structuredClone(state)
  const products = copy.forecast.products
  products.find(p => p.target === 'air_temperature').model_id = first
  products.find(p => p.target === 'mass_temperature').model_id = second
  return copy
}
const timing = { schema: 'earthship-thermal-fit-times/v1', artifact_sha256: artifact,
  receipt_sha256: 'b'.repeat(64), created_at: '2026-10-31T10:51:20.205018+00:00',
  verified_at: '2026-10-31T10:51:27.961205+00:00', training_end: '2026-10-31T10:00:00+00:00' }
function report(when = timing, overrides = {}) {
  const metric = { count: 0, mae_f: null, bias_f: null }
  const rows = { scored_count: 0, attempted_count: 1, pending_count: 1,
    models: { model: metric, persistence: metric, recent_cycle: metric } }
  const body = {
    schema: 'earthship-shared-thermal-performance/v1',
    forecast_population: 'confirmed_shared_independent_thermal/v1',
    sampling_policy: 'first_confirmed_independent_origin_per_utc_hour/v1',
    generated_at: '2026-10-31T12:00:50+00:00', valid_until: '2026-10-31T13:00:50+00:00',
    artifact_sha256: artifact, cohort_id: 'c'.repeat(64), automatic_actuation: false,
    causal_benefit_qualified: false, physical_calibration_qualified: false, independent_origin_days: 1,
    first_issue: '2026-10-31T12:00:00+00:00', last_issue: '2026-10-31T12:00:00+00:00',
    by_horizon: { 1: rows, 6: rows, 12: rows, 24: rows }, ...(when ? { model_timing: when } : {}), ...overrides,
  }
  const view_sha256 = createHash('sha256').update(JSON.stringify(body)).digest('hex')
  return JSON.stringify({ ...body, view_sha256 })
}
function present(input = forecast(), raw = report()) {
  const performance = parseSharedThermalPerformance(raw)
  return prepareThermalModel(input, { nowMs, sharedStateEnabled: true, performance })
}
test('fit dates follow only the selected thermal products and original verification receipt', () => {
  const result = present()
  const card = result.data.card
  assert.equal(card.state, 'ready')
  assert.equal(card.revisionLabel, artifact.slice(0, 12))
  assert.equal(card.modelAgeLabel, '1h old')
  assert.equal(card.trainingAgeLabel, '2h old')
  assert.equal(card.actionWithheld, true)
  assert.equal(result.data.advisoryActive, false)
  assert.equal(card.performance.rows.length, 4)
  assert.equal(card.performance.modelTiming, undefined)
  assert.deepEqual(result.provenance.modelTiming, { artifact, receiptSha256: timing.receipt_sha256,
    createdAt: timing.created_at, verifiedAt: timing.verified_at, trainingEnd: timing.training_end })
  assert.ok(Date.parse(result.validUntil) <= Date.parse(state.forecast.valid_until))
  assert.ok(Date.parse(result.validUntil) <= Date.parse('2026-10-31T12:01:20.205Z'))
})
test('unrelated model, old reports and malformed fit clocks preserve the independent outlook', () => {
  const unrelated = artifact.slice(0, 63) + 'e'
  const cases = [present(forecast(unrelated)), present(forecast(artifact, unrelated)), present(forecast(), report(null))]
  for (const delta of [{ created_at: '2026-10-31T08:00:00+00:00' }, { artifact_sha256: unrelated },
    { verified_at: '2026-10-31T12:00:00.000001+00:00' }, { created_at: '2026-10-31T10:51:27.961206+00:00' },
    { receipt_sha256: 'invalid' }, { training_end: '2026-02-31T10:00:00+00:00' },
    { training_end: '2026-10-30T10:00:00' }, { raw: 'unwanted internal fields' }]) {
    cases.push(present(forecast(), report({ ...timing, ...delta })))
  }
  for (const result of cases) {
    assert.equal(result.data.card.state, 'ready')
    assert.ok(result.data.card.performance)
    assert.equal(result.data.card.modelAgeLabel, null)
    assert.equal(result.data.card.trainingAgeLabel, null)
    assert.equal(result.provenance.modelTiming, undefined)
    assert.equal(JSON.stringify(result).includes('unwanted internal fields'), false)
  }
})
test('expired, future or unverified reports cannot date a model', () => {
  for (const wire of [report().replace('10:51:20', '10:51:19'),
    report(timing, { generated_at: '2026-10-31T12:01:01+00:00', valid_until: '2026-10-31T13:01:01+00:00' }),
    report(timing, { generated_at: '2026-10-31T11:01:00+00:00', valid_until: '2026-10-31T12:01:00+00:00',
      first_issue: '2026-10-31T11:00:00+00:00', last_issue: '2026-10-31T11:00:00+00:00' })]) {
    const { data, provenance } = present(forecast(), wire)
    assert.equal(data.card.state, 'ready')
    assert.equal(data.card.performance, null)
    assert.equal(data.card.trainingAgeLabel, null)
    assert.equal(provenance.modelTiming, undefined)
  }
})
test('historical forecast recovery never freezes a relative model age', () => {
  let time = nowMs
  const saved = createLastWeatherForecast({ now: () => time })
  const value = present()
  saved.remember([{ name: 'thermal-model', value }])
  time += 3 * 3600000
  const historical = saved.read('thermal-model')
  assert.equal(historical.historical, true)
  assert.equal(historical.data.card.modelAgeLabel, null)
  assert.equal(historical.data.card.trainingAgeLabel, null)
  assert.equal(historical.data.card.performance, null)
  assert.equal(historical.provenance.modelTiming, undefined)
})
