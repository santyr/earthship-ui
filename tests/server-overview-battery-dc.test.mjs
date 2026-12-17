import { prepareBatteryCard } from '../src/server/presentation/batteryCard.js'
import { HOME_LIVE_ITEMS, prepareHomeLive } from '../src/server/presentation/homeLive.js'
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

const wattsTerminal = (watts, observedAt = now - 2000) => JSON.stringify({
  version: 1, streamEpoch: epoch, recordedAt: observedAt, sequence: 31,
  fields: { 'battery.dc_power_w': { watts, observedAt, status: 'valid', reason: 'ok', validUntil: observedAt + 120000 } },
})
const contradictory = { ...source, DCData_Current: '12.3 A', DCData_Voltage: '49 V', DCData_Native_Power: '600' }
const active = { ...contradictory, Power_Evidence_JSON: wattsTerminal(-193) }

test('Home battery amps share the native sample, independent of signed watts and charge phase', () => {
  const result = prepareHomeLive(active, now)
  const battery = result.data.battery
  assert.equal(battery.currentLabel, '-3.6 A')
  assert.equal(battery.chargerLabel, 'Float')
  assert.equal(battery.direction.text, 'discharging')
  assert.equal(battery.provenance.current.observedAt, now - 89000)
  assert.deepEqual(battery.provenance.current, result.provenance.overviewBattery.dc.current)
  assert.equal(result.data.overviewBattery.dc.title, '-3.64 A | 53.13 V (Float)')
  assert.equal(result.nextEvaluationAt, now + 1000)
  assert.equal(prepareBatteryCard(active, now).nextEvaluationAt, now + 1000)
  assert.equal(HOME_LIVE_ITEMS.filter(name => name === OVERVIEW_DC_RECEIPT).length, 1)
  assert.ok(!['DCData_Current','DCData_Voltage','DCData_Native_Power'].some(name => HOME_LIVE_ITEMS.includes(name)))
})

test('a still valid watt or charger label cannot renew an expired ampere reading', () => {
  assert.equal(prepareHomeLive(active, now + 999).data.battery.currentLabel, '-3.6 A')
  const after = prepareHomeLive(active, now + 1000).data.battery
  assert.equal(after.currentLabel, '—')
  assert.equal(after.provenance.current, null)
  assert.equal(after.chargerLabel, 'Float')
  assert.equal(after.direction.text, 'discharging')
  const fresh = JSON.stringify({ ...receipt, sequence: 13, recordedAt: now + 1000,
    fields: { [current]: field(-364, now + 1000) } })
  const recovered = prepareHomeLive({ ...active, [OVERVIEW_DC_RECEIPT]: fresh }, now + 1000).data.battery
  assert.equal(recovered.currentLabel, '-3.6 A')
  assert.equal(recovered.provenance.current.sequence, 13)
})

test('unclocked current cannot stand in for a missing, malformed or out-of-range receipt', () => {
  for (const raw of [null, undefined, 'UNDEF', JSON.stringify({ ...receipt, recordedAt: now + 1 }),
    JSON.stringify({ ...receipt, fields: { [current]: field(32768, now) } }),
    JSON.stringify({ ...receipt, fields: { [current]: { ...field(100, now - 89000), validUntil: now + 25000 } } })]) {
    const state = { ...active, [OVERVIEW_DC_RECEIPT]: raw }
    if (raw === undefined) delete state[OVERVIEW_DC_RECEIPT]
    const { data } = prepareHomeLive(state, now)
    assert.equal(data.battery.currentLabel, '—')
    assert.equal(data.battery.provenance.current, null)
    assert.equal(data.battery.direction.text, 'discharging')
  }
})

test('a current sample, even zero, does not substitute for missing or expired terminal power', () => {
  for (const value of [0, 1234, -1234]) {
    const state = { ...contradictory, [OVERVIEW_DC_RECEIPT]: JSON.stringify({
      ...receipt, fields: { [current]: field(value, now - 1000) },
    }) }
    for (const inputs of [state, { ...state, Power_Evidence_JSON: wattsTerminal(-130, now - 120000) }]) {
      const result = prepareBatteryCard(inputs, now)
      assert.equal(result.data.currentLabel, `${(value / 100).toFixed(1)} A`)
      assert.equal(result.data.direction.text, 'unavailable')
      assert.equal(result.terminalWatts, null)
      assert.equal(result.data.charging, false)
    }
  }
})
