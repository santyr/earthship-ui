import assert from 'node:assert/strict'
import { test } from 'node:test'
import { createHash } from 'node:crypto'
import { createHomeLiveProducer } from '../src/server/presentation/homeLive.js'
import { createPresentationSnapshots } from '../src/server/presentation/snapshots.js'
import { createTelemetryAlertPresentation, createTelemetryAlertProducer } from '../src/server/presentation/telemetryAlerts.js'

const SOC = 'BMS_SOC_Evidence_JSON'
const start = Date.parse('2026-12-16T05:00:00Z')
function receipt(soc, recordedAt, observedAt = recordedAt) {
  return JSON.stringify({ version: 1, streamEpoch: '123e4567-e89b-42d3-a456-426614174000',
    observedAt, recordedAt, scaleObservedAt: observedAt, validUntil: observedAt + 120000,
    status: 'valid', reason: 'ok', soc })
}
const digest = value => createHash('sha256').update(value).digest('hex')

async function open(t, notify) {
  let at = start, serial = 0, reads = 0
  const timers = new Map()
  const opts = { now: () => at, schedule(fn, delay) { timers.set(++serial, { fn, due: at + delay }); return serial },
    cancel(id) { timers.delete(id) } }
  const snapshots = createPresentationSnapshots(opts)
  const original = receipt(80, at)
  const sample = (raw = original, time = start) => ({
    states: { [SOC]: raw, BMS_Comms_Status: 'OK', BMS_DevicePresent: '1' },
    acquisition: { [SOC]: time, BMS_Comms_Status: time, BMS_DevicePresent: time },
  })
  const independent = { read: async () => sample() }
  const alerts = createTelemetryAlertProducer({ ...opts, snapshots, reader: { read() { reads++; return independent.read() } } })
  const items = sample().states
  const home = createHomeLiveProducer({ ...opts, snapshots, onBatteryEvidence: notify ?? alerts.acceptBatteryEvidence,
    reader: { async read(name) { return { name, state: items[name] ?? 'NULL', acquiredAt: at } } } })
  const read = () => JSON.parse(snapshots.read('telemetry-alerts'))
  t.after(() => {
    home.close(); alerts.close()
    assert.equal(snapshots.statistics.subscribers, 0)
    snapshots.close()
    assert.equal(timers.size, 0)
  })
  await alerts.start()
  return { snapshots, alerts, home, independent, items, sample, read, original, reads: () => reads,
    clock(ms) { at = start + ms }, timers, now: opts.now }
}

test('a new measured 12% receipt reaches Home and the critical header in one refresh without another read', async t => {
  const s = await open(t)
  await s.home.start()
  const initial = s.read()
  s.clock(5000)
  const raw = receipt(12, start + 1000)
  s.items[SOC] = raw
  await s.home.refresh()
  const card = JSON.parse(s.snapshots.read('home-live')).data.battery
  assert.equal(card.value, 12)
  assert.equal(card.held, false)
  const view = s.read()
  assert.equal(view.data.full.winner?.id, 'battery-soc-critical')
  assert.equal(view.data.withoutFreshness.winner?.id, 'battery-soc-critical')
  assert.equal(view.provenance.socRecordedAt, start + 1000)
  assert.equal(view.provenance.socReceiptSha256, digest(raw))
  assert.deepEqual(view.provenance.acquisition, { ...initial.provenance.acquisition, [SOC]: start + 5000 })
  assert.equal(view.validUntil, initial.validUntil)
  assert.equal(view.revision, initial.revision + 1)
  s.clock(10000)
  await s.home.refresh()
  assert.deepEqual(s.read(), view)
  s.clock(15000)
  s.items[SOC] = receipt(40, start + 14000)
  await s.home.refresh()
  assert.equal(s.read().provenance.socRecordedAt, start + 14000)
  assert.notEqual(s.read().data.full.winner?.id, 'battery-soc-critical')
  assert.equal(s.reads(), 1)
})

