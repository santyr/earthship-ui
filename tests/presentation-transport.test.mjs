import { test } from 'node:test'
import assert from 'node:assert/strict'
import { createPresentationTransport } from '../src/lib/presentation/transport.js'
import { presentationScopeWithLegacy } from '../src/lib/presentation/state.js'
class Source extends EventTarget {
  static instances = []
  constructor(url) { super(); this.url = url; Source.instances.push(this) }
  close() { this.closed = true }
  send(type, data) { const event = new Event(type); event.data = JSON.stringify(data); this.dispatchEvent(event) }
}
const snapshot = revision => ({ schema: 'earthship-presentation/v1', scope: 'home', epoch: 'server', revision, status: 'available', data: { label: 'prepared' } })
test('forecast lease updates only transport metadata and invalid ordering withdraws the scope', async () => {
  const transport = createPresentationTransport({ EventSourceClass: Source, visibility: null })
  const values = [], scope = 'forecast-daily'
  const stop = transport.scope(scope).subscribe(value => values.push(value))
  await Promise.resolve()
  const first = Source.instances.at(-1)
  assert.equal(first.url, '/api/presentation/v1/forecast-daily/events?compact=1')
  const initial = { ...snapshot(1), scope }
  first.send('presentation', initial)
  const lease = { schema: initial.schema, scope, epoch: initial.epoch, revision: 2,
    publishedAt: '2026-11-29T05:00:00Z', validUntil: '2026-11-29T05:00:30Z' }
  const count = values.length
  first.send('presentation-lease', lease)
  assert.equal(values.length, count)
  const stopSecond = transport.scope(scope).subscribe(value => {
    assert.equal(value.snapshot.revision, 2)
    assert.equal(value.snapshot.validUntil, lease.validUntil)
    assert.equal(value.snapshot.data, values.at(-1).snapshot.data)
  })
  stopSecond()
  first.send('presentation', { ...initial, revision: 2 })
  assert.equal(values.length, count)
  first.send('presentation-lease', { ...lease, revision: 4 })
  assert.equal(first.closed, true)
  assert.equal(values.at(-1).connection, 'unavailable')
  assert.equal(values.at(-1).snapshot, null)
  stop(); transport.close()
  assert.equal(transport.statistics.timers, 0)
})

test('a newer tab can reconnect using the original stream after a server rollback', async () => {
  const timers = new Map()
  let timerId = 0
  const transport = createPresentationTransport({ EventSourceClass: Source, visibility: null,
    schedule(fn) { timers.set(++timerId, fn); return timerId }, cancel(id) { timers.delete(id) } })
  const stopHome = transport.scope('home').subscribe(() => {})
  const readings = []
  const stopForecast = transport.scope('forecast-hourly').subscribe(value => readings.push(value))
  await Promise.resolve()
  const first = Source.instances.at(-1)
  assert.match(first.url, /&compact=1$/)
  first.dispatchEvent(new Event('error'))
  assert.equal(readings.at(-1).connection, 'unavailable')
  const [retry] = timers.values()
  retry()
  const legacy = Source.instances.at(-1)
  assert.equal(legacy.url, '/api/presentation/v1/events?scopes=forecast-hourly%2Chome')
  legacy.send('presentation', { ...snapshot(1), scope: 'forecast-hourly' })
  legacy.send('presentation', snapshot(1))
  assert.equal(readings.at(-1).connection, 'connected')
  stopForecast(); stopHome(); transport.close()
})

test('Controls renewal keeps new provenance without a display publication and falls back after a mode 3 rejection', async () => {
  const timers = new Map()
  let next = 0
  const transport = createPresentationTransport({ EventSourceClass: Source, visibility: null,
    schedule(fn) { timers.set(++next, fn); return next }, cancel(id) { timers.delete(id) } })
  const values = [], scope = 'controls'
  const stop = transport.scope(scope).subscribe(value => values.push(value))
  await Promise.resolve()
  const initialSource = Source.instances.at(-1)
  assert.match(initialSource.url, /compact=5$/)
  const first = { ...snapshot(1), scope, provenance: { acquisition: { Switch: 1 } } }
  initialSource.send('presentation', first)
  const count = values.length
  const latest = { acquisition: { Switch: 2 } }
  initialSource.send('presentation-lease', { schema: first.schema, scope, epoch: first.epoch, revision: 2,
    publishedAt: '2026-12-04T09:30:00Z', validUntil: '2026-12-04T09:30:15Z', provenance: latest })
  assert.equal(values.length, count)
  transport.scope(scope).subscribe(value => {
    assert.deepEqual(value.snapshot.provenance, latest)
    assert.equal(value.snapshot.data, values.at(-1).snapshot.data)
  })()
  initialSource.send('presentation', { ...first, revision: 3, status: 'unavailable', data: null })
  assert.equal(values.at(-1).snapshot.status, 'unavailable')
  initialSource.dispatchEvent(new Event('error'))
  ;[...timers.values()].at(-1)()
  const retryWithPatch = Source.instances.at(-1)
  assert.match(retryWithPatch.url, /compact=5$/)
  retryWithPatch.dispatchEvent(new Event('error'))
  const retry = Source.instances.at(-1)
  assert.match(retry.url, /compact=3$/)
  retry.dispatchEvent(new Event('error'))
  ;[...timers.values()].at(-1)()
  const fallback = Source.instances.at(-1)
  assert.match(fallback.url, /compact=2$/)
  fallback.send('presentation', { ...first, revision: 4 })
  assert.equal(values.at(-1).snapshot.status, 'available')
  stop(); transport.close()
})

