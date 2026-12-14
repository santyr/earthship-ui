import assert from 'node:assert/strict'
import { test } from 'node:test'
import { EventEmitter, once } from 'node:events'
import { mkdtemp, readFile, rename, rm, writeFile } from 'node:fs/promises'
import { join } from 'node:path'
import { tmpdir } from 'node:os'
import { createSharedStateReader } from '../src/server/presentation/sharedStateReader.js'
import { createForecastInputsReader } from '../src/server/presentation/forecastInputsReader.js'
import { createForecastProducer } from '../src/server/presentation/forecastProducer.js'

test('atomic pointer replacement invalidates the short cache across successive inodes', { timeout: 4000 }, async t => {
  const dir = await mkdtemp(join(tmpdir(), 'pointer-'))
  const path = join(dir, 'current.json')
  await writeFile(path, 'one')
  const reader = createSharedStateReader({ path, now: () => 0,
    read: async (file, at, accept) => accept(await readFile(file, 'utf8')), validate: v => v })
  t.after(async () => { reader.close(); await rm(dir, { recursive: true, force: true }) })
  const events = new EventEmitter()
  const stop = reader.onChange(() => events.emit('changed'))
  assert.equal(await reader.read(), 'one')
  for (const next of ['two', 'three']) {
    await writeFile(join(dir, 'pending'), next)
    const observed = once(events, 'changed')
    await rename(join(dir, 'pending'), path)
    await observed
    assert.equal(await reader.read(), next)
  }
  stop()
  stop()
})

test('shared notification discards racing projection, coalesces bursts and survives watch failure', async () => {
  let at = 10000, reads = 0, changed, release, closes = 0
  const watcher = new EventEmitter()
  watcher.close = () => { closes++ }
  const coreReader = createSharedStateReader({ path: '/fixture/current.json', now: () => at,
    watch: (dir, options, listener) => { assert.equal(dir, '/fixture'); changed = listener; return watcher },
    read: async (path, stamp, accept) => {
      const value = ++reads
      if (value === 2) await new Promise(resolve => { release = resolve })
      await accept(value)
    }, validate: v => v })
  const reader = createForecastInputsReader({ coreReader, supplementReader: { read() { return {} }, close() {} } })
  const scheduled = new Map(), batches = []
  const producer = createForecastProducer({ reader, now: () => at,
    snapshots: { begin() { return 1 }, refreshOnExpiry() { return () => {} },
      publishBatch(rows) { batches.push(rows.map(row => row.value.data.value)) } },
    schedule(fn, delay) { scheduled.set(fn, delay); return fn }, cancel(fn) { scheduled.delete(fn) },
    projectPresentation({ core }) { return { validUntil: new Date(at + 15000).toISOString(), data: { value: core }, hourlyData: { value: core } } },
  })
  function tick(expected) {
    assert.equal(scheduled.size, 1)
    const [[fn, ms]] = scheduled
    assert.equal(ms, expected)
    scheduled.delete(fn); at += ms; fn()
  }
  await producer.start()
  changed('change', 'unrelated.json')
  assert.deepEqual([...scheduled.values()], [15000])
  at += 6000
  for (let i = 0; i < 100; i++) changed('rename', 'current.json')
  tick(100)
  await new Promise(resolve => setImmediate(resolve))
  assert.equal(reads, 2)
  changed('rename', 'current.json')
  release()
  await new Promise(resolve => setImmediate(resolve))
  assert.deepEqual(batches, [[1, 1]])
  assert.equal(coreReader.statistics.cached, false)
  tick(5000)
  await new Promise(resolve => setImmediate(resolve))
  assert.deepEqual(batches, [[1, 1], [3, 3]])
  watcher.emit('error', Error('lost'))
  tick(15000)
  await new Promise(resolve => setImmediate(resolve))
  assert.equal(reads, 4)
  producer.close(); reader.close()
  changed('rename', 'current.json')
  assert.equal(closes, 1)
  assert.equal(scheduled.size, 0)
})