test('Home never supplies a held value, failed device, or failed communication as an alarm receipt', async t => {
  const s = await open(t)
  await s.home.start()
  const before = s.read()
  for (const [ms, state, comms, device] of [
    [1000, receipt(12, start + 500), 'FAULT', '1'],
    [2000, receipt(11, start + 1200), 'OK', 'OFF'],
    [3000, 'NULL', 'OK', 'ON'],
  ]) {
    s.clock(ms)
    Object.assign(s.items, { [SOC]: state, BMS_Comms_Status: comms, BMS_DevicePresent: device })
    await s.home.refresh()
    assert.equal(JSON.parse(s.snapshots.read('home-live')).data.battery.held, true)
    assert.deepEqual(s.read(), before)
  }
})

test('reject older, conflicting, oversized, invalid, future and expired evidence and ignore late callbacks', async t => {
  const s = await open(t)
  s.clock(5000)
  const original = s.read()
  for (const [state, acquiredAt] of [
    [receipt(12, start - 1), s.now()], [receipt(12, start), s.now()],
    [receipt(12, start + 1000), start], [receipt(12, start + 3000), start + 2000],
    [receipt(12, start + 3000), s.now() + 1], [receipt(12, s.now() + 1), s.now()],
    [receipt(12, s.now(), s.now() - 120000), s.now()], [receipt(12, s.now()), NaN],
    ['{}', s.now()], ['X'.repeat(2049), s.now()], ['NULL', s.now()],
  ]) {
    s.alerts.acceptBatteryEvidence({ state, acquiredAt })
    assert.deepEqual(s.read(), original)
  }
  s.alerts.close()
  s.alerts.acceptBatteryEvidence({ state: receipt(10, s.now()), acquiredAt: s.now() })
  assert.deepEqual(s.read(), original)
})

test('overlapping old acquisition cannot regress a receipt, conceal a failed check or renew stale inputs', async t => {
  const s = await open(t)
  let finish
  s.clock(2000)
  s.independent.read = () => new Promise(resolve => { finish = resolve })
  const pending = s.alerts.refresh()
  await new Promise(resolve => setImmediate(resolve))
  s.clock(5000)
  s.alerts.acceptBatteryEvidence({ state: receipt(12, start + 4000), acquiredAt: s.now() })
  finish(s.sample(s.original, start + 2000))
  await pending
  assert.equal(s.read().data.full.winner?.id, 'battery-soc-critical')
  assert.equal(s.read().provenance.socRecordedAt, start + 4000)
  assert.equal(s.read().provenance.acquisition.BMS_Comms_Status, start + 2000)
  s.clock(8000)
  const missing = s.sample('NULL', s.now())
  delete missing.acquisition[SOC]
  s.independent.read = async () => missing
  await s.alerts.refresh()
  assert.equal(s.read().provenance.socRecordedAt, null)
  assert.ok(s.read().data.full.ordered.some(a => a.id === 'telemetry-stale:BMS_SOC'))
  s.clock(9000)
  s.alerts.acceptBatteryEvidence({ state: receipt(11, s.now()), acquiredAt: s.now() })
  assert.equal(s.read().provenance.socRecordedAt, null)
  s.clock(12000)
  s.independent.read = async () => s.sample(receipt(11, s.now()), s.now())
  await s.alerts.refresh()
  assert.equal(s.read().data.full.winner?.id, 'battery-soc-critical')
  assert.equal(s.reads(), 4)
})