test('only a confirmed missing Skylight scope enables the previous release transport', async () => {
  for (const status of [404, 503]) {
    const timers = new Map()
    let timerId = 0, probes = 0
    const transport = createPresentationTransport({ EventSourceClass: Source, visibility: null,
      async fetchImpl(url, options) {
        probes++
        assert.equal(url, '/api/presentation/v1/skylights')
        assert.equal(options.method, 'HEAD')
        assert.equal(options.signal.aborted, false)
        return { status }
      },
      schedule(fn) { timers.set(++timerId, fn); return timerId }, cancel(id) { timers.delete(id) } })
    const lighting = [], home = []
    const stopLighting = transport.scope('skylights').subscribe(value => lighting.push(value))
    const stopHome = transport.scope('home').subscribe(value => home.push(value))
    await Promise.resolve()
    const original = Source.instances.at(-1)
    assert.equal(original.url, '/api/presentation/v1/events?scopes=home%2Cskylights')
    original.dispatchEvent(new Event('error'))
    await new Promise(resolve => setImmediate(resolve))
    assert.ok(original.closed)
    assert.equal(probes, 1)
    assert.equal(lighting.at(-1).connection, status === 404 ? 'unsupported' : 'unavailable')
    assert.equal(timers.size, 1)
    const [[timer, retry]] = timers
    timers.delete(timer); retry()
    const replacement = Source.instances.at(-1)
    assert.equal(replacement.url, status === 404 ? '/api/presentation/v1/home/events' : original.url)
    replacement.send('presentation', snapshot(1))
    assert.equal(home.at(-1).connection, 'connected')
    if (status === 503) {
      replacement.send('presentation', { ...snapshot(1), scope: 'skylights' })
      assert.equal(lighting.at(-1).connection, 'connected')
    }
    stopLighting(); stopHome(); transport.close()
    assert.equal(timers.size, 0)
  }
})

test('rolling back one scope keeps supported controls on the shared stream', async () => {
  const timers = new Map()
  let next = 0
  const transport = createPresentationTransport({ EventSourceClass: Source, visibility: null,
    fetchImpl: async url => ({ status: url.endsWith('/shade-policy') ? 404 : 405 }),
    schedule(fn) { timers.set(++next, fn); return next }, cancel(id) { timers.delete(id) } })
  const policy = [], lighting = []
  const stop = ['controls', 'shade-policy', 'skylights'].map(scope => transport.scope(scope).subscribe(value => {
    if (scope === 'shade-policy') policy.push(value)
    if (scope === 'skylights') lighting.push(value)
  }))
  await Promise.resolve()
  const source = Source.instances.at(-1)
  assert.equal(source.url, '/api/presentation/v1/events?scopes=controls%2Cshade-policy%2Cskylights&compact=7&batch=1')
  source.dispatchEvent(new Event('error'))
  const previousCompact = Source.instances.at(-1)
  assert.match(previousCompact.url, /compact=5&batch=1$/)
  previousCompact.dispatchEvent(new Event('error'))
  const oldBatch = Source.instances.at(-1)
  assert.match(oldBatch.url, /compact=3&batch=1$/)
  oldBatch.dispatchEvent(new Event('error'))
  const unbatched = Source.instances.at(-1)
  assert.equal(unbatched.url, '/api/presentation/v1/events?scopes=controls%2Cshade-policy%2Cskylights&compact=3')
  unbatched.dispatchEvent(new Event('error'))
  await new Promise(resolve => setImmediate(resolve))
  assert.equal(policy.at(-1).connection, 'unsupported')
  const [[timer, retry]] = timers
  timers.delete(timer); retry()
  const previous = Source.instances.at(-1)
  assert.equal(previous.url, '/api/presentation/v1/events?scopes=controls%2Cskylights&compact=2')
  for (const scope of ['controls', 'skylights']) previous.send('presentation', { ...snapshot(1), scope })
  assert.equal(lighting.at(-1).connection, 'connected')
  stop.forEach(dispose => dispose()); transport.close()
  assert.equal(timers.size, 0)
})

