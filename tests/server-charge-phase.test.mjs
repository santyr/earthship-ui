import assert from 'node:assert/strict'
import { test } from 'node:test'
import { prepareHomeLive } from '../src/server/presentation/homeLive.js'

const now = Date.parse('2026-12-08T18:00:00Z')
const epoch = '123e4567-e89b-42d3-a456-426614174000'
const soc = (value, at = now - 1000) => JSON.stringify({ version: 1, streamEpoch: epoch, recordedAt: at,
  status: 'valid', reason: 'ok', observedAt: at, scaleObservedAt: at, validUntil: at + 120000, soc: value })
const source = {
  BMS_Comms_Status: 'OK', BMS_DevicePresent: '1', BMS_SOC_Evidence_JSON: soc(100),
  ChargerStatus: 'Absorption', Schneider_ChargerStatus_LastUpdate: new Date(now - 119000).toISOString(),
  BMS_Runtime_Evaluation_JSON: JSON.stringify({ version: 1, evaluatedAt: now - 1000,
    discharge: { basis: 'off', minutes: null }, charge: { estimator: 'charge_rate', minutes: 12 } }),
}

test('full SoC in absorption preserves phase but does not imply net charge or a completion time', () => {
  const result = prepareHomeLive(source, now)
  const { battery, solarRuntime, overviewBattery } = result.data
  assert.equal(battery.chargerLabel, 'Absorption')
  assert.equal(battery.charging, false)
  assert.equal(battery.fullLabel, 'Unknown')
  assert.equal(solarRuntime.fullLabel, 'Absorption · completion unknown')
  assert.equal(overviewBattery.runtime.fullLabel, solarRuntime.fullLabel)
  assert.equal(battery.provenance.charger.validUntil, now + 1000)
  assert.equal(result.nextEvaluationAt, now + 1000)
})

test('phase expires independently, without retaining its label on missing or invalid clocks', () => {
  for (const clock of [undefined, 'NULL', 'bad', now + 1, now - 120000]) {
    const { battery, solarRuntime } = prepareHomeLive({ ...source, Schneider_ChargerStatus_LastUpdate: clock }, now).data
    assert.equal(battery.chargerLabel, 'unavailable')
    assert.equal(battery.provenance.charger, null)
    assert.equal(solarRuntime.fullLabel, 'Completion unknown')
  }
  assert.equal(prepareHomeLive(source, now + 1000).data.battery.chargerLabel, 'unavailable')
  assert.equal(prepareHomeLive({ ...source, ChargerStatus: 'unexpected' }, now).data.battery.chargerLabel, 'unavailable')
  assert.equal(prepareHomeLive({ ...source, ChargerStatus: 'Not Charging' }, now).data.battery.chargerLabel, 'Not Charging')
})

test('fresh lower SoC keeps its estimator, expired SoC cannot restore the estimate', () => {
  const input = { ...source, BMS_SOC_Evidence_JSON: soc(95, now - 119500) }
  const result = prepareHomeLive(input, now)
  assert.equal(result.data.solarRuntime.fullLabel, '12 min')
  assert.equal(result.nextEvaluationAt, now + 500)
  const stale = prepareHomeLive(input, now + 500, { previousSoc: result.retainedSoc })
  assert.equal(stale.data.solarRuntime.fullLabel, 'Completion unknown')
  assert.equal(stale.data.battery.fullLabel, '—')
})

test('a legacy positive ETA cannot override a current 100% receipt', () => {
  const { BMS_Runtime_Evaluation_JSON, ...legacy } = source
  assert.equal(prepareHomeLive({ ...legacy, BMS_TimeToFull_Smoothed: '12' }, now).data.battery.fullLabel, 'Unknown')
})

test('retains native MPPT60 stage labels without inferring completion', () => {
  for (const stage of ['Not Charging', 'Bulk', 'Absorption', 'Overcharge', 'Equalize', 'Float', 'No Float', 'Constant VI', 'Charger Disabled']) {
    const state = prepareHomeLive({ ...source, ChargerStatus: stage }, now).data
    assert.equal(state.battery.chargerLabel, stage)
    assert.equal(state.battery.fullLabel, 'Unknown')
    assert.equal(state.battery.charging, false)
  }
})

test('a failed SoC acquisition cannot re-enable a previous charge estimate', () => {
  const { BMS_SOC_Evidence_JSON, ...missing } = source
  const { battery, solarRuntime } = prepareHomeLive(missing, now).data
  assert.equal(battery.fullLabel, '—')
  assert.equal(solarRuntime.fullLabel, 'Completion unknown')
})