test('an earlier source expiry remains binding through station reprojection and independent recovery', async t => {
  const s = await open(t)
  s.clock(5000)
  const short = receipt(10, start + 4000, start - 111000)
  s.alerts.acceptBatteryEvidence({ state: short, acquiredAt: s.now() })
  const station = ms => s.snapshots.publish('station-status', { data: { status: 'unavailable' },
    provenance: { reportPresent: false }, validUntil: new Date(start + ms).toISOString() })
  station(20000)
  assert.equal(s.read().provenance.socReceiptSha256, digest(short))
  assert.equal(Date.parse(s.read().validUntil), start + 9000)
  s.clock(9000)
  station(23000)
  const stale = s.read()
  assert.equal(stale.provenance.socRecordedAt, null)
  assert.ok(stale.data.full.ordered.some(a => a.id === 'telemetry-stale:BMS_SOC'))
  assert.notEqual(stale.data.full.winner?.id, 'battery-soc-critical')
  s.clock(15000)
  s.independent.read = async () => s.sample(receipt(75, s.now()), s.now())
  await s.alerts.refresh()
  assert.equal(s.read().provenance.socRecordedAt, s.now())
})

test('a forwarded SoC cannot override the independent health check or renew its transport lease', async t => {
  const s = await open(t)
  const fault = s.sample()
  fault.states.BMS_Comms_Status = 'FAULT'
  s.independent.read = async () => fault
  await s.alerts.refresh()
  s.clock(5000)
  s.items[SOC] = receipt(12, start + 3000)
  await s.home.start()
  const value = s.read()
  assert.equal(value.data.full.winner?.id, 'battery-comms-critical')
  assert.equal(value.data.full.ordered.some(a => a.id === 'battery-soc-critical'), false)
  assert.equal(Date.parse(value.validUntil), start + 30000)
  s.clock(30000)
  s.items[SOC] = receipt(11, start + 29000)
  await s.home.refresh()
  assert.equal(s.read().status, 'unavailable')
  s.clock(31000)
  s.independent.read = async () => s.sample(s.items[SOC], s.now())
  await s.alerts.refresh()
  assert.equal(s.read().data.full.winner?.id, 'battery-soc-critical')
})

test('independent readings still raise and clear the alarm if Home stops', async t => {
  const s = await open(t)
  await s.home.start()
  s.clock(5000)
  s.items[SOC] = receipt(13, start + 4000)
  await s.home.refresh()
  s.home.close()
  for (const [ms, soc] of [[15000, 12], [30000, 11], [45000, 12.1]]) {
    s.clock(ms)
    const raw = receipt(soc, s.now())
    s.independent.read = async () => s.sample(raw, s.now())
    await s.alerts.refresh()
    assert.equal(s.read().provenance.socReceiptSha256, digest(raw))
    assert.equal(s.read().data.full.winner?.id === 'battery-soc-critical', soc <= 12)
  }
})

test('a failed acquisition withdraws the alert projection until its own reader recovers', async t => {
  const s = await open(t)
  s.clock(5000)
  s.items[SOC] = receipt(12, start + 2000)
  await s.home.start()
  assert.equal(s.read().data.full.winner?.id, 'battery-soc-critical')
  s.clock(9000)
  s.independent.read = async () => { throw Error('read failed') }
  await s.alerts.refresh()
  const before = s.read()
  assert.equal(before.status, 'unavailable')
  s.clock(10000)
  s.items[SOC] = receipt(51, start + 9500)
  await s.home.refresh()
  assert.deepEqual(s.read(), before)
  s.clock(14000)
  const raw = receipt(11, s.now())
  s.independent.read = async () => s.sample(raw, s.now())
  await s.alerts.refresh()
  assert.equal(s.read().data.full.winner?.id, 'battery-soc-critical')
  assert.equal(s.read().provenance.socReceiptSha256, digest(raw))
})

test('an optional listener failure cannot withdraw or duplicate the Home display', async t => {
  let calls = 0
  const s = await open(t, () => { calls++; throw Error('listener failed') })
  await s.home.start()
  assert.equal(calls, 1)
  const before = JSON.parse(s.snapshots.read('home-live'))
  assert.equal(before.data.battery.value, 80)
  s.clock(5000)
  s.items[SOC] = receipt(12, start + 1000)
  await s.home.refresh()
  assert.equal(calls, 2)
  const card = JSON.parse(s.snapshots.read('home-live'))
  assert.equal(card.status, 'available')
  assert.equal(card.data.battery.value, 12)
  assert.equal(card.revision, before.revision + 1)
  assert.equal(s.reads(), 1)
})

