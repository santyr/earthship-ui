import test from 'node:test'
import assert from 'node:assert/strict'
import { createForecastInputsReader } from '../src/server/presentation/forecastInputsReader.js'
import { prepareHouseholdAdvice } from '../src/server/presentation/householdAdvice.js'
import { createTelemetryAlertPresentation } from '../src/server/presentation/telemetryAlerts.js'
import { prepareComparison } from '../src/server/presentation/decisionComparison.js'

const at = Date.parse('2026-10-31T13:00:00Z')
const timestamp = ms => new Date(at + ms).toISOString()

test('forecast loss withdraws comparison while a fresh 12 percent receipt still wins', async () => {
  const nowMs = at + 1000
  const alert = createTelemetryAlertPresentation()
  const states = { BMS_Comms_Status: 'OK', BMS_DevicePresent: '1',
    BMS_SOC_Evidence_JSON: JSON.stringify({ version: 1, streamEpoch: '123e4567-e89b-42d3-a456-426614174000',
      recordedAt: at, status: 'valid', reason: 'ok', observedAt: at, scaleObservedAt: at, validUntil: at + 120000, soc: 12 }) }
  const project = t => alert({ states, evidence: {}, acquisition: { BMS_SOC_Evidence_JSON: t } }, { nowMs: t })
  const coreReader = { read: async () => { throw Error('fixture outage') }, readComparison: () => assert.fail(), close() {} }
  const producer = createForecastInputsReader({ coreReader, supplementReader: { read: async () => ({}), close() {} } })
  await assert.rejects(producer.read(), /unavailable/i)
  const unavailable = prepareHouseholdAdvice(null, nowMs)
  assert.equal(unavailable.views.all.available, false)
  assert.equal(unavailable.views.all.comparison, undefined)
  const measured = project(nowMs)
  assert.equal(measured.data.full.winner.id, 'battery-soc-critical')
  assert.equal(measured.data.withoutFreshness.winner.id, 'battery-soc-critical')
  assert.equal(project(at + 120000).data.full.ordered.some(row => row.id === 'battery-soc-critical'), false)
  producer.close()
})

test('a missing comparison has no effect on core or supplements and a retry can recover', async () => {
  const core = { state_id: 'a'.repeat(64) }, comparison = { stateId: core.state_id }
  let requests = 0
  const reader = createForecastInputsReader({
    coreReader: { async read() { return core }, async readComparison(state) {
      assert.equal(state, core)
      if (++requests === 1) throw Error('receipt missing')
      return comparison
    }, close() {} },
    supplementReader: { async read() { return { current: true } }, close() {} },
  })
  const first = await Promise.all([reader.read(), reader.read()])
  assert.equal(first[0], first[1])
  assert.deepEqual(first[0], { core, supplements: { current: true } })
  assert.equal((await reader.read()).comparison, comparison)
  assert.equal(requests, 2)
  reader.close()
  await assert.rejects(reader.read(), /closed/)
})

test('screen uses the earliest original deadline and the measured alarm takes precedence', () => {
  const state = { state_id: 'a', advisories: { valid_until: timestamp(60000), outlook: {} }, applicability: {} }
  const hold = { values: { ac: 0, air: 67, soc: null }, start: timestamp(3600000), end: timestamp(7200000),
    valid_until: timestamp(90000) }
  const review = { stateId: 'a', hold, confirmedAt: timestamp(0),
    alternative: { status: 'withheld', values: { ac: null, air: null, soc: null } } }
  const result = prepareComparison(state, review, at)
  assert.match(result.view.baseline, /0.00 kWh AC/)
  assert.doesNotMatch(result.view.baseline, /battery/)
  assert.match(result.view.label, /withheld/)
  assert.equal(prepareComparison(state, review, at + 60000), null)
  assert.equal(prepareComparison(state, review, at - 1), null)
  state.advisories.outlook.status = 'actual_critical'
  assert.equal(prepareComparison(state, review, at), null)
})

test('an unavailable demand product cannot leave an apparently current fan estimate', () => {
  const state = { state_id: 'a', advisories: { valid_until: timestamp(60000), outlook: {} },
    applicability: { products: { household_demand: { available: false } } } }
  const hold = { values: { ac: 0, air: 67, soc: null }, start: timestamp(3600000), end: timestamp(7200000),
    valid_until: timestamp(90000) }
  const review = { stateId: 'a', hold, confirmedAt: timestamp(0),
    alternative: { status: 'withheld', values: { ac: .03, air: null, soc: null } } }
  const result = prepareComparison(state, review, at)
  assert.equal(result.view.alternative, null)
  assert.doesNotMatch(result.view.baseline, /kWh/)
  assert.match(result.view.baseline, /67.0 °F/)
  review.alternative.status = 'illustration'
  assert.equal(prepareComparison(state, review, at), null)
})
