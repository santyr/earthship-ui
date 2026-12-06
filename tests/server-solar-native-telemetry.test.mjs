import { test } from 'node:test'
import assert from 'node:assert/strict'
import { createSolarNativeTelemetryOwner, prepareSolarNativeTelemetry, solarStationDetail,
  SOLAR_NATIVE_TELEMETRY_ITEMS } from '../src/server/presentation/solarNativeTelemetry.js'

const now = Date.parse('2026-12-04T11:00:00Z')
const epoch = '123e4567-e89b-42d3-a456-426614174000'
const row = (state, lastStateUpdate = now - 1000) => ({ state, lastStateUpdate })
const field = (watts, ttl, observedAt = now - 1000) => ({ status: 'valid', reason: 'ok', observedAt, validUntil: observedAt + ttl, watts })
const receipt = (fields, basis) => JSON.stringify({ version: 1, ...(basis ? { basis } : {}), streamEpoch: epoch, sequence: 1, recordedAt: now - 500, fields })
const pv = (input, output) => ({ Power_Evidence_JSON: row(receipt({
  'pv.input_power_w': field(input, 120000), 'pv.output_power_w': field(output, 120000),
})) })
const ac = (watts, basis = 'inverter_output') => ({ Inverter_AC_Evidence_JSON: row(receipt({ 'inverter.ac_output_w': field(watts, 30000) }, basis)) })

test('prepares Solar battery diagnostics from the shared DC receipt and original update clocks', () => {
  const dcFields = {
    'battery.dc_voltage_cv': { ...field(5760, 90000), value: 5760 },
    'battery.dc_current_ca': { ...field(0, 90000, now - 89000), value: 0 },
  }
  const sources = {
    BMS_Runtime_Input_Evidence_JSON: row(receipt(dcFields, 'native_runtime_inputs_v1')),
    Power_Evidence_JSON: row(receipt({ 'battery.dc_power_w': field(0, 120000) })),
    ChargerStatus: row('Float'), SchneiderChargeState: row('CHARGING', now - 3600000),
    SchneiderTelemetry_Status: row('OK,chargeState=CHARGING,ages=dc:5/120', now - 86400000),
    Schneider_DCData_LastUpdate: row(new Date(now - 119000).toISOString()),
    Schneider_MPPT60_Fast_LastUpdate: row(new Date(now - 1000).toISOString()),
    Schneider_ChargerStatus_LastUpdate: row(new Date(now - 1000).toISOString()),
    Schneider_ACLoad_LastUpdate: row(new Date(now - 1000).toISOString()),
    BMS_Charge_Cycles: row('0'), BMS_Discharge_Count: row('1', now - 149000),
  }
  const fresh = prepareSolarNativeTelemetry(sources, now)
  assert.deepEqual(fresh.data.bankVoltage, { label: '57.60 V', color: 'green', detail: 'Power 0 W' })
  assert.deepEqual(fresh.data.batteryCurrent, { label: '0.0 A', color: 'green', detail: 'Charging' })
  assert.deepEqual(fresh.data.charger, { label: 'Float', color: 'green', detail: 'CHARGING' })
  assert.equal(fresh.data.cycleCount.label, '0 chg · 1 dis')
  assert.equal(fresh.data.telemetry.label, 'OK')
  assert.equal(fresh.provenance.sources.SchneiderTelemetry_Status.observedAt, now - 86400000)
  assert.equal(fresh.provenance.sources['battery:current'].validUntil, now + 1000)
  assert.equal(fresh.nextEvaluationAt, now + 1000)

  const boundary = prepareSolarNativeTelemetry(sources, now + 1000)
  assert.equal(boundary.data.telemetry.label, 'OK')
  assert.equal(boundary.data.batteryCurrent.label, '—')
  assert.equal(boundary.data.cycleCount.label, '0 chg · — dis')
  assert.equal(prepareSolarNativeTelemetry(sources, now + 1001).data.telemetry.label, '—')
  const stale = prepareSolarNativeTelemetry({ ...sources, BMS_Charge_Cycles: row('65536'),
    SchneiderTelemetry_Status: row('STALE:dc|acload,chargeState=UNKNOWN') }, now + 1001)
  assert.equal(stale.data.telemetry.label, 'STALE:dc|acload')
  assert.equal(stale.data.telemetry.background, '#8B0000')
  assert.equal(stale.data.cycleCount.label, '—')
})

test('renders current MPPT overnight zeros and controller output with original units', () => {
  const result = prepareSolarNativeTelemetry({ ...pv(0, 0),
    MPPT60_Native_PV_Voltage_mV: row('0'), MPPT60_Native_PV_Current_mA: row('0'),
    MPPT60_Native_DC_OutputVoltage_mV: row('53100'), MPPT60_Native_DC_OutputCurrent_mA: row('0'),
    MPPT60_Native_EnergyFromPV_Today_Wh: row('0'), MPPT60_Native_EnergyFromPV_ThisHour_Wh: row('0'),
    MPPT60_Native_EnergyToBatteryThisWeek_Wh: row('33057'),
  }, now, { irradianceLabel: '0.0 W/m²', skyLabel: 'Night' })
  assert.deepEqual(result.data.pvPower, { label: '0 W', color: 'gray', detail: 'Irradiance 0.0 W/m² · Night' })
  assert.deepEqual(result.data.pvInput, { label: '0 V', detail: '0 A', color: 'gray' })
  assert.equal(result.data.mpptOutput.detail, '53 V · 0 A')
  assert.equal(result.data.pvToday.detail, 'This hour 0 kWh')
  assert.equal(result.data.outputToday.detail, 'Week 33 kWh')
  assert.equal(result.provenance.sources.MPPT60_Native_PV_Voltage_mV.observedAt, now - 1000)
  assert.equal(result.nextEvaluationAt, now + 119000)
})