test('Home reprojects a display boundary synchronously, with original clocks, and expires in silence', async t => {
  let offers = 0
  const s = await open(t, () => { offers++ })
  const observed = []
  const stop = s.snapshots.subscribe('home-live', raw => observed.push(JSON.parse(raw)))
  try {
    await s.home.start()
    const card = observed.at(-1)
    assert.equal(card.status, 'available')
    const firstUpdate = Date.parse(card.validUntil) - start
    assert.ok(firstUpdate > 0 && firstUpdate <= 5000)
    // The shared deadline can run before the producer's timer.
    s.clock(firstUpdate)
    const next = JSON.parse(s.snapshots.read('home-live'))
    assert.equal(next.status, 'available')
    assert.equal(next.revision, card.revision + 1)
    assert.ok(Date.parse(next.validUntil) > s.now())
    assert.ok(Date.parse(next.validUntil) <= start + 15000)
    assert.deepEqual(next.provenance.acquisition, card.provenance.acquisition)
    assert.equal(next.data.battery.provenance.receiptRecordedAt, start)
    assert.equal(next.data.battery.provenance.receiptValidUntil, start + 120000)
    assert.deepEqual(observed.map(x => x.status), ['unavailable', 'available', 'available'])
    s.clock(15000)
    assert.equal(JSON.parse(s.snapshots.read('home-live')).status, 'unavailable')
    assert.equal(offers, 1)
    assert.equal(s.reads(), 1)
    s.clock(18000)
    s.items[SOC] = receipt(57, s.now())
    await s.home.refresh()
    assert.equal(observed.at(-1).data.battery.value, 57)
    assert.equal(offers, 2)
    s.home.close()
    const deregister = s.snapshots.refreshOnExpiry(['home-live'], () => {})
    deregister()
  } finally { stop() }
})

test('a real battery expiry marks the card held without refreshing the alarm or blanking unrelated data', async t => {
  let offers = 0
  const s = await open(t, () => { offers++ })
  s.items[SOC] = receipt(12, start, start - 118000)
  await s.home.start()
  const first = JSON.parse(s.snapshots.read('home-live'))
  assert.equal(first.data.battery.held, false)
  assert.equal(Date.parse(first.validUntil), start + 2000)
  s.clock(2000)
  const expired = JSON.parse(s.snapshots.read('home-live'))
  assert.equal(expired.status, 'available')
  assert.equal(expired.data.battery.held, true)
  assert.equal(expired.data.battery.provenance.receiptRecordedAt, null)
  assert.equal(expired.data.battery.provenance.retainedValidUntil, start + 2000)
  assert.equal(expired.data.battery.provenance.retainedRecordedAt, start)
  assert.equal(offers, 1)
  assert.deepEqual(expired.provenance.acquisition, first.provenance.acquisition)
})

function crossHomeDeadline(s, deltas) {
  const events = []
  function jump(name, value) {
    if (name !== 'home-live') return
    const delta = deltas[events.length]
    events.push({ deadline: Date.parse(value.validUntil), at: s.now() })
    if (typeof delta === 'number') s.clock(Date.parse(value.validUntil) - start + delta)
  }
  const { publish, publishBatch } = s.snapshots
  s.snapshots.publish = (name, value, generation) => {
    jump(name, value)
    return publish(name, value, generation)
  }
  s.snapshots.publishBatch = (batch, options) => {
    for (const { name, value } of batch) jump(name, value)
    return publishBatch(batch, options)
  }
  return events
}

