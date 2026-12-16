import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { test } from 'node:test'
import { HOME_LIVE_ITEMS, createHomeLiveProducer, createHomeLiveSources, prepareHomeLive } from '../src/server/presentation/homeLive.js'

const now = Date.parse('2026-12-14T18:00:00Z')
const epoch = '123e4567-e89b-42d3-a456-426614174000'
const ac = 'Inverter_AC_Evidence_JSON', pv = 'Power_Evidence_JSON'
const field = item => item === ac ? 'inverter.ac_output_w' : 'pv.input_power_w'
const ttl = item => item === ac ? 30000 : 120000
function sample(item, watts, observedAt, change = {}) {
  return JSON.stringify({ version: 1, ...(item === ac ? { basis: 'inverter_output' } : {}),
    streamEpoch: epoch, sequence: 42, recordedAt: observedAt,
    fields: { [field(item)]: { status: 'valid', reason: 'ok', observedAt, watts,
      validUntil: observedAt + ttl(item), ...change } } })
}
const changeOnly = { MPPT60_PV_Power: '811 W', ConextGateway_ACPowerValue: '112 W' }
const readings = { ...changeOnly, [ac]: sample(ac, 378, now - 29500), [pv]: sample(pv, 978, now - 119000) }
const labels = ({ data: { power } }) => [power.solarLabel, power.loadLabel, power.netLabel]

test('Home watts and net use independently timed solar input and inverter AC output', () => {
  const result = prepareHomeLive(readings, now)
  assert.deepEqual(labels(result), ['978 W', '378 W', '+600 W'])
  assert.equal(result.nextEvaluationAt, now + 500)
  assert.match(result.data.power.accessibleLabel, /inverter AC output/)
  for (const [key, item] of [['solar', pv], ['load', ac]]) {
    const source = result.provenance.power[key]
    const point = JSON.parse(readings[item]).fields[field(item)]
    assert.deepEqual(source, { item, field: field(item), observedAt: point.observedAt, validUntil: point.validUntil,
      receiptSha256: createHash('sha256').update(readings[item]).digest('hex') })
  }
  const sources = createHomeLiveSources({ read: () => JSON.stringify(result) })
  const card = JSON.parse(sources.get('home-metrics').read())
  assert.deepEqual(card.provenance.power, result.provenance.power)
  assert.ok(!JSON.stringify(card).includes(epoch))
  assert.ok(!JSON.parse(sources.get('home-sparklines').read()).provenance.power)
})

test('A fresh wrapper, constant numeric Items or one fresh terminal never renew the other', () => {
  const expiredAc = prepareHomeLive(readings, now + 500)
  assert.deepEqual(labels(expiredAc), ['978 W', '—', '—'])
  assert.equal(expiredAc.provenance.power.load, null)
  assert.equal(expiredAc.nextEvaluationAt, now + 1000)
  assert.deepEqual(labels(prepareHomeLive(readings, now + 1000)), ['—', '—', '—'])
  assert.deepEqual(labels(prepareHomeLive(changeOnly, now)), ['—', '—', '—'])
  const updated = { ...readings, [ac]: sample(ac, 378, now) }
  assert.deepEqual(labels(prepareHomeLive(updated, now + 1000)), ['—', '378 W', '—'])
  assert.deepEqual(labels(prepareHomeLive({ ...updated, [pv]: sample(pv, 0, now) }, now)), ['0 W', '378 W', '−378 W'])
  assert.deepEqual(labels(prepareHomeLive({ ...updated, [pv]: sample(pv, 0, now), [ac]: sample(ac, 0, now) }, now)),
    ['0 W', '0 W', '+0 W'])
})

test('Unknown basis, invalid clock, missing evidence and a receipt barrier withhold instantaneous power', () => {
  for (const item of [pv, ac]) {
    for (const invalid of [undefined, 'NULL', '{', 'x'.repeat(4097), sample(item, 1, now + 1),
      sample(item, -1, now), sample(item, 12, now, { validUntil: now + 300000 }),
      sample(item, 8, now, { status: 'unavailable', reason: 'source_unavailable' })]) {
      const result = prepareHomeLive({ ...readings, [item]: invalid }, now)
      assert.deepEqual(labels(result), item === ac ? ['978 W', '—', '—'] : ['—', '378 W', '—'])
    }
  }
  assert.deepEqual(labels(prepareHomeLive({ ...readings, [ac]: readings[ac].replace('inverter_output', 'grid') }, now)),
    ['978 W', '—', '—'])
})

test('Home reads each evidence item once, expires the load without polling and releases its two timers', async () => {
  const calls = [], timers = new Map(), published = []
  let current = now
  const producer = createHomeLiveProducer({
    now: () => current,
    schedule(fn, delay) { timers.set(fn, current + delay); return fn },
    cancel(timer) { timers.delete(timer) },
    reader: { async read(name) { calls.push(name); return { state: readings[name] ?? 'NULL', acquiredAt: current } } },
    snapshots: { begin: () => 1, publishBatch: ([{ value }]) => published.push(value), unavailable: () => assert.fail('unavailable') },
  })
  producer.start()
  await producer.refresh()
  try {
    assert.equal(calls.filter(i => i === ac).length, 1)
    assert.equal(calls.filter(i => i === pv).length, 1)
    for (const name of Object.keys(changeOnly)) assert.ok(!HOME_LIVE_ITEMS.includes(name))
    assert.deepEqual(labels(published.at(-1)), ['978 W', '378 W', '+600 W'])
    assert.equal(Date.parse(published.at(-1).validUntil), now + 500)
    assert.equal(published.at(-1).data.overviewSolar.powerLabel, '978 W')
    assert.equal(published.at(-1).provenance.overviewSolar.power.observedAt, now - 119000)
    const before = calls.length
    current += 500
    const callback = [...timers].find(([, when]) => when === current)?.[0]
    assert.ok(callback)
    timers.delete(callback)
    callback()
    assert.deepEqual(labels(published.at(-1)), ['978 W', '—', '—'])
    assert.equal(calls.length, before)
  } finally {
    producer.close()
    assert.equal(timers.size, 0)
  }
})