test('one shared connection, ordered snapshots, hidden teardown and foreground reconciliation', async () => {
  Source.instances = []; const visibility = new EventTarget(); visibility.hidden = false
  const timers = new Map(); let id = 0
  const transport = createPresentationTransport({ EventSourceClass: Source, visibility, schedule(fn) { timers.set(++id, fn); return id }, cancel(id) { timers.delete(id) } })
  const values = [], stop = transport.scope('home').subscribe(value => values.push(value)), stop2 = transport.scope('home').subscribe(() => {})
  await Promise.resolve()
  assert.equal(Source.instances.length, 1)
  const first = Source.instances[0]; first.send('presentation', snapshot(2)); first.send('presentation', snapshot(1))
  assert.equal(values.at(-1).snapshot.revision, 2)
  const publications = values.length
  visibility.dispatchEvent(new Event('visibilitychange'))
  assert.equal(values.length, publications); assert.equal(Source.instances.length, 1)
  assert.equal(values.at(-1).connection, 'connected')
  visibility.hidden = true; visibility.dispatchEvent(new Event('visibilitychange'))
  assert.equal(first.closed, true); assert.equal(timers.size, 0); assert.equal(values.at(-1).snapshot, null)
  visibility.hidden = false; visibility.dispatchEvent(new Event('visibilitychange'))
  const second = Source.instances[1]; first.send('presentation', snapshot(3)); assert.equal(values.at(-1).snapshot, null)
  second.send('presentation', snapshot(2)); assert.equal(values.at(-1).connection, 'connected')
  stop(); stop2(); assert.equal(second.closed, true); assert.equal(timers.size, 0); transport.close()
})

test('Controls validates the full replay on entry and return, and falls back on malformed or rejected batches', async () => {
  for (const outcome of ['complete', 'duplicate', 'rejected']) {
    const visibility = new EventTarget(); visibility.hidden = false
    const transport = createPresentationTransport({ EventSourceClass: Source, visibility })
    const states = new Map(), scopes = ['controls', 'shade-policy']
    const stop = scopes.map(scope => transport.scope(scope).subscribe(value => states.set(scope, value)))
    try {
      await Promise.resolve()
      const first = Source.instances.at(-1)
      assert.match(first.url, /compact=7&batch=1$/)
      first.send('presentation-batch', scopes.map(scope => ({ ...snapshot(2), scope })))
      assert.ok([...states.values()].every(state => state.snapshot.revision === 2))
      visibility.hidden = true; visibility.dispatchEvent(new Event('visibilitychange'))
      assert(first.closed)
      assert([...states.values()].every(value => value.snapshot === null))
      visibility.hidden = false; visibility.dispatchEvent(new Event('visibilitychange'))
      const returning = Source.instances.at(-1)
      assert.match(returning.url, /compact=7&batch=1$/)
      const current = scopes.map(scope => ({ ...snapshot(3), scope }))
      if (outcome === 'complete') {
        returning.send('presentation-batch', current)
        assert.deepEqual([...states.values()].map(value => value.snapshot), current)
        returning.send('presentation', { ...current[0], revision: 4, status: 'unavailable', data: null })
        assert.equal(states.get('controls').snapshot.status, 'unavailable')
        assert.equal(states.get('shade-policy').snapshot.revision, 3)
      } else {
        if (outcome === 'duplicate') returning.send('presentation-batch', [current[0], current[0]])
        else returning.dispatchEvent(new Event('error'))
        assert(returning.closed)
        assert([...states.values()].every(value => value.snapshot === null))
        const previousCompact = Source.instances.at(-1)
        assert.match(previousCompact.url, /compact=5&batch=1$/)
        previousCompact.dispatchEvent(new Event('error'))
        const oldBatch = Source.instances.at(-1)
        assert.match(oldBatch.url, /compact=3&batch=1$/)
        oldBatch.dispatchEvent(new Event('error'))
        const fallback = Source.instances.at(-1)
        assert.match(fallback.url, /compact=3$/)
        for (const entry of current) fallback.send('presentation', entry)
        assert.deepEqual([...states.values()].map(value => value.snapshot), current)
      }
    } finally { stop.forEach(dispose => dispose()); transport.close() }
    assert.equal(transport.statistics.timers, 0)
  }
})
test('adding Controls to a foreground route coalesces its initial replay without republishing retained scopes', async () => {
  const transport = createPresentationTransport({ EventSourceClass: Source, visibility: null })
  const policy = [], controls = []
  const stopPolicy = transport.scope('shade-policy').subscribe(value => policy.push(value))
  await Promise.resolve()
  const prior = Source.instances.at(-1)
  const shade = { ...snapshot(1), scope: 'shade-policy' }
  prior.send('presentation', shade)
  const retainedPublications = policy.length
  const stopControls = transport.scope('controls').subscribe(value => controls.push(value))
  await Promise.resolve()
  const replacement = Source.instances.at(-1)
  assert(prior.closed)
  assert.match(replacement.url, /compact=7&batch=1$/)
  replacement.send('presentation-batch', [{ ...snapshot(2), scope: 'controls' }, shade])
  assert.equal(policy.length, retainedPublications)
  assert.equal(controls.at(-1).snapshot.revision, 2)
  stopControls(); stopPolicy(); transport.close()
})
test('watchdog withdraws apparent success and heartbeats do not republish domain state', async () => {
  let monotonicNow = 0
  const timers = new Map(); let id = 0; const values = []
  const transport = createPresentationTransport({ EventSourceClass: Source, visibility: null, monotonic: () => monotonicNow, schedule(fn) { timers.set(++id, fn); return id }, cancel(id) { timers.delete(id) } })
  const stop = transport.scope('home').subscribe(value => values.push(value))
  await Promise.resolve()
  const source = Source.instances.at(-1)
  source.send('presentation', snapshot(1)); const count = values.length
  source.send('heartbeat', {}); assert.equal(values.length, count)
  const [handle, watchdog] = [...timers.entries()][0]
  monotonicNow = 45000; timers.delete(handle); watchdog()
  assert.equal(values.at(-1).connection, 'unavailable'); assert.equal(values.at(-1).snapshot, null)
  stop(); transport.close(); assert.equal(timers.size, 0)
})