test('a display boundary crossed while preparing Home retries once before publishing', async t => {
  let offers = 0
  const s = await open(t, () => { offers++ })
  const seen = []
  const stop = s.snapshots.subscribe('home-live', wire => seen.push(JSON.parse(wire)))
  try {
    const events = crossHomeDeadline(s, [2])
    await s.home.start()
    assert.equal(events.length, 2)
    assert.equal(events[1].at, events[0].deadline + 2)
    assert.deepEqual(seen.map(r => r.status), ['unavailable', 'available'])
    const last = seen.at(-1)
    assert.equal(last.data.battery.value, 80)
    assert.equal(last.data.battery.held, false)
    assert.equal(last.data.battery.provenance.receiptRecordedAt, start)
    assert.equal(Date.parse(last.provenance.acquisition[SOC]), start)
    assert.ok(Date.parse(last.validUntil) > s.now())
    assert.equal(offers, 1)
    assert.equal(s.reads(), 1)
    assert.equal(s.home.statistics.timers, 2)
  } finally { stop() }
})

test('a charge deadline crossed in preparation cannot renew the reading or reach the critical banner', async t => {
  let offers = 0
  const s = await open(t, () => { offers++ })
  await s.home.start()
  const seen = []
  const stop = s.snapshots.subscribe('home-live', wire => seen.push(JSON.parse(wire)))
  try {
    s.clock(1000)
    s.items[SOC] = receipt(12, s.now(), start - 118000)
    const events = crossHomeDeadline(s, [0])
    await s.home.refresh()
    assert.equal(events.length, 2)
    assert.equal(events[0].deadline, start + 2000)
    assert.deepEqual(seen.map(r => r.status), ['available', 'available'])
    const battery = seen.at(-1).data.battery
    assert.equal(battery.held, true)
    assert.equal(battery.provenance.receiptRecordedAt, null)
    assert.equal(battery.provenance.retainedValidUntil, start + 2000)
    assert.equal(offers, 1)
    assert.equal(s.reads(), 1)
  } finally { stop() }
})

test('one retry cannot extend a lost acquisition or keep the client current after silence', async t => {
  let offers = 0
  const s = await open(t, () => { offers++ })
  await s.home.start()
  const events = crossHomeDeadline(s, [16000])
  await s.home.refresh()
  assert.equal(JSON.parse(s.snapshots.read('home-live')).status, 'unavailable')
  assert.equal(events.length, 1)
  assert.equal(offers, 1)
  assert.equal(s.home.statistics.timers, 1)
  assert.equal(s.home.readSolarBattery(), null)
})

test('crossing two deadlines in succession is bounded and withdraws until re-evaluation', async t => {
  let offers = 0
  const s = await open(t, () => { offers++ })
  await s.home.start()
  const events = crossHomeDeadline(s, [1, 1])
  await s.home.refresh()
  assert.equal(events.length, 2)
  assert.equal(offers, 1)
  assert.equal(JSON.parse(s.snapshots.read('home-live')).status, 'unavailable')
  assert.equal(s.home.statistics.timers, 2)
  await s.home.refresh()
  assert.equal(JSON.parse(s.snapshots.read('home-live')).status, 'available')
  assert.equal(offers, 2)
})

test('Home also retries a deadline crossed after entering the publisher, without emitting an expired wire', async t => {
  const s = await open(t)
  const seen = []
  const stop = s.snapshots.subscribe('home-live', wire => seen.push(JSON.parse(wire)))
  const { publishBatch } = s.snapshots
  let attempts = 0
  s.snapshots.publishBatch = (batch, options) => {
    const change = batch.find(row => row.name === 'home-live')
    if (change && ++attempts === 1) {
      const { data, validUntil } = change.value
      change.value.data = { toJSON() { s.clock(Date.parse(validUntil) - start); return data } }
    }
    return publishBatch(batch, options)
  }
  try {
    await s.home.start()
    assert.equal(attempts, 2)
    assert.deepEqual(seen.map(r => r.status), ['unavailable', 'available'])
    assert.ok(Date.parse(seen.at(-1).validUntil) > s.now())
    assert.equal(seen.at(-1).data.battery.provenance.receiptRecordedAt, start)
    assert.equal(s.reads(), 1)
  } finally { stop() }
})

