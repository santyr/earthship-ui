import { test } from 'node:test'
import assert from 'node:assert/strict'
import { EventEmitter } from 'node:events'
import { createSolarDiagnosticHistory, SOLAR_DIAGNOSTIC_CHART } from '../src/server/presentation/solarDiagnosticHistory.js'
import { SOLAR_DIAGNOSTIC_TREND_ITEMS } from '../src/server/presentation/solarDiagnosticTrends.js'
import { createRegisteredChartHttp } from '../src/server/presentation/inlineHistoryHttp.js'
import { prepareSolarNativeTelemetry, SOLAR_NATIVE_TELEMETRY_ITEMS } from '../src/server/presentation/solarNativeTelemetry.js'

const initial = Date.parse('2026-12-04T10:00:00Z')
const input = { chart: SOLAR_DIAGNOSTIC_CHART, hours: 24, width: 320 }
const settled = () => new Promise(resolve => setImmediate(resolve))

test('fixed HTTP route denies unknown Items, invalid windows and command methods', async () => {
  const owner = createSolarDiagnosticHistory({ now: () => initial, reader: { async read() { return null } } })
  const http = createRegisteredChartHttp({ owner, path: '/api/charts/v1/solar', chartIds: [SOLAR_DIAGNOSTIC_CHART],
    allowed: (_chart, hours) => hours === 24 })
  async function request(method, query) {
    const response = new EventEmitter()
    response.statusCode = 200
    response.headers = {}
    response.setHeader = (key, value) => { response.headers[key] = value }
    response.end = body => { response.body = body; response.emit('finish') }
    await http.middleware({ method, url: '/api/charts/v1/solar?' + query }, response)
    return response
  }
  try {
    const query = 'chart=solar-diagnostics&hours=24&width=320'
    assert.equal((await request('PUT', query)).statusCode, 405)
    assert.equal((await request('GET', query.replace('solar-diagnostics', 'DCData_Current'))).statusCode, 400)
    assert.equal((await request('GET', query.replace('hours=24', 'hours=720'))).statusCode, 400)
    const valid = await request('GET', query)
    assert.equal(valid.statusCode, 200)
    assert.equal(valid.headers['X-Earthship-Chart-Lease-Ms'], '5000')
    assert.equal(JSON.parse(valid.body).schema, 'earthship-solar-history/v1')
    assert.equal(http.statistics.active, 0)
  } finally { http.close(); owner.close() }
})

test('concurrent diagnostics viewers share a single bounded source batch', async () => {
  const calls = []
  let active = 0, peak = 0
  const owner = createSolarDiagnosticHistory({ now: () => initial, reader: { async read(item, range) {
    calls.push({ item, range })
    peak = Math.max(peak, ++active)
    await settled()
    active--
    const start = Date.parse(range.starttime)
    return { ...range, acquiredAt: initial, rows: Array.from({ length: 126 }, (_, index) => ({ time: start + index * 60000, state: String(index) })) }
  } } })
  const simultaneous = await Promise.all([input, { ...input, width: 580 }, input].map(value => owner.readWithLease(value)))
  assert(simultaneous.every(view => JSON.parse(view.wire).data.state === 'empty'))
  for (let attempts = 0; owner.statistics.active && attempts < 12; attempts++) await settled()
  assert.deepEqual(calls.map(call => call.item), SOLAR_DIAGNOSTIC_TREND_ITEMS)
  assert.equal(peak, 1)
  const result = await owner.readWithLease(input)
  const payload = JSON.parse(result.wire)
  assert.equal(payload.schema, 'earthship-solar-history/v1')
  assert.equal(result.leaseMs, 5000)
  assert.deepEqual(payload.data.cards.map(card => card.item), SOLAR_DIAGNOSTIC_TREND_ITEMS)
  assert.equal(payload.data.cards.find(card => card.item === 'DCData_Current').trend.points.at(-1)[1], 125)
  assert.equal(payload.provenance.sources.DCData_Current.validUntil, initial + 300000)
  assert(Buffer.byteLength(result.wire) < 32768)
  assert.equal(calls.length, 8)
  owner.close()
  await assert.rejects(owner.readWithLease(input), /Invalid Solar/)
})