test('a failing last listener releases the source, timers and scope capacity', async () => {
  const timers = new Map(); let id = 0
  const transport = createPresentationTransport({ EventSourceClass: Source, visibility: null,
    schedule(fn) { timers.set(++id, fn); return id }, cancel(id) { timers.delete(id) } })
  for (let n = 0; n < 40; n++) {
    const scope = `scope-${n}`
    const stop = transport.scope(scope).subscribe(value => { if (value.snapshot) throw Error('Consumer failed') })
    await Promise.resolve()
    const source = Source.instances.at(-1)
    source.send('presentation', { ...snapshot(1), scope })
    assert.equal(source.closed, true); assert.equal(timers.size, 0)
    stop()
  }
  for (let n = 0; n < 40; n++) {
    assert.throws(() => transport.scope(`initial-${n}`).subscribe(() => { throw Error('Initial failure') }), /Initial failure/)
  }
  transport.close()
})
test('many scopes share one coalesced connection with per-scope ordering and bounded teardown', async () => {
  Source.instances = []
  const timers = new Map(); let timerId = 0
  const transport = createPresentationTransport({ EventSourceClass: Source, visibility: null,
    schedule(fn) { timers.set(++timerId, fn); return timerId }, cancel(id) { timers.delete(id) } })
  const values = new Map(), stops = []
  for (let i = 0; i < 12; i++) { const scope = `display-${i}`; stops.push(transport.scope(scope).subscribe(value => values.set(scope, value))) }
  await Promise.resolve()
  assert.equal(Source.instances.length, 1)
  const active = Source.instances.filter(source => !source.closed)
  assert.equal(active.length, 1)
  assert.equal(new URL(active[0].url, 'http://fixture').searchParams.get('scopes').split(',').length, 12)
  for (let i = 0; i < 12; i++) active[0].send('presentation', { ...snapshot(2), scope: `display-${i}` })
  active[0].send('presentation', { ...snapshot(1), scope: 'display-0' })
  assert.equal(values.get('display-0').snapshot.revision, 2)
  assert.equal(values.get('display-11').snapshot.revision, 2)
  const watchdogId = [...timers.keys()][0], before = values.get('display-11')
  stops[0](); await Promise.resolve()
  const next = Source.instances.at(-1)
  assert.equal(active[0].closed, true); assert.equal(next.closed, undefined)
  active[0].send('presentation', { ...snapshot(3), scope: 'display-11' })
  assert.equal(values.get('display-11'), before)
  assert.equal([...timers.keys()][0], watchdogId)
  next.send('presentation', { ...snapshot(2), scope: 'display-11' })
  assert.equal(values.get('display-11').snapshot.revision, 2)
  assert.equal(values.get('display-11'), before)
  stops.forEach(stop => stop()); await Promise.resolve()
  assert.equal(Source.instances.filter(source => !source.closed).length, 0)
  assert.equal(timers.size, 0); assert.equal(transport.statistics.scopes, 0); transport.close()
})
test('scope churn cannot renew liveness and an inherited watchdog withdraws the replacement stream', async () => {
  Source.instances = []
  let monotonicNow = 0
  const timers = new Map(); let timerId = 0
  const transport = createPresentationTransport({ EventSourceClass: Source, visibility: null, monotonic: () => monotonicNow,
    schedule(fn) { timers.set(++timerId, fn); return timerId }, cancel(id) { timers.delete(id) } })
  const values = [], stopHome = transport.scope('home').subscribe(value => values.push(value))
  await Promise.resolve()
  Source.instances.at(-1).send('presentation', snapshot(2))
  const watchdog = [...timers.values()][0], watchdogId = [...timers.keys()][0]
  for (let i = 0; i < 5; i++) {
    const stop = transport.scope(`detail-${i}`).subscribe(() => {})
    await Promise.resolve(); stop(); await Promise.resolve()
    assert.equal([...timers.keys()][0], watchdogId)
    assert.equal(values.at(-1).snapshot.revision, 2)
  }
  const replacement = Source.instances.at(-1)
  monotonicNow = 45000; timers.delete(watchdogId); watchdog()
  assert.equal(replacement.closed, true)
  assert.equal(values.at(-1).connection, 'unavailable'); assert.equal(values.at(-1).snapshot, null)
  assert.equal(timers.size, 1) // Only the bounded reconnect remains.
  stopHome(); transport.close(); assert.equal(timers.size, 0)
})

