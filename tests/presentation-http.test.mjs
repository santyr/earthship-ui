import { test } from 'node:test'
import assert from 'node:assert/strict'
import { EventEmitter } from 'node:events'
import { readFile } from 'node:fs/promises'
import { parseHouseholdState } from '../src/lib/household/state.js'
import { createForecastProducer } from '../src/server/presentation/forecastProducer.js'
import { createTelemetryAlertProducer, createTelemetryAlertReader } from '../src/server/presentation/telemetryAlerts.js'
import { prepareForecastWithDetails } from '../src/server/presentation/forecastDetails.js'
import { createPresentationSnapshots } from '../src/server/presentation/snapshots.js'
import { createPresentationHttp } from '../src/server/presentation/http.js'
import { projectedSnapshotSource } from '../src/server/presentation/projectedSnapshotSource.js'
import { createSharedWeatherSources } from '../src/server/presentation/sharedWeatherScopes.js'
import { prepareHomeLive, createHomeLiveSources } from '../src/server/presentation/homeLive.js'
class Response extends EventEmitter {
  headers = {}; chunks = []; writableLength = 0; headersSent = false; destroyed = false; statusCode = 200
  setHeader(k, v) { this.headers[k] = v }
  write(s) { this.headersSent = true; this.chunks.push(s); return true }
  end(s) { this.body = s; this.emit('close') }
  destroy() { this.destroyed = true; this.emit('close') }
}
const value = { data: { label: 'prepared' }, provenance: { source: 'original' }, validUntil: new Date(Date.now() + 60000).toISOString() }
test('the Overview fountain wire carries only its prepared status and provenance', () => {
  const scope = 'shared-overview-fountain', snapshots = createPresentationSnapshots()
  const source = projectedSnapshotSource(snapshots, 'home-live', scope, 'overviewFountain', ['overviewFountain'])
  const http = createPresentationHttp({ snapshots, scopes: ['home-live', scope], sources: new Map([[scope, source]]) })
  const open = name => {
    const response = new Response()
    http.middleware({ method: 'GET', url: '/api/presentation/v1/' + name }, response)
    return JSON.parse(response.body)
  }
  try {
    const overviewFountain = { label: 'Idle', color: 'gray', detail: 'waiting' }
    const provenance = { overviewFountain: { equipment: { item: 'SouthOutlet_Outlet2_Switch' } } }
    snapshots.publish('home-live', { ...value, data: { ...value.data, overviewFountain }, provenance })
    const prepared = open(scope)
    assert.deepEqual(prepared.data, { overviewFountain })
    assert.deepEqual(prepared.provenance, provenance)
    assert.equal(prepared.validUntil, value.validUntil)
    const home = open('home-live')
    assert(!Object.hasOwn(home.data, 'overviewFountain'))
    assert(!Object.hasOwn(home.provenance, 'overviewFountain'))
    snapshots.unavailable('home-live')
    assert.equal(open(scope).status, 'unavailable')
    assert.equal(open(scope).data, null)
  } finally { http.close(); snapshots.close() }
})
test('Overview weather charts only enter the scoped wire response', () => {
  const scope = 'shared-overview-weather', snapshots = createPresentationSnapshots()
  const overviewWeather = { cards: [{ title: 'Inside', spark: {points: [[1, 67], [2, 68]]} }] }
  const source = projectedSnapshotSource(snapshots, 'home-live', scope, 'overviewWeather', ['overviewWeather'])
  const http = createPresentationHttp({ snapshots, scopes: ['home-live', scope], sources: new Map([[scope, source]]) })
  try {
    snapshots.publish('home-live', { ...value, data: { ...value.data, overviewWeather },
      provenance: { ...value.provenance, overviewWeather: { stationAvailable: true } } })
    for (const name of ['home-live', scope]) {
      for (const events of ['', '/events']) {
        const res = new Response()
        http.middleware({ method: 'GET', url: '/api/presentation/v1/' + name + events }, res)
        const wire = events ? res.chunks[0].split('data: ')[1] : res.body
        const parsed = JSON.parse(wire)
        assert.equal(Object.hasOwn(parsed.provenance, 'overviewWeather'), name === scope)
        assert.deepEqual(parsed.data, name === scope ? { overviewWeather } : value.data)
      }
    }
  } finally { http.close(); snapshots.close() }
})
test('Overview DC labels and provenance travel only on the existing battery presentation scope', () => {
  const scope = 'shared-overview-battery', snapshots = createPresentationSnapshots()
  const source = projectedSnapshotSource(snapshots, 'home-live', scope, 'overviewBattery', ['overviewBattery'])
  const http = createPresentationHttp({ snapshots, scopes: ['home-live', scope], sources: new Map([[scope, source]]) })
  const overviewBattery = { runtime: null, capacity: null, dc: { title: '-3.64 A | 53.13 V' } }
  const dc = { current: { observedAt: 1, validUntil: 90001 }, voltage: { observedAt: 2, validUntil: 90002 } }
  try {
    snapshots.publish('home-live', { ...value, data: { overviewBattery }, provenance: { overviewBattery: { dc } } })
    for (const name of ['home-live', scope]) {
      for (const events of ['', '/events?compact=1']) {
        const res = new Response()
        http.middleware({ method: 'GET', url: `/api/presentation/v1/${name}${events}` }, res)
        const body = events ? res.chunks[0].split('data: ')[1] : res.body
        assert.ok(Buffer.byteLength(body) < 1536)
        const result = JSON.parse(body)
        assert.deepEqual(result.data.overviewBattery, name === scope ? overviewBattery : { runtime: null, capacity: null })
        assert.deepEqual(result.provenance.overviewBattery, name === scope ? { dc } : {})
      }
    }
  } finally { http.close(); snapshots.close() }
})
test('Solar runtime REST and SSE send only bounded prepared values and original assessment provenance', () => {
  const now = Date.now(), scope = 'shared-solar-runtime'
  const snapshots = createPresentationSnapshots()
  const source = projectedSnapshotSource(snapshots, 'home-live', scope, 'solarRuntime', ['solarRuntime'])
  const http = createPresentationHttp({ snapshots, scopes: [scope], sources: new Map([[scope, source]]) })
  const open = path => {
    const response = new Response()
    http.middleware({ method: 'GET', url: '/api/presentation/v1/' + path }, response)
    return response
  }
  const receipt = { version: 1, evaluatedAt: now - 5000, discharge: { basis: 'now', minutes: 720 },
    charge: { estimator: 'native_register', minutes: 90 } }
  function publish(at) {
    const { data, provenance } = prepareHomeLive({
      BMS_Runtime_Evaluation_JSON: JSON.stringify(receipt), BMS_Comms_Status: 'OK', BMS_DevicePresent: '1',
      BMS_SOC_Evidence_JSON: JSON.stringify({ version: 1, streamEpoch: '123e4567-e89b-42d3-a456-426614174000',
        recordedAt: now, observedAt: now, scaleObservedAt: now, validUntil: now + 120000,
        status: 'valid', reason: 'ok', soc: 80 }),
    }, at)
    snapshots.publish('home-live', { data, provenance, validUntil: new Date(now + 15000).toISOString() })
  }
  try {
    publish(now)
    const stream = open(scope + '/events?compact=1')
    const { body } = open(scope)
    assert.ok(Buffer.byteLength(body) < 768)
    const { data, provenance } = JSON.parse(body)
    assert.deepEqual(data, { solarRuntime: { emptyLabel: '12 h 0 m', emptyDetail: 'Projected · current house load',
      emptyColor: 'orange', fullLabel: '1 h 30 m' } })
    assert.deepEqual(provenance, { solarRuntime: { status: 'available', evaluatedAt: receipt.evaluatedAt,
      assessmentDeadline: receipt.evaluatedAt + 60000 } })
    assert.match(stream.chunks[0], /event: presentation\n.*"12 h 0 m"/)
    publish(receipt.evaluatedAt + 60000)
    assert.match(stream.chunks.at(-1), /event: presentation\n.*"Unavailable"/)
    assert.match(open(scope + '/events?compact=1').chunks[0], /event: presentation\n.*"Completion unknown"/)
  } finally { http.close(); snapshots.close() }
})
test('compact forecast streams send lease metadata only for unchanged content', () => {
  const scope = 'forecast-daily'
  const snapshots = createPresentationSnapshots()
  const http = createPresentationHttp({ snapshots, scopes: [scope, 'home'] })
  const open = path => {
    const response = new Response()
    http.middleware({ method: 'GET', url: '/api/presentation/v1/' + path }, response)
    return response
  }
  const day = { ...value, data: { amounts: Array(40).fill(0.02) } }
  snapshots.publish(scope, day)
  const compact = open('events?scopes=forecast-daily,home&compact=1')
  const legacy = open('forecast-daily/events')
  const second = open('forecast-daily/events?compact=1')
  assert.match(compact.chunks[0], /event: presentation\n.*amounts/)
  assert.match(second.chunks[0], /event: presentation\n.*amounts/)
  assert.equal(open('events?scopes=forecast-daily&compact=1&compact=1').statusCode, 400)
  const validUntil = new Date(Date.parse(day.validUntil) + 1000).toISOString()
  snapshots.publish(scope, { ...day, validUntil })
  const lease = JSON.parse(compact.chunks[2].split('\n')[2].slice(6))
  assert.match(compact.chunks[2], /event: presentation-lease\n/)
  assert.deepEqual(Object.keys(lease), ['schema', 'scope', 'epoch', 'revision', 'publishedAt', 'validUntil'])
  assert.equal(lease.validUntil, validUntil)
  assert.match(second.chunks[1], /event: presentation-lease\n/)
  assert.match(legacy.chunks[1], /event: presentation\n.*amounts/)
  const reconnect = open('events?scopes=forecast-daily,home&compact=1')
  assert.match(reconnect.chunks[0], /event: presentation\n.*amounts/)
  assert.equal(JSON.parse(open(scope).body).validUntil, validUntil)
  snapshots.publish(scope, { ...day, validUntil, provenance: { source: 'new-original' } })
  assert.match(compact.chunks.at(-1), /event: presentation\n.*new-original/)
  snapshots.unavailable(scope, 'source-expired')
  assert.match(compact.chunks.at(-1), /event: presentation\n.*source-expired.*"data":null/)
  snapshots.publish(scope, { ...day, validUntil })
  assert.match(compact.chunks.at(-1), /event: presentation\n.*amounts/)
  http.close(); snapshots.close()
})
test('compact mode 2 shares identical control phases without changing the existing wire or clocks', () => {
  const snapshots = createPresentationSnapshots()
  const http = createPresentationHttp({ snapshots, scopes: ['controls', 'home'] })
  const open = path => {
    const response = new Response()
    http.middleware({ method: 'GET', url: '/api/presentation/v1/' + path }, response)
    return response
  }
  const envelope = chunk => JSON.parse(chunk.split('\n')[2].slice(6))
  const phases = { holding: { label: 'Hold…', tone: 'active' }, pending: { label: 'Sending…', tone: 'active' } }
  const controls = [{ id: 'one', phases }, { id: 'two', phases }]
  try {
    snapshots.publish('controls', { ...value, data: { controls } })
    const legacy = open('controls/events?compact=1')
    const compact = open('events?scopes=controls,home&compact=2')
    const original = envelope(legacy.chunks[0])
    const shared = envelope(compact.chunks[0])
    assert.deepEqual(original.data, { controls })
    assert.deepEqual(JSON.parse(open('controls').body), original)
    assert.deepEqual(envelope(open('controls/events?compact=2').chunks[0]), shared)
    assert.ok(Buffer.byteLength(JSON.stringify(shared)) < Buffer.byteLength(JSON.stringify(original)))
    const { phases: table, controls: rows } = shared.data
    assert.deepEqual({ ...shared, data: { controls: rows.map(row => ({ ...row, phases: table })) } }, original)
    assert.equal(open('events?scopes=controls&compact=1&compact=2').statusCode, 400)
    const different = [controls[0], { ...controls[1], phases: { holding: { label: 'Wait', tone: 'active' } } }]
    snapshots.publish('controls', { ...value, data: { controls: different } })
    assert.deepEqual(envelope(compact.chunks.at(-1)).data, { controls: different })
    snapshots.unavailable('controls', 'source-expired')
    assert.deepEqual(envelope(compact.chunks.at(-1)), envelope(legacy.chunks.at(-1)))
  } finally { http.close(); snapshots.close() }
})
test('mode 3 preserves renewed acquisition provenance and sends full control changes and initial snapshots', () => {
  const snapshots = createPresentationSnapshots()
  const http = createPresentationHttp({ snapshots, scopes: ['controls', 'shade-policy'] })
  const open = path => {
    const response = new Response()
    http.middleware({ method: 'GET', url: '/api/presentation/v1/' + path }, response)
    return response
  }
  const frame = response => {
    const [, type, data] = response.chunks.at(-1).split('\n')
    return { type, snapshot: JSON.parse(data.slice(6)) }
  }
  try {
    for (const [scope, field] of [['controls', 'acquisition'], ['shade-policy', 'acquiredAt']]) {
      const data = { label: 'prepared', controls: [{ id: 'x', phases: { pending: { label: 'Pending' } } }] }
      snapshots.publish(scope, { ...value, data, provenance: { [field]: 111, policyGeneration: 5 } })
      const current = open(scope + '/events?compact=3')
      const older = open(scope + '/events?compact=2')
      assert.equal(frame(current).type, 'event: presentation')
      const provenance = { [field]: 222, policyGeneration: 5 }
      snapshots.publish(scope, { ...value, data, provenance })
      assert.equal(frame(current).type, 'event: presentation-lease')
      assert.deepEqual(frame(current).snapshot.provenance, provenance)
      assert(!Object.hasOwn(frame(current).snapshot, 'data'))
      assert.equal(frame(older).type, 'event: presentation')
      const reconnect = open(scope + '/events?compact=3')
      assert.equal(frame(reconnect).type, 'event: presentation')
      assert.deepEqual(frame(reconnect).snapshot.provenance, provenance)
      snapshots.publish(scope, { ...value, data, provenance: { ...provenance, policyGeneration: 6 } })
      assert.equal(frame(current).type, 'event: presentation')
      snapshots.publish(scope, { ...value, data: { ...data, label: 'changed' }, provenance })
      assert.equal(frame(current).type, 'event: presentation')
      snapshots.unavailable(scope, 'source-expired')
      assert.equal(frame(current).snapshot.status, 'unavailable')
    }
  } finally { http.close(); snapshots.close() }
})
test('scoped SSE starts with authoritative state, preserves ordered updates and cleans up', () => {
  const snapshots = createPresentationSnapshots(); snapshots.publish('weather', value)
  const http = createPresentationHttp({ snapshots, scopes: ['weather'], maxStreams: 1 })
  const response = new Response()
  http.middleware({ method: 'GET', url: '/api/presentation/v1/weather/events' }, response)
  assert.match(response.chunks[0], /event: presentation/); assert.match(response.chunks[0], /prepared/)
  snapshots.unavailable('weather')
  assert.match(response.chunks[1], /source-unavailable/)
  const saturated = new Response(); http.middleware({ method: 'GET', url: '/api/presentation/v1/weather/events' }, saturated); assert.equal(saturated.statusCode, 503)
  response.destroy(); assert.equal(snapshots.statistics.subscribers, 0); assert.equal(http.statistics.heartbeatActive, false)
  const reconnect = new Response(); http.middleware({ method: 'GET', url: '/api/presentation/v1/weather/events', headers: { 'last-event-id': 'old' } }, reconnect)
  assert.match(reconnect.chunks[0], /source-unavailable/)
  http.close(); snapshots.close(); assert.equal(reconnect.destroyed, true)
})
test('unknown scopes allocate no state and slow consumers are disconnected within the buffer bound', () => {
  const snapshots = createPresentationSnapshots(), http = createPresentationHttp({ snapshots, scopes: ['home'], maxBufferedBytes: 1024 })
  const unknown = new Response(); http.middleware({ method: 'GET', url: '/api/presentation/v1/unknown' }, unknown)
  assert.equal(unknown.statusCode, 404); assert.equal(snapshots.statistics.scopes, 0)
  const slow = new Response(); http.middleware({ method: 'GET', url: '/api/presentation/v1/home/events' }, slow)
  slow.writableLength = 1000; snapshots.publish('home', value)
  assert.equal(slow.destroyed, true); assert.equal(snapshots.statistics.subscribers, 0)
  assert.equal(http.statistics.streams, 0); http.close(); snapshots.close()
})
test('registered extension scopes fit within the fixed HTTP registration ceiling and excess scopes are rejected', () => {
  const scopes = Array.from({ length: 78 }, (_, index) => `registered-${index}`)
  const snapshots = createPresentationSnapshots({ maxScopes: 48 })
  const http = createPresentationHttp({ snapshots, scopes })
  assert.throws(() => createPresentationHttp({ snapshots, scopes: [...scopes, 'excess'] }), /Invalid presentation scopes/)
  http.close(); snapshots.close()
})
test('one selected-scope stream preserves independent ordered snapshots and releases every subscription', () => {
  const snapshots = createPresentationSnapshots(), http = createPresentationHttp({ snapshots, scopes: ['home', 'weather'] })
  snapshots.publish('home', value); snapshots.publish('weather', value)
  const response = new Response()
  http.middleware({ method: 'GET', url: '/api/presentation/v1/events?scopes=home%2Cweather' }, response)
  assert.equal(http.statistics.streams, 1); assert.equal(snapshots.statistics.subscribers, 2)
  const packets = () => response.chunks.map(text => JSON.parse(text.split('data: ')[1].trim()))
  assert.deepEqual(packets().map(packet => packet.scope), ['home', 'weather'])
  snapshots.unavailable('weather'); snapshots.unavailable('home')
  assert.deepEqual(packets().map(packet => [packet.scope, packet.revision]), [['home', 2], ['weather', 2], ['weather', 3], ['home', 3]])
  response.destroy(); assert.equal(snapshots.statistics.subscribers, 0); assert.equal(http.statistics.streams, 0)
  assert.equal(http.statistics.heartbeatActive, false); http.close(); snapshots.close()
})