test('a rounded SoC cannot claim a full or empty battery on any current surface', () => {
  for (const [value, compact, detail] of [
    [0, '0%', '0.0 %'], [0.01, '<0.1%', '<0.1 %'], [0.3, '0.3%', '0.3 %'],
    [92.8, '93%', '92.8 %'], [99.5, '99.5%', '99.5 %'], [99.99, '<100%', '<100 %'],
    [100, '100%', '100.0 %'],
  ]) {
    const input = { ...source, BMS_SOC_Evidence_JSON: soc(value) }
    const result = prepareHomeLive(input, now, { includeSolarBattery: true })
    const { battery, energy } = result.data
    assert.equal(battery.value, value)
    assert.equal(battery.valueLabel, compact)
    assert.equal(energy.socLabel, compact)
    assert.equal(result.solarBattery.data.soc.label, detail)
    assert.ok(battery.chartLabel.includes('current SoC ' + compact))
    assert.equal(battery.fullLabel, value === 100 ? 'Unknown' : '12 min')
    const held = prepareHomeLive({}, now + 120000, { previousSoc: result.retainedSoc }).data
    assert.equal(held.battery.valueLabel, compact)
    assert.ok(held.battery.chartLabel.includes('last known SoC ' + compact))
    assert.equal(held.energy.socLabel, '—')
    assert.equal(held.battery.fullLabel, '—')
  }
})

test('at measured 100% only fresh positive terminal watts during absorption show finishing', () => {
  for (const [watts, direction] of [[500, 'charging'], [-500, 'discharging'], [0, 'idle'], [null, 'unavailable']]) {
    const observedAt = now - 119500
    const power = JSON.stringify({ version: 1, streamEpoch: epoch, recordedAt: observedAt, sequence: 31,
      fields: { 'battery.dc_power_w': { watts, observedAt, status: 'valid', reason: 'ok', validUntil: observedAt + 120000 } } })
    const input = { ...source, Power_Evidence_JSON: power }
    const result = prepareHomeLive(input, now)
    const { battery } = result.data
    assert.equal(battery.direction.text, direction)
    assert.equal(battery.chargerLabel, 'Absorption')
    assert.equal(battery.fullLabel, watts === 500 ? 'Finishing' : 'Unknown')
    assert.ok(battery.chartLabel.includes('Battery flow ' + direction))
    assert.ok(battery.chartLabel.includes('Controller Absorption'))
    if (watts === 500) assert.equal(result.nextEvaluationAt, now + 500)
    for (const change of [{ ChargerStatus: 'Float' }, { ChargerStatus: 'unknown' },
      { Schneider_ChargerStatus_LastUpdate: 'NULL' }]) {
      assert.equal(prepareHomeLive({ ...input, ...change }, now).data.battery.fullLabel, 'Unknown')
    }
    assert.equal(prepareHomeLive(input, now + 500).data.battery.fullLabel, 'Unknown')
    assert.equal(prepareHomeLive({ ...input, BMS_Comms_Status: 'FAULT' }, now).data.battery.fullLabel, '—')
  }
})

test('MPPT60 transition and fault labels expire independently and never imply finishing', () => {
  const observedAt = now - 2000
  const power = JSON.stringify({ version: 1, streamEpoch: epoch, recordedAt: observedAt, sequence: 2,
    fields: { 'battery.dc_power_w': { watts: 500, observedAt, status: 'valid', reason: 'ok', validUntil: observedAt + 120000 } } })
  for (const stage of ['Qualifying AC', 'Qualifying APS', 'Engaging Charger', 'Charge Fault',
    'Charger Suspend', 'AC Good', 'APS Good', 'AC Fault', 'Charge', 'Absorption Exit Pending',
    'Ground Fault', 'AC Good Pending']) {
    const inputs = { ...source, ChargerStatus: stage, Power_Evidence_JSON: power }
    const result = prepareHomeLive(inputs, now)
    const card = result.data.battery
    assert.equal(card.chargerLabel, stage)
    assert.equal(card.chargerColor, stage.endsWith('Fault') ? '#ef4444' : '#c7cfd9')
    assert.equal(card.direction.color, '#22c55e')
    assert.equal(card.direction.text, 'charging')
    assert.equal(card.fullLabel, 'Unknown')
    assert.equal(result.nextEvaluationAt, now + 1000)
    const expired = prepareHomeLive(inputs, now + 1000).data.battery
    assert.equal(expired.chargerLabel, 'unavailable')
    assert.equal(expired.direction.text, 'charging')
  }
})

test('zero time-to-full never confirms completion on either runtime path', () => {
  for (const level of [95, 100]) {
    const legacy = { ...source, BMS_SOC_Evidence_JSON: soc(level), BMS_TimeToFull_Smoothed: '0' }
    delete legacy.BMS_Runtime_Evaluation_JSON
    const expected = level === 100 ? 'Unknown' : '—'
    assert.equal(prepareHomeLive(legacy, now).data.battery.fullLabel, expected)
    const receipt = JSON.parse(source.BMS_Runtime_Evaluation_JSON)
    receipt.charge.minutes = 0
    const { battery, solarRuntime } = prepareHomeLive({
      ...legacy, BMS_Runtime_Evaluation_JSON: JSON.stringify(receipt),
    }, now).data
    assert.equal(battery.fullLabel, expected)
    assert.match(solarRuntime.fullLabel, /completion unknown/i)
  }
})