test('replacement stream must replay every requested scope before extending liveness', async () => {
  let monotonicNow = 0
  const timers = new Map()
  let id = 0
  const transport = createPresentationTransport({ EventSourceClass: Source, visibility: null, monotonic: () => monotonicNow,
    schedule(fn) { timers.set(++id, fn); return id }, cancel(handle) { timers.delete(handle) } })
  const states = []
  const stopForecast = transport.scope('forecast-daily').subscribe(value => states.push(value))
  const forecast = { ...snapshot(3), scope: 'forecast-daily' }
  await Promise.resolve()
  Source.instances.at(-1).send('presentation', forecast)
  const deadline = [...timers.keys()][0]
  const stopHome = transport.scope('home').subscribe(() => {})
  await Promise.resolve()
  const replacement = Source.instances.at(-1)
  replacement.send('presentation', snapshot(1))
  replacement.send('heartbeat', {})
  replacement.send('presentation', { ...forecast, revision: 2 })
  assert.equal([...timers.keys()][0], deadline)
  assert.equal(states.at(-1).snapshot.revision, 3)
  const expire = timers.get(deadline)
  monotonicNow = 45000; timers.delete(deadline); expire()
  assert.equal(states.at(-1).connection, 'unavailable')
  assert.equal(states.at(-1).snapshot, null)
  assert.equal(replacement.closed, true)
  stopForecast(); stopHome(); transport.close()
  assert.equal(timers.size, 0)
})

test('matching replay renews connection liveness without republishing unchanged values', async () => {
  let monotonicNow = 0
  const timers = new Map()
  let id = 0
  const transport = createPresentationTransport({ EventSourceClass: Source, visibility: null, monotonic: () => monotonicNow,
    schedule(fn, delay) { timers.set(++id, { fn, delay }); return id }, cancel(handle) { timers.delete(handle) } })
  const values = []
  const stopHome = transport.scope('home').subscribe(value => values.push(value))
  await Promise.resolve()
  Source.instances.at(-1).send('presentation', snapshot(5))
  const original = values.at(-1)
  const stopForecast = transport.scope('forecast-daily').subscribe(() => {})
  await Promise.resolve()
  const source = Source.instances.at(-1)
  const deadline = [...timers.keys()][0]
  source.send('presentation', { ...snapshot(1), scope: 'forecast-daily', status: 'unavailable' })
  assert.equal([...timers.keys()][0], deadline)
  monotonicNow = 10000
  source.send('presentation', snapshot(5))
  assert.equal([...timers.keys()][0], deadline)
  assert.equal(values.at(-1), original)
  for (let count = 0; count < 100; count++) {
    monotonicNow += 100
    source.send('heartbeat', {})
  }
  assert.equal(id, 1)
  assert.equal([...timers.keys()][0], deadline)
  assert.equal(values.at(-1), original)
  const first = timers.get(deadline).fn
  timers.delete(deadline); monotonicNow = 45000; first()
  const [renewed, check] = [...timers.entries()][0]
  assert.equal(check.delay, 20000)
  assert.equal(values.at(-1), original)
  monotonicNow = 65000; timers.delete(renewed); check.fn()
  assert.equal(values.at(-1).connection, 'unavailable')
  assert.equal(values.at(-1).snapshot, null)
  stopHome(); stopForecast(); transport.close()
  assert.equal(timers.size, 0)
})