test('foreground Controls replay batches the same full snapshots and retains independent subsequent updates', () => {
  const snapshots = createPresentationSnapshots()
  const http = createPresentationHttp({ snapshots, scopes: ['controls', 'shade-policy'] })
  const open = query => {
    const res = new Response()
    http.middleware({ method: 'GET', url: '/api/presentation/v1/events?' + query }, res)
    return res
  }
  const data = frame => JSON.parse(frame.slice(frame.indexOf('\ndata: ') + 7))
  const query = 'scopes=controls,shade-policy&compact=3'
  try {
    const provenance = { acquisition: { Switch: 1 } }
    snapshots.publish('controls', { ...value, provenance })
    const legacy = open(query), returning = open(query + '&batch=1')
    assert.equal(returning.chunks.length, 1)
    assert.match(returning.chunks[0], /^event: presentation-batch\n/)
    assert.deepEqual(data(returning.chunks[0]), legacy.chunks.map(data))
    snapshots.publish('controls', { ...value, provenance: { acquisition: { Switch: 2 } } })
    assert.match(returning.chunks[1], /\nevent: presentation-lease\n/)
    assert.deepEqual(data(returning.chunks[1]), data(legacy.chunks[2]))
    for (const invalid of [query + '&batch=2', query + '&batch=1&batch=1', 'scopes=controls&compact=3&batch=1', 'scopes=controls,shade-policy&compact=2&batch=1']) {
      assert.equal(open(invalid).statusCode, 400)
    }
    returning.destroy()
    assert.equal(snapshots.statistics.subscribers, 2)
  } finally { http.close(); snapshots.close() }
})

