import { readFileSync } from 'node:fs'
import test from 'node:test'
import assert from 'node:assert/strict'
import { createReaderCounts } from '../src/server/readerCounts.js'

function fixture() {
  const reports = []
  const pending = new Set()
  let now = 0
  function schedule(fn, delay) {
    const timer = { delay, unref() { pending.add(timer) }, fire() { pending.delete(timer); now += delay; fn() } }
    return timer
  }
  const counts = createReaderCounts({
    emit: event => reports.push(event), schedule, cancel: timer => pending.delete(timer), now: () => now,
  })
  function read(url, remoteAddress, method = 'GET') {
    counts.observe({ url, method, socket: { remoteAddress }, headers: { 'x-forwarded-for': 'private' } })
  }
  return { counts, read, pending, reports, tick: () => [...pending][0].fire() }
}

test('fixed report keys distinguish transport peers without logging request data', () => {
  const { read, tick, reports, counts } = fixture()
  const route = '/api/household-energy-observation'
  for (const address of ['127.0.0.1', '::1', '::ffff:127.0.0.2']) read(route, address)
  read('/api/../api/household-energy-observation?secret=private', '192.0.2.1')
  read(route, undefined)
  read(route, '127.0.0.1', 'POST')
  read('/api/household-energy-observation-extra', '127.0.0.1')
  read('/api/presentation/v1/private', '192.0.2.1')
  read('/api/household-advice', '192.0.2.1')
  for (let i = 0; i < 1000; i++) read('/rest/items/private' + i, '192.0.2.1')
  assert.equal(reports.length, 0)
  tick()
  const first = reports[0]
  assert.deepEqual(first.totals.energy, { loopback: 3, other: 1, unknown: 1 })
  assert.equal(first.totals.advice.other, 1)
  assert.equal(first.totals.presentation.other, 1)
  assert.doesNotMatch(JSON.stringify(first), /private|secret|192\.0|127\.0|ffff/)
  assert.ok(JSON.stringify(first).length < 4096)
  counts.close()
})

test('cumulative snapshots include idle time, detach on close and do not mutate prior outputs', () => {
  const { read, tick, reports, pending, counts } = fixture()
  assert.equal(pending.size, 1)
  tick()
  assert.equal(reports[0].elapsedMs, 60000)
  read('/api/daily-pv-potential', '::1')
  tick()
  assert.equal(reports[0].totals.dailyPv.loopback, 0)
  assert.equal(reports[1].elapsedMs, 3660000)
  assert.equal(reports[1].totals.dailyPv.loopback, 1)
  counts.close()
  counts.close()
  assert.equal(reports.length, 3)
  assert.equal(reports[2].totals.dailyPv.loopback, 1)
  assert.equal(pending.size, 0)
})

test('each observation route is counted separately, including supplemental weather and scoring', () => {
  const source = readFileSync(new URL('../src/lib/household/observationServer.js', import.meta.url), 'utf8')
  const routes = [...source.matchAll(/['"](\/api\/[a-z-]+)['"]\s*:\s*\[/g)].map(match => match[1])
  assert.equal(routes.length, 18)
  const { read, tick, reports, counts } = fixture()
  for (const route of routes) read(route, '::1')
  tick()
  const rows = Object.values(reports[0].totals)
  assert.equal(rows.filter(r => r.loopback === 1).length, routes.length)
  assert.equal(reports[0].event, 'earthship_reader_counts_v3')
  assert.ok(JSON.stringify(reports[0]).length < 4096)
  counts.close()
})

test('every advice GET has a distinct counter and writes stay out of reader totals', () => {
  const source = readFileSync(new URL('../src/lib/household/adviceServer.js', import.meta.url), 'utf8')
  const paths = [...new Set(source.match(/\/api\/household-[a-z/-]+/g))]
    .filter(path => !path.includes('-interactions/'))
  assert.equal(paths.length, 7)
  const { read, tick, reports, counts } = fixture()
  for (const path of paths) {
    read(path + '?private', '::1')
    read(path, '::1', 'POST')
  }
  tick()
  const totals = reports[0].totals
  assert.equal(Object.values(totals).filter(x => x.loopback === 1).length, paths.length)
  assert.equal(totals.adviceFeedback.loopback, 1)
  assert.equal(totals.adviceState.loopback, 1)
  counts.close()
})
