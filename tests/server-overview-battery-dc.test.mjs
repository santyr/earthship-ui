import { test } from 'node:test'
import assert from 'node:assert/strict'
import { OVERVIEW_DC_RECEIPT, OVERVIEW_DC_RECEIPT_LIMIT, prepareOverviewBatteryDc } from '../src/server/presentation/overviewBatteryDc.js'

const now = Date.parse('2026-12-04T10:00:00Z')
const epoch = '123e4567-e89b-42d3-a456-426614174000'
const current = 'battery.dc_current_ca'
const voltage = 'battery.dc_voltage_cv'
const field = (value, observedAt) => ({ status: 'valid', reason: 'ok', value, observedAt, validUntil: observedAt + 90000 })
const receipt = {
  version: 1, basis: 'native_runtime_inputs_v1', streamEpoch: epoch, sequence: 12, recordedAt: now - 1000,
  fields: { [current]: field(-364, now - 89000), [voltage]: field(5313, now - 1000) },
}
const soc = {
  version: 1, streamEpoch: epoch, recordedAt: now - 1000, status: 'valid', reason: 'ok',
  observedAt: now - 1000, scaleObservedAt: now - 1000, validUntil: now + 119000, soc: 50,
}
const source = {
  [OVERVIEW_DC_RECEIPT]: JSON.stringify(receipt), BMS_SOC_Evidence_JSON: JSON.stringify(soc),
  BMS_Comms_Status: 'OK', BMS_DevicePresent: '1', BMS_SOC: '99',
  DCData_Current: '-9.99 A', DCData_Voltage: '1.23 V', ChargerStatus: 'Float',
  Schneider_ChargerStatus_LastUpdate: new Date(now - 1000).toISOString(),
  BatteryIcon: 'iconify:mdi:battery-50', BatteryChargingStatus: 'OFF',
}

test('preserves original card formatting, exact color boundaries and qualified source identity', () => {
  const prepared = prepareOverviewBatteryDc(source, now)
  assert.deepEqual(prepared.data, { title: '-3.64 A | 53.13 V (Float)', socLabel: '50%',
    icon: 'iconify:mdi:battery-50', charging: false, background: '#CCCC00', color: '#000000' })
  assert.deepEqual(prepared.provenance.current, { item: OVERVIEW_DC_RECEIPT, field: current, streamEpoch: epoch,
    sequence: 12, recordedAt: receipt.recordedAt, observedAt: now - 89000, validUntil: now + 1000 })
  assert.equal(prepared.nextEvaluationAt, now + 1000)
  for (const [value, color] of [[12, '#800000'], [12.1, '#CC6600'], [30, '#CC6600'], [30.1, '#CCCC00'], [50.1, '#006600']]) {
    const display = prepareOverviewBatteryDc({ ...source, BMS_SOC_Evidence_JSON: JSON.stringify({ ...soc, soc: value }) }, now).data
    assert.equal(display.background, color)
  }
})

test('expires voltage, current, charger phase and state of charge independently', () => {
  const afterCurrent = prepareOverviewBatteryDc(source, now + 1000)
  assert.equal(afterCurrent.data.title, '— | 53.13 V')
  assert.equal(afterCurrent.provenance.current, null)
  assert.equal(afterCurrent.nextEvaluationAt, now + 89000)
  const chargerExpired = { ...source, Schneider_ChargerStatus_LastUpdate: new Date(now - 120000).toISOString() }
  assert.equal(prepareOverviewBatteryDc(chargerExpired, now).data.title, '-3.64 A | 53.13 V')
  assert.equal(prepareOverviewBatteryDc({ ...source, BMS_Comms_Status: 'ERROR', BatteryChargingStatus: 'ON' }, now).data.background, null)
  const unavailable = prepareOverviewBatteryDc(source, now + 119000)
  assert.equal(unavailable.data.title, 'Battery voltage and current unavailable')
  assert.equal(unavailable.data.socLabel, 'Unavailable')
  assert.equal(unavailable.data.icon, 'iconify:mdi:battery-unknown')
  assert.equal(unavailable.nextEvaluationAt, Infinity)
})

test('only fresh native samples and the existing charging switch can enable animation', () => {
  const switched = { ...source, BatteryChargingStatus: 'ON' }
  assert.equal(prepareOverviewBatteryDc(switched, now).data.charging, false)
  const charging = { ...switched, [OVERVIEW_DC_RECEIPT]: JSON.stringify({ ...receipt,
    fields: { ...receipt.fields, [current]: field(364, now - 89000) } }) }
  assert.equal(prepareOverviewBatteryDc(charging, now).data.charging, true)
  assert.equal(prepareOverviewBatteryDc(charging, now + 1000).data.charging, false)
  for (const raw of [undefined, 'null', ' '.repeat(OVERVIEW_DC_RECEIPT_LIMIT + 1),
    JSON.stringify({ ...receipt, basis: 'unexpected' }), JSON.stringify({ ...receipt, recordedAt: now + 1 }),
    JSON.stringify({ ...receipt, fields: { [current]: field(32768, now - 1000), [voltage]: field(6501, now - 1000) } })]) {
    const result = prepareOverviewBatteryDc({ ...charging, [OVERVIEW_DC_RECEIPT]: raw }, now)
    assert.equal(result.data.title, 'Battery voltage and current unavailable')
    assert.equal(result.data.charging, false)
  }
})