test('batch overflow uses ordinary frames without increasing the stream buffer', () => {
  const snapshots = createPresentationSnapshots()
  const http = createPresentationHttp({ snapshots, scopes: ['controls', 'shade-policy'], maxBufferedBytes: 1024 })
  try {
    for (const scope of ['controls', 'shade-policy']) snapshots.publish(scope, { ...value, data: { label: 'x'.repeat(410) } })
    const res = new Response()
    http.middleware({ method: 'GET', url: '/api/presentation/v1/events?scopes=controls,shade-policy&compact=3&batch=1' }, res)
    assert.equal(res.chunks.length, 2)
    assert(res.chunks.every(frame => frame.includes('\nevent: presentation\n') && Buffer.byteLength(frame) < 1024))
  } finally { http.close(); snapshots.close() }
})
test('invalid, duplicate and excessive selected scopes allocate no snapshots or stream state', () => {
  const snapshots = createPresentationSnapshots(), http = createPresentationHttp({ snapshots, scopes: ['home'] })
  for (const query of ['', '?scopes=', '?scopes=unknown', '?scopes=home,home', '?scopes=home&scopes=home', '?scopes=home&extra=1', '?scopes=' + Array(33).fill('home').join(',')]) {
    const response = new Response()
    http.middleware({ method: 'GET', url: '/api/presentation/v1/events' + query }, response)
    assert.equal(response.statusCode, 400)
    assert.equal(snapshots.statistics.scopes, 0); assert.equal(snapshots.statistics.subscribers, 0); assert.equal(http.statistics.streams, 0)
  }
  http.close(); snapshots.close()
})
test('partial multiplex subscription failure releases earlier observers and its heartbeat', () => {
  const snapshots = createPresentationSnapshots({ maxSubscribers: 1 })
  const http = createPresentationHttp({ snapshots, scopes: ['home', 'weather'] }), response = new Response()
  http.middleware({ method: 'GET', url: '/api/presentation/v1/events?scopes=home,weather' }, response)
  assert.equal(response.statusCode, 503)
  assert.equal(response.headers['Retry-After'], '5')
  assert.deepEqual(response.chunks, [])
  assert.equal(snapshots.statistics.subscribers, 0); assert.equal(http.statistics.streams, 0)
  assert.equal(http.statistics.heartbeatActive, false)
  http.close(); snapshots.close()
})
test('a request exceeding the selected-scope ceiling refuses even when all identities are registered and unique', () => {
  const scopes = Array.from({ length: 33 }, (_, i) => `registered-${i}`)
  const snapshots = createPresentationSnapshots({ maxScopes: 48 }), http = createPresentationHttp({ snapshots, scopes })
  const response = new Response()
  http.middleware({ method: 'GET', url: '/api/presentation/v1/events?scopes=' + scopes.join(',') }, response)
  assert.equal(response.statusCode, 400); assert.equal(snapshots.statistics.scopes, 0)
  assert.equal(http.statistics.streams, 0); http.close(); snapshots.close()
})
test('independent presentation owners share one stream without changing their clocks, ordering or lifetimes', () => {
  const local = createPresentationSnapshots(), shade = createPresentationSnapshots({ maxScopes: 1, maxSubscribers: 1 })
  const sources = new Map([['shades', shade]])
  const http = createPresentationHttp({ snapshots: local, scopes: ['home', 'shades'], sources })
  sources.clear() // Caller changes cannot disconnect the bound owner.
  local.publish('home', value); shade.publish('shades', { ...value, data: { movementEnabled: false } })
  const original = JSON.parse(shade.read('shades')), response = new Response()
  http.middleware({ method: 'GET', url: '/api/presentation/v1/events?scopes=home,shades' }, response)
  const packets = () => response.chunks.map(chunk => JSON.parse(chunk.split('data: ')[1]))
  assert.deepEqual(packets()[1], original)
  assert.notEqual(packets()[0].epoch, packets()[1].epoch)
  shade.unavailable('shades')
  assert.equal(packets().at(-1).scope, 'shades'); assert.equal(packets().at(-1).status, 'unavailable')
  assert.equal(JSON.parse(local.read('home')).status, 'available')
  assert.equal(http.statistics.streams, 1)
  http.close()
  assert.equal(local.statistics.subscribers, 0); assert.equal(shade.statistics.subscribers, 0)
  assert.equal(http.statistics.heartbeatActive, false)
  assert.equal(JSON.parse(local.read('home')).status, 'available') // Transport owns no producer lifetime.
  local.close(); shade.close()
})
test('external source admission rejects unregistered or incomplete owners without allocating snapshots', () => {
  const snapshots = createPresentationSnapshots()
  for (const sources of [new Map([['unknown', snapshots]]), new Map([['home', {}]]), {}]) {
    assert.throws(() => createPresentationHttp({ snapshots, scopes: ['home'], sources }), /Invalid presentation sources/)
    assert.equal(snapshots.statistics.scopes, 0); assert.equal(snapshots.statistics.subscribers, 0)
  }
  snapshots.close()
})