test('original leases expire through a failed refresh and shutdown stops the batch', async () => {
  let current = initial, failing = false, calls = 0, release
  const owner = createSolarDiagnosticHistory({ now: () => current, reader: { async read(_name, range) {
    calls++
    if (failing) return new Promise((_resolve, reject) => { release = reject })
    const start = Date.parse(range.starttime)
    return { ...range, acquiredAt: current, rows: Array.from({ length: 61 }, (_, index) => ({ time: start + index * 60000, state: String(index) })) }
  } } })
  await owner.readWithLease(input)
  await settled()
  failing = true
  current += 299999
  assert.equal((await owner.readWithLease(input)).leaseMs, 1)
  current++
  const expired = JSON.parse((await owner.readWithLease(input)).wire)
  assert.equal(expired.data.state, 'empty')
  assert(expired.data.cards.every(card => card.trend === null && card.statusLabel === 'Loading history…'))
  assert.equal(calls, 9)
  owner.close()
  release(new TypeError('fetch failed'))
  await settled()
  assert.equal(calls, 9)
  assert.deepEqual(owner.statistics, { active: 0, entries: 0 })
})

test('Solar measurements withdraw on the Home source deadline while history remains independently owned', async () => {
  let now = initial
  const soc = { label: '85.0 %', detail: 'BMS 802 closed-loop · 3 min ago', color: '#22c55e' }
  const health = { label: 'OK', color: 'green', detail: 'LYNK II · comms + presence' }
  const owner = createSolarDiagnosticHistory({ now: () => now, reader: { async read() { return null } }, readBattery: () => ({
    validUntil: initial + 1000, data: { soc, health }, provenance: { socAge: { observedAt: initial - 180000 } },
  }) })
  try {
    const active = await owner.readWithLease(input)
    assert.equal(active.leaseMs, 1000)
    assert.deepEqual(JSON.parse(active.wire).data.cards.find(card => card.item === 'BMS_SOC').measurement, soc)
    assert.deepEqual(JSON.parse(active.wire).data.batteryHealth, health)
    now += 1000
    const expired = JSON.parse((await owner.readWithLease(input)).wire)
    assert(expired.data.cards.every(card => card.measurement === null))
    assert.equal(expired.data.batteryHealth, null)
    assert.equal(expired.provenance.battery, null)
  } finally { owner.close() }
})

test('returns prepared telemetry and source provenance within the existing chart bound', async () => {
  let now = initial
  const values = Object.fromEntries(SOLAR_NATIVE_TELEMETRY_ITEMS.map(name => [name, { lastStateUpdate: initial - 1,
    state: name.includes('Current') ? '121.234 A' : name.endsWith('Voltage_mV') ? '123456' : '123456789' }]))
  values.BMS_Charge_Cycles.state = '12345'
  values.BMS_Discharge_Count.state = '3210'
  values.SchneiderTelemetry_Status.state = 'STALE:dc|acload,chargeState=UNKNOWN'
  const dcFields = Object.fromEntries([['battery.dc_voltage_cv', 5313], ['battery.dc_current_ca', -364]].map(([name, value]) =>
    [name, { status: 'valid', reason: 'ok', value, observedAt: initial - 1, validUntil: initial + 89999 }]))
  values.BMS_Runtime_Input_Evidence_JSON.state = JSON.stringify({ version: 1, basis: 'native_runtime_inputs_v1',
    streamEpoch: '123e4567-e89b-42d3-a456-426614174000', sequence: 1, recordedAt: initial - 1, fields: dcFields })
  const telemetry = prepareSolarNativeTelemetry(values, initial)
  const owner = createSolarDiagnosticHistory({ now: () => now, readTelemetry: () => ({ ...telemetry, validUntil: initial + 2000 }),
    reader: { async read(_item, range) {
      const start = Date.parse(range.starttime)
      return { ...range, acquiredAt: initial, rows: Array.from({ length: 5760 }, (_, index) => ({
        time: start + index * 15000, state: String(index + 0.123456789),
      })) }
    } } })
  try {
    await owner.readWithLease(input)
    await settled()
    const result = await owner.readWithLease(input)
    const payload = JSON.parse(result.wire)
    assert.equal(result.leaseMs, 2000)
    assert.equal(payload.data.state, 'ready')
    assert.equal(payload.data.telemetry.length, 11)
    assert.equal(payload.data.telemetry.find(card => card.title === 'PV Today').label, '123457 kWh')
    assert.equal(payload.data.cards.find(card => card.item === 'DCData_Voltage').measurement.label, '53.13 V')
    assert.equal(payload.data.telemetry.find(card => card.title === 'Cycle Count').label, '12345 chg · 3210 dis')
    assert.equal(payload.provenance.telemetry.sources.MPPT60_Native_EnergyFromPV_Today_Wh.observedAt, initial - 1)
    assert(Buffer.byteLength(result.wire) <= 32768)
    now += 2000
    const expired = JSON.parse((await owner.readWithLease(input)).wire)
    assert.deepEqual(expired.data.telemetry, [])
    assert.equal(expired.provenance.telemetry, null)
    assert.equal(expired.data.state, 'ready')
  } finally { owner.close() }
})
