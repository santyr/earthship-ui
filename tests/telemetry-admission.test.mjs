import assert from 'node:assert/strict'
import { test } from 'node:test'
import { createOpenhabItemReader } from '../src/server/presentation/itemReader.js'
import { createTelemetryAlertReader, TELEMETRY_ALERT_ITEMS } from '../src/server/presentation/telemetryAlerts.js'

function occupiedReader(timeoutMs = 1000) {
  let release, active = 0, peak = 0
  const calls = []
  const reader = createOpenhabItemReader({ upstream: 'http://127.0.0.1', maxConcurrent: 1,
    timeoutMs, items: ['busy', 'other', 'Energy_Analytics_JSON', ...TELEMETRY_ALERT_ITEMS],
    async fetchImpl(url) {
      const name = url.pathname.split('/').at(-1)
      calls.push(name); active++; peak = Math.max(peak, active)
      if (name === 'busy') await new Promise(done => { release = done })
      active--
      return Response.json({ name, state: '1' })
    } })
  const busy = reader.read('busy')
  return { reader, calls, busy, release: () => release(), peak: () => peak }
}

test('one queued alarm read shares the next slot and ordinary reads remain bounded', async () => {
  const job = occupiedReader()
  const alerts = createTelemetryAlertReader({ itemReader: job.reader })
  const result = alerts.read()
  await new Promise(resolve => setImmediate(resolve))
  const shared = job.reader.read(TELEMETRY_ALERT_ITEMS[0])
  await assert.rejects(job.reader.read('other', { waitForCapacity: true }), /capacity/)
  await assert.rejects(job.reader.read('other'), /capacity/)
  assert.deepEqual(job.calls, ['busy'])
  job.release()
  await job.busy
  assert.equal((await shared).state, '1')
  assert.deepEqual(Object.keys((await result).acquisition), TELEMETRY_ALERT_ITEMS)
  assert.deepEqual(job.calls, ['busy', ...TELEMETRY_ALERT_ITEMS])
  assert.equal(job.peak(), 1)
  alerts.close(); job.reader.close()
})

for (const item of ['other', 'Energy_Analytics_JSON']) for (const stop of ['timeout', 'close']) test(item + ' queued read is released on ' + stop, async () => {
  const job = occupiedReader(40)
  const queued = job.reader.read(item, { waitForCapacity: true })
  if (stop === 'close') job.reader.close()
  await assert.rejects(queued, /capacity/)
  job.release()
  await job.busy.catch(() => {})
  assert.deepEqual(job.calls, ['busy'])
  if (stop === 'timeout') assert.equal((await job.reader.read(item)).state, '1')
  job.reader.close()
})

test('analytics waits behind alarm reads without taking the alarm slot', async () => {
  const job = occupiedReader()
  const analytics = job.reader.read('Energy_Analytics_JSON', { waitForCapacity: true })
  const duplicate = job.reader.read('Energy_Analytics_JSON')
  const alarm = job.reader.read(TELEMETRY_ALERT_ITEMS[0], { waitForCapacity: true })
  job.release()
  await Promise.all([job.busy, alarm, analytics, duplicate])
  assert.deepEqual(job.calls, ['busy', TELEMETRY_ALERT_ITEMS[0], 'Energy_Analytics_JSON'])
  assert.equal(job.peak(), 1)
  job.reader.close()
})

test('closing releases queued analytics and alarm reads together', async () => {
  const job = occupiedReader()
  const alarm = job.reader.read(TELEMETRY_ALERT_ITEMS[0], { waitForCapacity: true })
  const analytics = job.reader.read('Energy_Analytics_JSON', { waitForCapacity: true })
  job.reader.close()
  job.release()
  await Promise.all([assert.rejects(alarm, /capacity/), assert.rejects(analytics, /capacity/), job.busy.catch(() => {})])
  assert.deepEqual(job.calls, ['busy'])
})