test('station model stays server-side across GET and both event transports', () => {
  const snapshots = createPresentationSnapshots()
  const scope = 'station-status'
  const http = createPresentationHttp({ snapshots, scopes: [scope] })
  snapshots.publish(scope, { ...value, data: { station: { current: { sensor: 28.22 } }, display: { outdoorTemperature: '28°' } } })
  const internal = JSON.parse(snapshots.read(scope))
  for (const path of [scope, scope + '/events', 'events?scopes=' + scope]) {
    const res = new Response()
    http.middleware({ method: 'GET', url: '/api/presentation/v1/' + path }, res)
    const publicSnapshot = JSON.parse(res.body ?? res.chunks[0].split('data: ')[1])
    assert.deepEqual(publicSnapshot, { ...internal, data: { display: internal.data.display } })
    res.destroy()
  }
  assert.equal(JSON.parse(snapshots.read(scope)).data.station.current.sensor, 28.22)
  http.close(); snapshots.close()
})

test('station stream withdraws stale readings and reconnects to the current revision', () => {
  const scope = 'station-status'
  const snapshots = createPresentationSnapshots()
  const http = createPresentationHttp({ snapshots, scopes: [scope] })
  const open = () => {
    const response = new Response()
    http.middleware({ method: 'GET', url: '/api/presentation/v1/events?scopes=' + scope }, response)
    return response
  }
  const latest = response => JSON.parse(response.chunks.at(-1).split('data: ')[1])
  const publish = label => snapshots.publish(scope, { ...value, data: { station: { current: { sensor: 28 } }, display: { label } } })
  publish('28°')
  const first = open()
  const before = latest(first)
  snapshots.unavailable(scope)
  const offline = latest(first)
  assert.equal(offline.status, 'unavailable')
  assert.equal(offline.data, null)
  assert.ok(offline.revision > before.revision)
  first.destroy()
  const resumed = open()
  assert.deepEqual(latest(resumed), offline)
  publish('29°')
  const recovered = latest(resumed)
  assert.ok(recovered.revision > offline.revision)
  assert.deepEqual(recovered.data, { display: { label: '29°' } })
  resumed.destroy()
  assert.equal(snapshots.statistics.subscribers, 0)
  http.close(); snapshots.close()
})