test('a scope removed before mounting completes never opens a stream', async () => {
  Source.instances = []
  const transport = createPresentationTransport({ EventSourceClass: Source, visibility: null })
  const stop = transport.scope('controls').subscribe(() => {})
  stop()
  await Promise.resolve()
  assert.equal(Source.instances.length, 0)
  assert.equal(transport.statistics.timers, 0)
  transport.close()
})

test('joining during retry preserves backoff and reconnects all current scopes', async () => {
  Source.instances = []
  const timers = new Map()
  let id = 0
  const transport = createPresentationTransport({ EventSourceClass: Source, visibility: null,
    schedule(fn) { timers.set(++id, fn); return id }, cancel(handle) { timers.delete(handle) } })
  const stopHome = transport.scope('home').subscribe(() => {})
  await Promise.resolve()
  Source.instances[0].dispatchEvent(new Event('error'))
  const retry = [...timers.values()][0]
  const stopWeather = transport.scope('weather').subscribe(() => {})
  await Promise.resolve()
  assert.equal(Source.instances.length, 1)
  assert.deepEqual([...timers.values()], [retry])
  retry()
  assert.equal(Source.instances.at(-1).url, '/api/presentation/v1/events?scopes=home%2Cweather')
  stopHome(); stopWeather(); transport.close()
})

test('header renewals preserve display identity, original provenance, and mode 3 rollback', async () => {
  const transport = createPresentationTransport({ EventSourceClass: Source, visibility: null })
  const header = [], controls = []
  const stopHeader = transport.scope('telemetry-alerts').subscribe(value => header.push(value))
  const stopControls = transport.scope('controls').subscribe(value => controls.push(value))
  await Promise.resolve()
  const rejected = Source.instances.at(-1)
  assert.match(rejected.url,/compact=5&batch=1$/)
  rejected.dispatchEvent(new Event('error'))
  const noPatch = Source.instances.at(-1)
  assert.match(noPatch.url,/compact=4&batch=1$/)
  noPatch.dispatchEvent(new Event('error'))
  const rollback = Source.instances.at(-1)
  assert.match(rollback.url,/compact=3&batch=1$/)
  assert.equal(rejected.closed,true)
  stopHeader();stopControls();transport.close()

  const next = createPresentationTransport({ EventSourceClass: Source, visibility: null })
  const displays = []
  const stop = next.scope('telemetry-alerts').subscribe(value => displays.push(value))
  await Promise.resolve()
  const wire = Source.instances.at(-1)
  assert.match(wire.url,/telemetry-alerts\/events\?compact=4$/)
  const initial = { ...snapshot(1),scope:'telemetry-alerts',provenance:{observedAt:1} }
  wire.send('presentation',initial)
  const before=displays.length
  wire.send('presentation-lease',{schema:initial.schema,scope:initial.scope,epoch:initial.epoch,revision:2,
    publishedAt:'2026-12-04T15:00:00.000Z',validUntil:'2026-12-04T15:00:15.000Z',provenance:{observedAt:2}})
  assert.equal(displays.length,before)
  const retained=[]
  const late = next.scope('telemetry-alerts').subscribe(value=>retained.push(value))
  assert.equal(retained[0].snapshot.revision,2)
  assert.deepEqual(retained[0].snapshot.provenance,{observedAt:2})
  assert.equal(retained[0].snapshot.data.label,'prepared')
  late();stop();next.close()
})