test('a subscriber closing Home during the retried delivery cannot leave timers or offer another receipt', async t => {
  let offers = 0
  const s = await open(t, () => { offers++ })
  const events = crossHomeDeadline(s, [0])
  const stop = s.snapshots.subscribe('home-live', wire => {
    if (JSON.parse(wire).status === 'available') s.home.close()
  })
  try {
    await s.home.start()
    assert.equal(events.length, 2)
    assert.equal(offers, 0)
    assert.equal(s.home.statistics.running, false)
    assert.equal(s.home.statistics.timers, 0)
    assert.equal(s.home.readSolarBattery(), null)
  } finally { stop() }
})

// Distinct readings can become due a few milliseconds apart. Use their
// real validation paths and move only the controlled publication clock.
function closePowerDeadlines(s, inverterMs, solarMs) {
  const fields = [
    ['Inverter_AC_Evidence_JSON', 'inverter.ac_output_w', 30000, inverterMs, 415],
    ['Power_Evidence_JSON', 'pv.input_power_w', 120000, solarMs, 920],
  ]
  for (const [item, field, ttl, offset, watts] of fields) {
    const validUntil = s.now() + offset, observedAt = validUntil - ttl
    s.items[item] = JSON.stringify({ version: 1, streamEpoch: '123e4567-e89b-42d3-a456-426614174000',
      ...(ttl === 30000 ? { basis: 'inverter_output' } : {}), sequence: 3, recordedAt: observedAt,
      fields: { [field]: { status: 'valid', reason: 'ok', observedAt, validUntil, watts } } })
  }
}

test('nearby power deadlines preserve a fresh measured alarm and never expose expired watts', async t => {
  const offers = []
  let s
  s = await open(t, candidate => { offers.push(candidate); s.alerts.acceptBatteryEvidence(candidate) })
  await s.home.start()
  const seen = []
  const stop = s.snapshots.subscribe('home-live', wire => seen.push(JSON.parse(wire)))
  try {
    s.clock(1000)
    const raw = receipt(12, s.now())
    s.items[SOC] = raw
    closePowerDeadlines(s, 2, 9)
    const events = crossHomeDeadline(s, [3, 5])
    await s.home.refresh()
    assert.deepEqual(events.map(x => x.deadline - start), [1002, 1009, 6014])
    assert.deepEqual(seen.map(x => x.status), ['available', 'available'])
    const last = seen.at(-1)
    assert.equal(last.data.battery.value, 12)
    assert.equal(last.data.battery.held, false)
    assert.equal(last.data.battery.provenance.receiptRecordedAt, start + 1000)
    assert.deepEqual(last.provenance.power, { solar: null, load: null })
    assert.equal(Date.parse(last.provenance.acquisition[SOC]), start + 1000)
    assert.equal(offers.length, 2)
    assert.equal(offers[1].state, raw)
    assert.equal(s.read().data.full.winner?.id, 'battery-soc-critical')
    assert.equal(s.reads(), 1)
  } finally { stop() }
})

test('a second short crossing can expire charge without offering it as a fresh alarm', async t => {
  const offers = []
  const s = await open(t, value => offers.push(value))
  await s.home.start()
  s.clock(500)
  const at = s.now()
  s.items[SOC] = receipt(12, at, at - 120000 + 7)
  closePowerDeadlines(s, 1, 2300)
  const events = crossHomeDeadline(s, [2, 0])
  await s.home.refresh()
  const snapshot = JSON.parse(s.snapshots.read('home-live'))
  assert.deepEqual(events.map(e => e.deadline - at), [1, 7, 2300])
  assert.equal(snapshot.status, 'available')
  assert.equal(snapshot.data.battery.held, true)
  assert.equal(snapshot.data.battery.provenance.receiptRecordedAt, null)
  assert.equal(snapshot.data.battery.provenance.retainedValidUntil, at + 7)
  assert.equal(snapshot.provenance.power.load, null)
  assert.equal(snapshot.data.power.solarLabel, '920 W')
  assert.equal(offers.length, 1)
  assert.equal(s.reads(), 1)
})