test('forecast GET and SSE viewers reuse scheduled projections and do not start acquisition', async () => {
  const at = Date.parse('2026-01-16T09:31:00Z'), now = () => at
  const raw = await readFile(new URL('./fixtures/shared-state-fitted-weather-compact.json', import.meta.url), 'utf8')
  const core = await parseHouseholdState(raw, { nowMs: at })
  const detailScope = 'forecast-detail-0', scopes = ['forecast-daily', 'forecast-hourly', detailScope]
  const snapshots = createPresentationSnapshots({ now })
  const http = createPresentationHttp({ snapshots, scopes })
  let acquisitions = 0, projections = 0
  const producer = createForecastProducer({
    snapshots, now, additionalScopes: [detailScope],
    reader: { async read() { acquisitions++; return { core }; } },
    projectPresentation(input, options) {
      projections++
      return prepareForecastWithDetails(input, { ...options, sharedStateEnabled: true })
    },
    schedule: () => 0, cancel: () => {},
  })
  const fetchScope = scope => {
    const response = new Response()
    http.middleware({ method: 'GET', url: '/api/presentation/v1/' + scope }, response)
    return response.body
  }
  const subscribe = () => {
    const response = new Response()
    http.middleware({ method: 'GET', url: '/api/presentation/v1/events?scopes=' + scopes.join(',') }, response)
    return response
  }
  const streamWires = stream => stream.chunks.map(chunk => chunk.split('data: ')[1].trim())
  try {
    const cold = subscribe()
    assert.deepEqual(streamWires(cold), scopes.map(fetchScope))
    assert.ok(scopes.map(fetchScope).every(wire => JSON.parse(wire).status === 'unavailable'))
    assert.equal(acquisitions, 0)
    assert.equal(projections, 0)

    await producer.start()
    const prepared = scopes.map(fetchScope)
    assert.ok(prepared.every(wire => JSON.parse(wire).status === 'available'))
    assert.deepEqual(streamWires(cold).slice(-3), prepared)
    for (let i = 0; i < 8; i++) {
      const viewer = subscribe()
      assert.deepEqual(streamWires(viewer), prepared)
      assert.deepEqual(scopes.map(fetchScope), prepared)
      viewer.destroy()
    }
    assert.equal(acquisitions, 1)
    assert.equal(projections, 1)
    cold.destroy()
    assert.equal(snapshots.statistics.subscribers, 0)
  } finally {
    producer.close()
    http.close()
    snapshots.close()
  }
})