test('control patches replace one ordered prepared row and preserve provenance and authority', async () => {
  const scope = 'controls', visibility = new EventTarget()
  visibility.hidden = false
  const transport = createPresentationTransport({ EventSourceClass: Source, visibility })
  const seen = [], stop = transport.scope(scope).subscribe(value => seen.push(value))
  try {
    await Promise.resolve()
    const active = Source.instances.at(-1)
    assert.match(active.url, /compact=5$/)
    const initial = { ...snapshot(1), scope, data: { phases: { idle: 'Idle' },
      controls: [{ id: 'loadA', commandContract: 'initial-a' }, { id: 'loadB', commandContract: 'initial-b' }] } }
    active.send('presentation', initial)
    const change = { id: 'loadB', commandContract: 'replacement-b', view: { enabled: false } }
    const patch = { schema: initial.schema, scope, epoch: initial.epoch, revision: 2, controls: [change],
      publishedAt: '2026-12-04T15:00:00Z', validUntil: '2026-12-04T15:00:15Z', provenance: { acquisition: { loadA: 41 } } }
    active.send('presentation-control-patch', patch)
    const result = seen.at(-1).snapshot
    assert.equal(result.data.controls[0], seen.at(-2).snapshot.data.controls[0])
    assert.deepEqual(result.data.controls[1], change)
    assert.equal(result.data.phases, seen.at(-2).snapshot.data.phases)
    assert.deepEqual(result.provenance, patch.provenance)
    assert.equal(result.validUntil, patch.validUntil)
    visibility.hidden = true; visibility.dispatchEvent(new Event('visibilitychange'))
    assert(active.closed)
    assert.equal(seen.at(-1).snapshot, null)
    visibility.hidden = false; visibility.dispatchEvent(new Event('visibilitychange'))
    const reopened = Source.instances.at(-1)
    reopened.send('presentation-control-patch', { ...patch, revision: 3 })
    assert(reopened.closed)
    assert.equal(seen.at(-1).snapshot, null)
    const legacy = Source.instances.at(-1)
    assert.match(legacy.url, /compact=3$/)
    legacy.send('presentation', { ...initial, revision: 3 })
    assert.equal(seen.at(-1).snapshot.revision, 3)
  } finally { stop(); transport.close() }
})

test('control patches with a missing revision or an unknown row withdraw the prepared view', async () => {
  for (const edits of [{ revision: 4 }, { controls: [{ id: 'unknown' }] }]) {
    const scope = 'controls', transport = createPresentationTransport({ EventSourceClass: Source, visibility: null })
    const seen = [], stop = transport.scope(scope).subscribe(value => seen.push(value))
    try {
      await Promise.resolve()
      const source = Source.instances.at(-1)
      const initial = { ...snapshot(1), scope, data: { controls: [{ id: 'a' }, { id: 'b' }] } }
      source.send('presentation', initial)
      source.send('presentation-control-patch', { schema: initial.schema, scope, epoch: initial.epoch, revision: 2,
        controls: [{ id: 'a' }], publishedAt: '2026-12-04T15:00:00Z', validUntil: '2026-12-04T15:00:15Z',
        provenance: { acquisition: 42 }, ...edits })
      assert(source.closed)
      assert.equal(seen.at(-1).connection, 'unavailable')
      assert.equal(seen.at(-1).snapshot, null)
    } finally { stop(); transport.close() }
  }
})

test('a projected Home scope falls back only after confirmed absence and releases the legacy connection', async t => {
  const originals = Object.fromEntries(['EventSource', 'fetch', 'setTimeout', 'clearTimeout'].map(name => [name, globalThis[name]]))
  const timers = new Map()
  let nextTimer = 0
  let capabilityStatus = 503
  Object.assign(globalThis, {
    EventSource: Source,
    async fetch(url, options) {
      assert.equal(url, '/api/presentation/v1/home-sparklines')
      assert.equal(options.method, 'HEAD')
      return { status: capabilityStatus }
    },
    setTimeout(fn, delay) { timers.set(++nextTimer, { fn, delay }); return nextTimer },
    clearTimeout(id) { timers.delete(id) },
  })
  t.after(() => Object.assign(globalThis, originals))
  const values = []
  const stop = presentationScopeWithLegacy('home-sparklines', 'home-live').subscribe(value => values.push(value))
  function retry() {
    const entry = [...timers].find(([,timer]) => timer.delay === 5000)
    assert(entry)
    timers.delete(entry[0])
    entry[1].fn()
  }
  try {
    await Promise.resolve()
    const negotiated = Source.instances.at(-1)
    assert.equal(negotiated.url, '/api/presentation/v1/home-sparklines/events?compact=6')
    negotiated.dispatchEvent(new Event('error'))
    const primary = Source.instances.at(-1)
    assert.equal(primary.url, '/api/presentation/v1/home-sparklines/events')
    primary.dispatchEvent(new Event('error'))
    await new Promise(resolve => setImmediate(resolve))
    assert.equal(values.at(-1).connection, 'unavailable')
    retry()
    const retried = Source.instances.at(-1)
    assert.equal(retried.url, primary.url)
    capabilityStatus = 404
    retried.dispatchEvent(new Event('error'))
    await new Promise(resolve => setImmediate(resolve))
    retry()
    const fallback = Source.instances.at(-1)
    assert.equal(fallback.url, '/api/presentation/v1/home-live/events')
    const legacy = { ...snapshot(1), scope: 'home-live' }
    fallback.send('presentation', legacy)
    assert.deepEqual(values.at(-1).snapshot, legacy)
    stop()
    assert.equal(fallback.closed, true)
    assert.equal(timers.size, 0)
  } finally {
    stop()
  }
})