test('a cluster cannot keep retrying after a third missed deadline', async t => {
  const s = await open(t)
  await s.home.start()
  s.clock(1000)
  s.items[SOC] = receipt(44, s.now(), s.now() - 120000 + 12)
  closePowerDeadlines(s, 1, 6)
  const crossings = crossHomeDeadline(s, [0, 0, 0])
  await s.home.refresh()
  assert.deepEqual(crossings.map(e => e.deadline - start), [1001, 1006, 1012])
  const last = JSON.parse(s.snapshots.read('home-live'))
  assert.equal(last.status, 'unavailable')
  assert.equal(last.reason, 'source-expired')
  assert.equal(s.home.readSolarBattery(), null)
  assert.equal(s.home.statistics.timers, 2)
  assert.equal(s.reads(), 1)
  await s.home.refresh()
  assert.equal(JSON.parse(s.snapshots.read('home-live')).status, 'available')
})

test('when preparation stalls between short expiries it yields to the next scheduled evaluation', async t => {
  const s = await open(t)
  await s.home.start()
  s.clock(1000)
  closePowerDeadlines(s, 1, 8)
  const crossings = crossHomeDeadline(s, [1, 100])
  await s.home.refresh()
  assert.equal(crossings.length, 2)
  assert.equal(JSON.parse(s.snapshots.read('home-live')).status, 'unavailable')
  assert.equal(s.home.readSolarBattery(), null)
  assert.equal(s.home.statistics.timers, 2)
})

test('synchronous teardown on publication of a recovered view leaves no timer or new receipt', async t => {
  const offers = []
  const s = await open(t, candidate => offers.push(candidate))
  await s.home.start()
  const stop = s.snapshots.subscribe('home-live', wire => {
    const snapshot = JSON.parse(wire)
    if (snapshot.status === 'available' && snapshot.data.battery.value === 50) s.home.close()
  })
  try {
    s.clock(1000)
    s.items[SOC] = receipt(50, s.now())
    closePowerDeadlines(s, 3, 9)
    const events = crossHomeDeadline(s, [1, 1])
    await s.home.refresh()
    assert.equal(events.length, 3)
    assert.equal(s.home.statistics.running, false)
    assert.equal(s.home.statistics.timers, 0)
    assert.equal(s.home.readSolarBattery(), null)
    assert.equal(offers.length, 1)
  } finally { stop() }
})

for (const elapsed of [32, 33]) {
  test(`Home bounds adjacent retries by total elapsed time at ${elapsed} ms`, async t => {
    const s = await open(t)
    await s.home.start()
    s.clock(1000)
    closePowerDeadlines(s, 1, 17)
    const events = crossHomeDeadline(s, [13, elapsed - 17])
    await s.home.refresh()
    const result = JSON.parse(s.snapshots.read('home-live'))
    assert.equal(events.length, elapsed === 32 ? 3 : 2)
    assert.equal(result.status, elapsed === 32 ? 'available' : 'unavailable')
    assert.equal(s.home.statistics.timers, 2)
    assert.equal(s.reads(), 1)
    if (elapsed > 32) {
      const dueAt = s.now() + 250
      const entry = [...s.timers].find(([, timer]) => timer.due === dueAt)
      assert.ok(entry)
      s.clock(dueAt - start)
      s.timers.delete(entry[0])
      entry[1].fn()
      const retry = JSON.parse(s.snapshots.read('home-live'))
      assert.equal(retry.status, 'available')
      assert.deepEqual(retry.provenance.power, { solar: null, load: null })
      assert.equal(Date.parse(retry.provenance.acquisition[SOC]), start + 1000)
      assert.equal(s.home.statistics.timers, 2)
      assert.equal(s.reads(), 1)
    }
  })
}