test('negotiated header renewal carries provenance and retains a full display update on change', () => {
  const scopes = ['connection-status', 'telemetry-alerts']
  const snapshots = createPresentationSnapshots()
  const http = createPresentationHttp({ snapshots, scopes })
  const open = compact => {
    const response = new Response()
    http.middleware({method:'GET',url:'/api/presentation/v1/events?scopes='+scopes.join(',')+'&compact='+compact},response)
    return response
  }
  try {
    const initial = { ...value, data:{label:'Prepared header', detail:'x'.repeat(1000)} }
    for (const scope of scopes) snapshots.publish(scope, initial)
    const next = open(4), previous = open(3)
    const updated = { ...initial, provenance:{ observedAt:71, origin:'server' } }
    for (const scope of scopes) snapshots.publish(scope, updated)
    for (const [index,scope] of scopes.entries()) {
      const renewed = next.chunks[2+index], full = previous.chunks[2+index]
      assert.match(renewed,/event: presentation-lease\n/)
      const frame = JSON.parse(renewed.split('data: ')[1])
      assert.equal(frame.scope,scope)
      assert.deepEqual(frame.provenance,updated.provenance)
      assert.equal(frame.validUntil,updated.validUntil)
      assert.equal(Object.hasOwn(frame,'data'),false)
      assert.match(full,/event: presentation\n/)
      assert(Buffer.byteLength(renewed)<Buffer.byteLength(full))
    }
    snapshots.publish('telemetry-alerts', { ...updated, data:{label:'Alert changed'} })
    assert.match(next.chunks.at(-1),/event: presentation\n/)
    assert.match(next.chunks.at(-1),/Alert changed/)
    snapshots.unavailable('telemetry-alerts')
    assert.match(next.chunks.at(-1),/"status":"unavailable"/)
  } finally {
    http.close()
    snapshots.close()
  }
})

test('mode 5 sends changed prepared control rows with their source envelope and reconnects in full', () => {
  const scope = 'controls', snapshots = createPresentationSnapshots()
  const http = createPresentationHttp({ snapshots, scopes: [scope] })
  const open = mode => {
    const response = new Response()
    http.middleware({ method: 'GET', url: '/api/presentation/v1/controls/events?compact=' + mode }, response)
    return response
  }
  const last = response => {
    const [, type, data] = response.chunks.at(-1).split('\n')
    return { type, snapshot: JSON.parse(data.slice(6)) }
  }
  try {
    const phases = { idle: { label: 'Idle', tone: 'muted' } }
    const initial = { ...value, data: { schema: 'controls', controls: [
      { id: 'loadA', label: 'First load', phases, preparedDetail: 'a'.repeat(600) },
      { id: 'loadB', label: 'Second load', phases, preparedDetail: 'b'.repeat(600) },
    ] } }
    snapshots.publish(scope, initial)
    const current = open(5), rollback = open(4)
    assert.equal(last(current).type, 'event: presentation')
    const changed = { ...initial.data.controls[1], label: 'Second load ready' }
    snapshots.publish(scope, { ...initial, data: { ...initial.data, controls: [initial.data.controls[0], changed] },
      provenance: { acquisition: { loadA: 37, loadB: 41 } } })
    const next = last(current), original = last(rollback)
    assert.equal(next.type, 'event: presentation-control-patch')
    assert.equal(original.type, 'event: presentation')
    assert.deepEqual(next.snapshot.controls, [original.snapshot.data.controls[1]])
    assert.deepEqual(next.snapshot.provenance, original.snapshot.provenance)
    assert.equal(next.snapshot.validUntil, original.snapshot.validUntil)
    assert(Buffer.byteLength(current.chunks.at(-1)) < Buffer.byteLength(rollback.chunks.at(-1)))
    const reconnect = open(5)
    assert.deepEqual(last(reconnect), original)
    const reordered = { ...initial, data: { ...initial.data, controls: [changed, initial.data.controls[0]] } }
    snapshots.publish(scope, reordered)
    assert.equal(last(current).type, 'event: presentation')
    snapshots.unavailable(scope, 'source-expired')
    assert.equal(last(current).type, 'event: presentation')
    assert.equal(last(current).snapshot.status, 'unavailable')
  } finally { http.close(); snapshots.close() }
})

test('Home, Energy and Earthship share exact live projections without resending unrelated sparklines', () => {
  const snapshots = createPresentationSnapshots()
  const sources = createHomeLiveSources(snapshots)
  const http = createPresentationHttp({ snapshots, scopes: ['home-live', ...sources.keys()], sources })
  const clocks = { acquiredAt: '2026-12-04T09:05:00Z', reconstruction: { recoveredPoints: 312 } }
  const points = [[1796385900000, 68], [1796386000000, null], [1796386100000, 68.1]]
  const tail = [[1796386100000, 68.1], [1796386200000, 68.1]]
  const spark = { points, tail, xAxis: { min: points[0][0], max: tail[1][0] } }
  const data = {
    earthship: { outdoorLabel: '42°' }, greywater: { accessibleLabel: 'Greywater idle' },
    energy: { socLabel: '86%' }, power: { solarLabel: '350 W' }, battery: { color: '#f66' },
    history: { indoor: { highLabel: '70°' }, gustLabel: '10', indoorSpark: spark },
  }
  const provenance = { history: { histories: { indoor: clocks } }, energy: { observation: 'selected BMS' } }
  function read(scope) {
    const response = new Response()
    http.middleware({ method: 'GET', url: '/api/presentation/v1/' + scope }, response, () => assert.fail('Route fell through'))
    assert.equal(response.statusCode, 200)
    return JSON.parse(response.body)
  }
  try {
    snapshots.publish('home-live', { ...value, data, provenance })
    const legacy = read('home-live')
    const metrics = read('home-metrics')
    const sparklines = read('home-sparklines')
    const energy = read('energy-live')
    const earthship = read('earthship-live')
    for (const view of [metrics, sparklines, energy, earthship]) {
      for (const key of ['epoch', 'revision', 'publishedAt', 'validUntil', 'status']) assert.equal(view[key], legacy[key])
    }
    assert.deepEqual(metrics.data, { greywater: data.greywater, power: data.power, battery: data.battery,
      history: { indoor: data.history.indoor, gustLabel: data.history.gustLabel } })
    assert.deepEqual(sparklines.data, { history: { indoorSpark: spark } })
    assert.deepEqual(legacy.data.history.indoorSpark, spark)
    assert.deepEqual(sparklines.provenance.history.histories.indoor, clocks)
    assert.deepEqual(energy.data, { energy: data.energy })
    assert.deepEqual(energy.provenance, { energy: provenance.energy })
    assert.deepEqual(earthship.data, { greywater: data.greywater, earthship: data.earthship })
    snapshots.unavailable('home-live')
    for (const scope of sources.keys()) assert.equal(read(scope).data, null)
  } finally {
    http.close()
    snapshots.close()
  }
})