test('a read requested after replacement never joins a superseded acquisition', async () => {
  let changed, release, reads = 0, active = 0
  const events = new EventEmitter()
  events.close = () => {}
  const reader = createSharedStateReader({
    path: '/data/current.json',
    watch(dir, options, listener) { changed = listener; return events },
    read: async (path, at, accept) => {
      assert.equal(++active, 1)
      if (++reads === 1) await new Promise(resolve => { release = resolve })
      await accept(reads)
      active--
    },
    validate: v => v,
  })
  reader.onChange(() => {})
  const previous = reader.read()
  await new Promise(resolve => setImmediate(resolve))
  changed('rename', 'current.json')
  const fresh = reader.read()
  for (let i = 0; i < 100; i++) assert.equal(reader.read(), fresh)
  release()
  assert.equal(await previous, 1)
  assert.equal(await fresh, 2)
  assert.equal(await reader.read(), 2)
  assert.equal(reads, 2)
  reader.close()
  await assert.rejects(reader.read(), /closed/)
})

test('unavailable watch leaves bounded ordinary reads intact', async () => {
  let reads = 0, at = 0
  const reader = createSharedStateReader({
    now: () => at, watch() { throw Error('unavailable') },
    read: async (file, clock, accept) => accept(++reads), validate: v => v,
  })
  const stop = reader.onChange(() => assert.fail('no watcher'))
  assert.equal(await reader.read(), 1)
  assert.equal(await reader.read(), 1)
  at += 15000
  assert.equal(await reader.read(), 2)
  stop()
  reader.close()
})

test('the panels share the paired forecast read, notification and withdrawal', async t => {
  const at = 10000, ttl = new Date(at + 15000).toISOString()
  let reads = 0, reports = 0, missing = false
  const reader = createForecastInputsReader({
    coreReader: { read() { if (missing) throw Error('invalid'); return ++reads }, close() {} },
    supplementReader: { read() { return {} }, close() {} },
    readEnergyPerformance() { return ++reports },
  })
  const batches = []
  const producer = createForecastProducer({
    reader, now: () => at,
    snapshots: { begin() { return 1 }, refreshOnExpiry() { return () => {} },
      publishBatch(changes) { batches.push(Object.fromEntries(changes.map(c => [c.name, c.value?.data ?? null]))) } },
    projectPresentation({ core }) { return { validUntil: ttl, data: core, hourlyData: core } },
    companionViews: { 'shared-forecast-panels': ({ core, energyPerformance }) =>
      ({ validUntil: ttl, provenance: { stateId: core }, data: { core, energyPerformance } }) },
  })
  t.after(() => { producer.close(); reader.close() })
  await producer.start()
  missing = true
  await producer.refresh()
  missing = false
  await producer.refresh()
  assert.deepEqual(batches, [
    { 'forecast-daily': 1, 'forecast-hourly': 1, 'shared-forecast-panels': { core: 1, energyPerformance: 1 } },
    { 'forecast-daily': null, 'forecast-hourly': null, 'shared-forecast-panels': null },
    { 'forecast-daily': 2, 'forecast-hourly': 2, 'shared-forecast-panels': { core: 2, energyPerformance: 3 } },
  ])
  assert.equal(reads, 2)
})

test('optional performance reports cannot suppress or substitute one another', async () => {
  for (const fail of ['thermal','energy']) {
    const report = name => () => { if (fail === name) throw Error('unavailable'); return name }
    const reader = createForecastInputsReader({
      coreReader: { read: () => 3, close() {} },
      supplementReader: { read: () => ({}), close() {} },
      readThermalPerformance: report('thermal'), readEnergyPerformance: report('energy'),
    })
    assert.deepEqual(await reader.read(), { core: 3, supplements: {},
      thermalPerformance: fail === 'thermal' ? null : 'thermal',
      energyPerformance: fail === 'energy' ? null : 'energy' })
    reader.close()
  }
})