test('preserves original PV, phase, load and temperature color boundaries', () => {
  for (const [watts, color] of [[49, 'gray'], [50, 'yellow'], [399, 'yellow'], [400, 'orange'], [999, 'orange'], [1000, 'deeporange']]) {
    const result = prepareSolarNativeTelemetry(pv(watts, 25), now)
    assert.equal(result.data.pvPower.color, color)
    assert.equal(result.data.mpptOutput.color, 'green')
  }
  const inverter = { ...ac(2000), ConextGateway_ACTotalCurrentValue: row('0.91 A'), ConextGateway_ACFrequencyValue: row('60 Hz'),
    ConextGateway_AcPhaseA_Acvoltageton: row('114 V'), ConextGateway_AcPhaseB_Acvoltageton: row('126.1 V'),
    ConextGateway_TransformerTemperature: row('110 °F'), ConextGateway_CabinetTemperature: row('84.254 °F'),
    ConextGateway_HeatSinkTemperature: row('84.704 °F') }
  const result = prepareSolarNativeTelemetry(inverter, now)
  assert.deepEqual(result.data.acLoad, { label: '2000 W', detail: '0.91 A · 60.0 Hz', color: 'red' })
  assert.equal(result.data.phaseA.color, 'orange')
  assert.equal(result.data.phaseB.color, 'red')
  assert.equal(result.data.inverterTemperature.color, 'orange')
  assert.equal(result.data.inverterTemperature.detail, 'Cabinet 84.3 °F · Heatsink 84.7 °F')
  assert.equal(result.nextEvaluationAt, now + 29000)
})

test('withdraws each expired quantity independently and rejects a mismatched inverter receipt', () => {
  const items = { ...pv(251, 150), ...ac(150, 'unexpected'),
    ConextGateway_ACTotalCurrentValue: row('0.91 A', now - 30000), ConextGateway_ACFrequencyValue: row('60 Hz'),
    MPPT60_Native_PV_Voltage_mV: row('51000', now - 120000), MPPT60_Native_PV_Current_mA: row('1234') }
  const result = prepareSolarNativeTelemetry(items, now)
  assert.deepEqual(result.data.acLoad, { label: '—', detail: '— · 60.0 Hz', color: 'gray' })
  assert.deepEqual(result.data.pvInput, { label: '—', detail: '1 A', color: 'gray' })
  assert.equal(result.data.pvPower.label, '251 W')
  assert.equal(SOLAR_NATIVE_TELEMETRY_ITEMS.length, new Set(SOLAR_NATIVE_TELEMETRY_ITEMS).size)
})

test('shares a bounded reader batch and withdraws values at the original deadlines', async () => {
  let clock = now, active = 0, peak = 0
  const called = []
  const item = 'MPPT60_Native_PV_Voltage_mV'
  const station = solarStationDetail({ status: 'available', validUntil: new Date(now + 3000).toISOString(),
    provenance: { item: 'WeatherStation_Quality_JSON', lastReceivedAt: 'original receipt' },
    data: { mainUiConditions: { conditions: [{ title: 'Sky', label: 'Night', subtitle: 'Solar 0 W/m²' }] } } })
  const tick = () => new Promise(resolve => setImmediate(resolve))
  const owner = createSolarNativeTelemetryOwner({ now: () => clock, readStation: () => station, reader: { async read(name) {
    called.push(name)
    peak = Math.max(peak, ++active)
    await tick()
    active--
    if (name !== item) throw Error('Unavailable')
    return { name, state: '0', lastStateUpdate: now - 115000, acquiredAt: clock }
  } } })
  assert.equal(owner.read(), owner.read())
  assert.equal(owner.statistics.active, 1)
  while (owner.statistics.active) await tick()
  assert.deepEqual(called, SOLAR_NATIVE_TELEMETRY_ITEMS)
  assert.equal(peak, 2)
  assert.equal(owner.statistics.entries, 1)
  const first = owner.read()
  assert.equal(first.data.pvInput.label, '0 V')
  assert.equal(first.data.pvPower.detail, 'Irradiance 0 W/m² · Night')
  assert.equal(first.provenance.station.lastReceivedAt, 'original receipt')
  assert.equal(first.validUntil, now + 3000)
  clock += 3000
  assert.equal(owner.read().data.pvPower.detail, null)
  clock += 2000
  assert.equal(owner.read().data.pvInput.label, '—')
  while (owner.statistics.active) await tick()
  assert.equal(owner.read().data.pvInput.label, '—')
  clock += 5000
  owner.read()
  while (active === 0) await Promise.resolve()
  owner.close()
  while (owner.statistics.active) await tick()
  assert.equal(called.length, 2 * SOLAR_NATIVE_TELEMETRY_ITEMS.length + 2)
  assert.deepEqual(owner.statistics, { active: 0, entries: 0 })
  assert.equal(owner.read(), null)
})

test('the source memo does not impose an artificial polling deadline', async () => {
  const item = 'MPPT60_Native_PV_Voltage_mV'
  const owner = createSolarNativeTelemetryOwner({ now: () => now, reader: { async read(name) {
    return { name, state: name === item ? '87000' : 'NULL', lastStateUpdate: now - 1000, acquiredAt: now }
  } } })
  try {
    owner.read()
    while (owner.statistics.active) await new Promise(resolve => setImmediate(resolve))
    assert.equal(owner.read().validUntil, now + 15000)
  } finally { owner.close() }
})