test('sparkline tail updates retain exact points and send full snapshots on reconnect or a real series change', () => {
  const snapshots = createPresentationSnapshots()
  const sources = createHomeLiveSources(snapshots)
  const http = createPresentationHttp({ snapshots, scopes: ['home-live', ...sources.keys()], sources })
  const names = ['outdoorSpark', 'indoorSpark', 'pressureSpark']
  const before = [[1796385900000, 68], [1796386000000, null], [1796386100000, 68.1]]
  function publish(points, end, acquiredAt) {
    const history = Object.fromEntries(names.map(name => [name, { points, tail: [points.at(-1), [end, 68.1]],
      xAxis: { min: points[0][0], max: end }, displayId: name + end }]))
    const provenance = { history: { acquiredAt } }
    snapshots.publish('home-live', { ...value, data: { history }, provenance })
    return { history, provenance }
  }
  function open(mode) {
    const response = new Response()
    http.middleware({ method: 'GET', url: '/api/presentation/v1/home-sparklines/events?compact=' + mode }, response, () => assert.fail('Route fell through'))
    return response
  }
  function frame(response) {
    const raw = response.chunks.at(-1)
    return { type: raw.match(/^event: ([^\n]+)/m)[1], data: JSON.parse(raw.match(/^data: (.*)/m)[1]), bytes: Buffer.byteLength(raw) }
  }
  try {
    publish(before, 1796386200000, '2026-12-04T09:05:00Z')
    const compact = open(6)
    const legacy = open(5)
    assert.equal(frame(compact).type, 'presentation')
    const later = publish(before, 1796386300000, '2026-12-04T09:05:05Z')
    const tail = frame(compact)
    const full = frame(legacy)
    assert.equal(tail.type, 'presentation-sparkline-tail')
    assert.equal(full.type, 'presentation')
    assert(tail.bytes < full.bytes)
    assert.deepEqual(tail.data.provenance, later.provenance)
    for (const key of ['epoch', 'revision', 'publishedAt', 'validUntil']) assert.equal(tail.data[key], full.data[key])
    for (const name of names) {
      assert(!Object.hasOwn(tail.data.history[name], 'points'))
      assert.deepEqual({ ...tail.data.history[name], points: before }, later.history[name])
    }
    const second = open(6)
    assert.equal(frame(second).type, 'presentation')
    const changed = [...before, [1796386320000, 68.1]]
    publish(changed, 1796386330000, '2026-12-04T09:05:10Z')
    assert.deepEqual(frame(compact).data.data.history.indoorSpark.points, changed)
    snapshots.unavailable('home-live')
    assert.equal(frame(compact).type, 'presentation')
    assert.equal(frame(compact).data.status, 'unavailable')
  } finally {
    http.close()
    snapshots.close()
  }
})

test('shared weather projects only daily labels and one requested hourly day with the original stale and fresh clocks', () => {
  const snapshots = createPresentationSnapshots()
  const sources = createSharedWeatherSources(snapshots)
  const http = createPresentationHttp({ snapshots, scopes: ['shared-weather', ...sources.keys()], sources })
  const days = [
    { date: '2026-12-04', rainLabel: '0.15″', wind: { text: 'Wind 2–5 mph' }, hours: [{ label: '10 AM · 50°F' }] },
    { date: '2026-12-05', rainLabel: '', wind: { text: 'Wind 4–8 mph' }, hours: [{ label: '11 AM · 44°F' }] },
  ]
  const body = { ...value, data: { weather: { days, bundleId: 'original', issueLabel: 'Original issue' } } }
  function read(scope) {
    const response = new Response()
    http.middleware({ method: 'GET', url: '/api/presentation/v1/' + scope }, response, () => assert.fail('Route fell through'))
    assert.equal(response.statusCode, 200)
    return JSON.parse(response.body)
  }
  try {
    snapshots.publish('shared-weather', body)
    assert.deepEqual(read('shared-weather').data.weather.days, days)
    const summary = read('shared-weather-summary')
    assert.deepEqual(summary.data.weather.days, days.map(({ hours, ...day }, index) => ({
      ...day, hourlyScope: 'shared-weather-hour-' + index,
    })))
    const detail = read('shared-weather-hour-1')
    assert.deepEqual(detail.data, { date: days[1].date, bundleId: 'original', hours: days[1].hours })
    for (const key of ['epoch', 'revision', 'publishedAt', 'validUntil', 'status', 'provenance']) {
      assert.deepEqual(detail[key], summary[key])
    }
    snapshots.publishBatch([{ name: 'shared-weather', value: {
      historical: true, provenance: { issuedAt: 'original' },
      data: { ...body.data, lastForecastLabel: 'Last forecast' },
    } }])
    const stale = read('shared-weather-summary')
    const staleDetail = read('shared-weather-hour-1')
    assert.equal(stale.data.lastForecastLabel, 'Last forecast')
    assert.equal(stale.status, 'stale')
    assert.equal(staleDetail.status, 'stale')
    assert.equal(staleDetail.validUntil, null)
    assert.deepEqual(staleDetail.data, detail.data)
    assert.deepEqual(staleDetail.provenance, stale.provenance)
    snapshots.unavailable('shared-weather')
    assert.equal(read('shared-weather-summary').data, null)
    assert.equal(read('shared-weather-hour-1').data, null)
  } finally {
    http.close()
    snapshots.close()
  }
})