test('prepared sparkline tail patches keep history by reference and reject broken revision continuity', async () => {
  const transport = createPresentationTransport({ EventSourceClass: Source, visibility: null })
  const scope = 'home-sparklines'
  const values = []
  const stop = transport.scope(scope).subscribe(value => values.push(value))
  try {
    await Promise.resolve()
    const source = Source.instances.at(-1)
    assert.equal(source.url, '/api/presentation/v1/home-sparklines/events?compact=6')
    const names = ['outdoorSpark', 'indoorSpark', 'pressureSpark']
    const points = [[1796385900000, 68], [1796386000000, null], [1796386100000, 68.1]]
    const before = Object.fromEntries(names.map(name => [name, { points, tail: [], displayId: name }]))
    source.send('presentation', { ...snapshot(1), scope, data: { history: before }, provenance: { source: 'original' } })
    const original = values.at(-1).snapshot
    const tail = [points.at(-1), [1796386200000, 68.1]]
    const history = Object.fromEntries(names.map(name => [name, { tail, displayId: name + ' next' }]))
    const patch = { schema: original.schema, scope, epoch: original.epoch, revision: 2,
      publishedAt: '2026-12-04T09:05:05Z', validUntil: '2026-12-04T09:05:12Z',
      provenance: { source: 'later original' }, history }
    source.send('presentation-sparkline-tail', patch)
    const updated = values.at(-1).snapshot
    assert.equal(updated.revision, 2)
    assert.deepEqual(updated.provenance, patch.provenance)
    for (const name of names) {
      assert.equal(updated.data.history[name].points, original.data.history[name].points)
      assert.deepEqual(updated.data.history[name].tail, tail)
    }
    source.send('presentation-sparkline-tail', { ...patch, revision: 4 })
    assert.equal(source.closed, true)
    assert.equal(values.at(-1).snapshot, null)
  } finally {
    stop()
    transport.close()
  }
})

for (const fault of ['no replay', 'rollback', 'older batch', 'unchanged batch']) {
  test(`Controls replacement keeps the original deadline until complete replay: ${fault}`, async () => {
    const timers = new Map(), values = []
    let now = 0, next = 0
    const transport = createPresentationTransport({
      EventSourceClass: Source, visibility: null, monotonic: () => now,
      schedule(fn, delay) { timers.set(++next, { at: now + delay, fn }); return next },
      cancel(id) { timers.delete(id) },
    })
    function tick(at) {
      now = at
      for (const [id, timer] of [...timers]) {
        if (timer.at <= at && timers.delete(id)) timer.fn()
      }
    }
    const initial = { ...snapshot(8), scope: 'telemetry-alerts' }
    const alerts = transport.scope(initial.scope).subscribe(value => values.push(value))
    await Promise.resolve()
    Source.instances.at(-1).send('presentation', initial)
    tick(40000)
    const controls = transport.scope('controls').subscribe(() => {})
    try {
      await Promise.resolve()
      const replacement = Source.instances.at(-1)
      assert.match(replacement.url, /batch=1/)
      if (fault === 'rollback') replacement.dispatchEvent(new Event('error'))
      if (fault.endsWith('batch')) {
        replacement.send('presentation-batch', [
          { ...initial, revision: fault === 'older batch' ? 7 : 8 },
          { ...snapshot(1), scope: 'controls' },
        ])
      }
      Source.instances.at(-1).send('heartbeat', {})
      assert.equal(values.at(-1).snapshot.revision, 8)
      tick(45000)
      if (fault === 'unchanged batch') {
        assert.equal(values.at(-1).connection, 'connected')
        tick(85000)
      }
      assert.equal(values.at(-1).snapshot, null)
      assert.equal(values.at(-1).connection, 'unavailable')
      assert.equal(replacement.closed, true)
      replacement.send('presentation', { ...initial, revision: 99 })
      assert.equal(values.at(-1).snapshot, null)
      tick(now + 5000)
      const restored = Source.instances.at(-1)
      restored.send('presentation', { ...initial, epoch: 'new', revision: 1 })
      restored.send('presentation', { ...snapshot(1), scope: 'controls' })
      assert.equal(values.at(-1).snapshot.epoch, 'new')
    } finally {
      controls(); alerts(); transport.close()
      assert.equal(timers.size, 0)
    }
  })
}