test('a second expiry during serialization also rechecks every power source', async t => {
  const s = await open(t)
  await s.home.start()
  const seen = []
  const stop = s.snapshots.subscribe('home-live', wire => seen.push(JSON.parse(wire)))
  const { publishBatch } = s.snapshots
  let count = 0
  s.snapshots.publishBatch = (batch, options) => {
    const change = batch.find(row => row.name === 'home-live')
    if (change && ++count <= 2) {
      const { data, validUntil } = change.value
      change.value.data = { toJSON() { s.clock(Date.parse(validUntil) - start); return data } }
    }
    return publishBatch(batch, options)
  }
  try {
    s.clock(1000)
    closePowerDeadlines(s, 1, 8)
    await s.home.refresh()
    assert.equal(count, 3)
    assert.deepEqual(seen.map(x => x.status), ['available', 'available'])
    assert.deepEqual(seen.at(-1).provenance.power, { solar: null, load: null })
    assert.ok(Date.parse(seen.at(-1).validUntil) > s.now())
    assert.equal(s.home.statistics.timers, 2)
  } finally { stop() }
})

const outdoor = 'AmbientWeatherWS2902A_WeatherDataWs2902a_Temperature'
const indoor = 'AmbientWeatherWS2902A_IndoorSensor_Temperature'

function temperatureFixture() {
  let station = { scope: 'station-status', status: 'available',
    validUntil: new Date(start + 8000).toISOString(),
    provenance: { reportPresent: true, reportSha256: 'a'.repeat(64) },
    data: { status: 'fresh', station: { mode: 'v2', current: { [outdoor]: 18.5, [indoor]: 63 } } } }
  const states = { [outdoor]: '25 °F', [indoor]: '55 °F', BMS_Comms_Status: 'OK',
    BMS_DevicePresent: '1', [SOC]: receipt(80, start) }
  const evidence = Object.fromEntries([outdoor, indoor].map(k =>
    [k, { available: true, lastKnown: start, state: states[k] }]))
  const acquisition = Object.fromEntries(Object.keys(states).map(k => [k, start]))
  const project = createTelemetryAlertPresentation({ stationSnapshot: () => station })
  return { station, evidence, present: (nowMs = start) => project({ states, evidence, acquisition }, { nowMs }) }
}

test('the difference uses both temperatures from one validated station snapshot', () => {
  const { station, evidence, present } = temperatureFixture()
  assert.equal(present().data.temperatureDifference.label, '44.5 °F inside minus outside')
  evidence[indoor].available = false
  station.data.status = 'partial'
  station.data.station.current[indoor] = 61
  assert.equal(present().data.temperatureDifference.label, '42.5 °F inside minus outside')
  assert.equal(present().validUntil, station.validUntil)
  assert.equal(present(start + 8000).data.temperatureDifference.label, 'Unavailable')
})

test('a fresh legacy Item cannot hide a missing station temperature or delay recovery', () => {
  const { station, present } = temperatureFixture()
  station.data.station.current[indoor] = null
  const lost = present()
  assert.equal(lost.data.temperatureDifference.label, 'Unavailable')
  assert.deepEqual(lost.data.full.ordered.map(a => a.id), ['telemetry-stale:' + indoor])
  station.data.station.current[indoor] = 62
  assert.deepEqual(present().data.full.ordered, [])
  assert.equal(present().data.temperatureDifference.label, '43.5 °F inside minus outside')
})

test('only an explicitly absent report permits the paired legacy temperatures', () => {
  const { station, present } = temperatureFixture()
  station.data.station.mode = 'legacy'
  assert.equal(present().data.temperatureDifference.label, 'Unavailable')
  station.provenance.reportPresent = false
  assert.equal(present().data.temperatureDifference.label, '30.0 °F inside minus outside')
  station.status = 'unavailable'
  assert.equal(present().data.temperatureDifference.label, 'Unavailable')
})
