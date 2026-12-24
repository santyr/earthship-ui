import { execFile } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import test from 'node:test'
import assert from 'node:assert/strict'
import { createReaderCounts } from '../src/server/readerCounts.js'
import { review } from '../scripts/review-reader-counts.mjs'

function row(id, time, count, final = false) {
  let record
  const reader = createReaderCounts({ emit: v => { record = v } })
  reader.close()
  record.final = final
  record.elapsedMs = time
  record.totals.energy.other = count
  return { _SYSTEMD_USER_UNIT: 'earthship-ui.service', _SYSTEMD_INVOCATION_ID: id.repeat(32),
    _PID: '123', _BOOT_ID: 'f'.repeat(32), __REALTIME_TIMESTAMP: String(1700000000000000 + time * 1000),
    __MONOTONIC_TIMESTAMP: String(time * 1000), MESSAGE: JSON.stringify(record), unrelated: 'private' }
}
test('cumulative counts are counted once across restarts, with first snapshots separated', () => {
  const r = review([row('a', 60000, 2), row('a', 3660000, 5), row('a', 3670000, 6, true),
    row('b', 60000, 1, true), row('c', 7260000, 3)])
  assert.equal(r.invocations.length, 3)
  assert.equal(r.observedMs, 3610000)
  assert.equal(r.latestTotals.energy.other, 10)
  assert.equal(r.betweenSnapshots.energy.other, 4)
  assert.equal(r.invocations[0].samples, 3)
  assert.deepEqual(r.invocations.map(i => i.final), [true,true,false])
  assert.equal(r.invocations[2].firstElapsedMs, 7260000)
  assert.doesNotMatch(JSON.stringify(r), /private/)
})
test('journal evidence cannot silently reset or change owners', () => {
  const a = row('a', 1, 2), b = row('a', 2, 3)
  for (const pair of [[a,row('a',2,1)], [b,a], [row('a',1,2,true),b], [a,{...b,_PID:'124'}],
    [a,{...b,_BOOT_ID:'0'.repeat(32)}], [a,{...b,__MONOTONIC_TIMESTAMP:'1'}]]) assert.throws(() => review(pair))
})
test('incomplete, malformed, overflow and foreign evidence is refused', () => {
  const a = row('a',1,0)
  for (const entries of [[],[{...a, MESSAGE:'bad'}],[{...a, _SYSTEMD_USER_UNIT:'foreign'}],
    [row('a',1,-1)],[row('a',1,0.5)],[row('a',1,Number.MAX_SAFE_INTEGER),row('b',1,1)]]) {
    assert.throws(() => review(entries))
  }
  const msg = JSON.parse(a.MESSAGE)
  delete msg.totals.profiled
  assert.throws(() => review([{...a,MESSAGE:JSON.stringify(msg)}]))
})

test('filtered journal input spans chunks and fails closed on damaged or oversized lines', async () => {
  const script = fileURLToPath(new URL('../scripts/review-reader-counts.mjs', import.meta.url))
  const run = input => new Promise(resolve => {
    const child = execFile(process.execPath, [script], { timeout: 3000 }, (error, stdout, stderr) => {
      resolve({ status: error ? error.code : 0, stdout, stderr })
    })
    child.stdin.end(input)
  })
  const input = Array.from({ length: 32 }, (_, i) => JSON.stringify(row('a', i, i))).join('\n')
  assert.ok(input.length > 16384)
  const good = await run(input)
  assert.equal(good.status, 0)
  assert.equal(JSON.parse(good.stdout).betweenSnapshots.energy.other, 31)
  for (const bad of [input + '\nprivate', ' '.repeat(16385) + input]) {
    const result = await run(bad)
    assert.equal(result.status, 1)
    assert.equal(result.stdout, '')
    assert.doesNotMatch(result.stderr, /private/)
  }
})

test('earlier journals never imply zero requests to unmeasured routes', () => {
  const legacy = (time) => {
    const entry = row('a', time, 1)
    const msg = JSON.parse(entry.MESSAGE)
    msg.event = 'earthship_reader_counts_v1'
    for (const key of ['adviceFeedback','adviceState','batteryPerformance','capturedPvPerformance','chronological',
      'weatherCapabilities','weatherMarginals','weatherRainShadow','weatherSensitivity']) delete msg.totals[key]
    return { ...entry, MESSAGE: JSON.stringify(msg) }
  }
  const old = [legacy(1),legacy(5)]
  const prior = review(old)
  assert.equal(prior.latestTotals.weatherSensitivity, undefined)
  const combined = review([...old,row('b',1,1),row('b',3,2)])
  assert.equal(combined.observedMs, 6)
  assert.equal(combined.supplementalObservedMs, 2)
  assert.equal(combined.latestTotals.weatherSensitivity.other, 0)
  assert.equal(combined.latestTotals.energy.other, 3)
  assert.throws(() => review([...old,row('a',6,2)]))
})

test('v2 journals leave feedback and operator state GET coverage unknown', () => {
  const prior = [1, 5].map(time => {
    const r = row('a', time, 1)
    const msg = JSON.parse(r.MESSAGE)
    msg.event = 'earthship_reader_counts_v2'
    delete msg.totals.adviceFeedback
    delete msg.totals.adviceState
    return { ...r, MESSAGE: JSON.stringify(msg) }
  })
  assert.equal(review(prior).latestTotals.adviceFeedback, undefined)
  const next = row('b', 9, 1)
  const msg = JSON.parse(next.MESSAGE)
  msg.totals.adviceState.other = 4
  next.MESSAGE = JSON.stringify(msg)
  const result = review([...prior, row('b', 2, 1), next])
  assert.equal(result.adviceJournalObservedMs, 7)
  assert.equal(result.supplementalObservedMs, 11)
  assert.equal(result.betweenSnapshots.adviceState.other, 4)
  assert.throws(() => review([...prior, row('a', 6, 1)]))
})