test('default subscriber capacity releases every partial forecast subscription and allows reconnect', () => {
  const scopes = ['forecast-daily', 'forecast-hourly', 'energy-forecast', 'storage-forecast', 'thermal-model']
  const snapshots = createPresentationSnapshots({ maxScopes: 48 })
  const http = createPresentationHttp({ snapshots, scopes })
  const open = () => {
    const response = new Response()
    http.middleware({ method: 'GET', url: '/api/presentation/v1/events?scopes=' + scopes.join(',') }, response)
    return response
  }
  try {
    for (const scope of scopes) snapshots.publish(scope, value)
    const clients = Array.from({ length: 12 }, open)
    assert(clients.every(client => !client.destroyed && client.chunks.length === 5))
    const refused = open()
    assert.equal(refused.statusCode, 503)
    assert.equal(refused.headers['Retry-After'], '5')
    assert.deepEqual(refused.chunks, [])
    assert.equal(http.statistics.streams, 12)
    assert.equal(snapshots.statistics.subscribers, 60)
    clients[0].destroy()
    const replacement = open()
    assert.equal(replacement.destroyed, false)
    assert.deepEqual(replacement.chunks, clients[1].chunks)
    assert.equal(snapshots.statistics.subscribers, 60)
    for (const client of [...clients.slice(1), replacement]) client.destroy()
    assert.equal(snapshots.statistics.subscribers, 0)
    assert.equal(http.statistics.streams, 0)
    assert.equal(http.statistics.heartbeatActive, false)
  } finally { http.close(); snapshots.close() }
})

test('critical measured header events survive stalled, failed and recovered forecast publication', async () => {
  let at = Date.parse('2026-01-16T09:31:00Z')
  const raw = await readFile(new URL('./fixtures/shared-state-fitted-weather-compact.json', import.meta.url), 'utf8')
  const core = await parseHouseholdState(raw, { nowMs: at })
  const timers = new Set()
  const options = { now: () => at, schedule(fn) { timers.add(fn); return fn }, cancel(fn) { timers.delete(fn) } }
  const snapshots = createPresentationSnapshots(options)
  const header = 'telemetry-alerts', daily = 'forecast-daily'
  const http = createPresentationHttp({ snapshots, scopes: [header, daily] })
  let soc = 13, comms = 'OK', device = '1'
  const reader = createTelemetryAlertReader({ now: options.now, itemReader: {
    async read(name) {
      const state = {
        BMS_Comms_Status: comms, BMS_DevicePresent: device,
        BMS_SOC_Evidence_JSON: JSON.stringify({
          version: 1, streamEpoch: '123e4567-e89b-42d3-a456-426614174000',
          observedAt: at, recordedAt: at, scaleObservedAt: at, validUntil: at + 120000,
          status: 'valid', reason: 'ok', soc,
        }),
      }[name] ?? 'NULL'
      return { acquiredAt: at, state }
    },
  } })
  const alerts = createTelemetryAlertProducer({ ...options, reader, snapshots })
  let fail, calls = 0
  const forecast = createForecastProducer({ ...options, snapshots,
    reader: { read() {
      if (++calls === 2) return new Promise((resolve, reject) => { fail = reject })
      return { core }
    } },
    projectPresentation: (input, opts) => prepareForecastWithDetails(input, { ...opts, sharedStateEnabled: true }),
  })
  const stream = new Response()
  const read = scope => JSON.parse(snapshots.read(scope))
  const expectCritical = id => {
    const wire = JSON.parse(stream.chunks.at(-1).split('data: ')[1])
    assert.deepEqual(wire, read(header))
    assert.equal(wire.status, 'available')
    for (const projection of [wire.data.full, wire.data.withoutFreshness]) {
      assert.equal(projection.winner.id, id)
      assert.equal(projection.winner.severity, 'critical')
    }
  }
  try {
    http.middleware({ method: 'GET', url: '/api/presentation/v1/telemetry-alerts/events' }, stream)
    await Promise.all([forecast.start(), alerts.start()])
    assert.equal(read(daily).status, 'available')
    assert.notEqual(read(header).data.full.winner?.id, 'battery-soc-critical')
    const stalled = forecast.refresh()
    await Promise.resolve()
    assert.equal(typeof fail, 'function')
    at += 1000
    soc = 12
    await alerts.refresh()
    expectCritical('battery-soc-critical')
    assert.equal(read(header).provenance.socRecordedAt, at)
    const critical = snapshots.read(header)
    fail(Error('publisher unavailable'))
    await stalled
    assert.equal(read(daily).status, 'unavailable')
    assert.equal(snapshots.read(header), critical)
    at += 1000
    comms = 'FAULT'
    await alerts.refresh()
    expectCritical('battery-comms-critical')
    at += 1000
    comms = 'OK'
    device = '0'
    await alerts.refresh()
    expectCritical('battery-device-critical')
    await forecast.refresh()
    assert.equal(read(daily).status, 'available')
    expectCritical('battery-device-critical')
    at += 1000
    device = '1'
    soc = 13
    await alerts.refresh()
    assert.doesNotMatch(snapshots.read(header), /battery-(device|comms|soc)-critical/)
    assert.equal(calls, 3)
  } finally {
    stream.destroy()
    http.close()
    alerts.close()
    reader.close()
    forecast.close()
    assert.equal(snapshots.statistics.subscribers, 0)
    snapshots.close()
    assert.equal(timers.size, 0)
  }
})
