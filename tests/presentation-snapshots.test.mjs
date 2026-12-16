import { test } from 'node:test'
import assert from 'node:assert/strict'
import { createPresentationSnapshots } from '../src/server/presentation/snapshots.js'
function fixture(options = {}) {
  let time = 1000, callback
  const owner = createPresentationSnapshots({ now: () => time, schedule(fn) { callback = fn; return 1 }, cancel() { callback = null }, ...options })
  return { owner, advance(value) { time = value; callback?.() } }
}
const value = { data: { label: '72 °F' }, provenance: { source: 'original' }, validUntil: new Date(2000).toISOString() }
test('shared serialized snapshots suppress unchanged updates and expire without client activity', () => {
  const { owner, advance } = fixture(); const received = []
  const stop = owner.subscribe('weather', wire => received.push(JSON.parse(wire)))
  owner.publish('weather', value); owner.publish('weather', value)
  assert.equal(received.length, 2); assert.equal(received[1].revision, 2)
  value.data.label = 'mutated'; assert.equal(JSON.parse(owner.read('weather')).data.label, '72 °F'); value.data.label = '72 °F'
  advance(2000)
  assert.equal(received.length, 3); assert.equal(received[2].status, 'unavailable'); assert.equal(received[2].data, null)
  stop(); assert.equal(owner.statistics.subscribers, 0); owner.close(); assert.equal(owner.statistics.timerActive, false)
})
test('failed projections withdraw previous success and bounds prevent retained growth', () => {
  const { owner } = fixture({ maxScopes: 1, maxBytes: 1024, maxSubscribers: 1 })
  owner.publish('home', value)
  assert.throws(() => owner.publish('home', { ...value, data: 'x'.repeat(2048) }), /payload bound/)
  assert.equal(JSON.parse(owner.read('home')).status, 'unavailable')
  assert.throws(() => owner.read('other'), /scope bound/)
  const stop = owner.subscribe('home', () => {})
  assert.throws(() => owner.subscribe('home', () => {}), /subscriber bound/)
  stop(); owner.close(); assert.throws(() => owner.read('home'), /closed/)
})
test('expiry retains original provenance/deadline and obsolete async results cannot revive a scope', () => {
  const { owner, advance } = fixture()
  const old = owner.begin('weather')
  const current = owner.begin('weather')
  owner.publish('weather', value, current)
  assert.equal(owner.publish('weather', { ...value, data: { label: 'old' } }, old), false)
  assert.equal(owner.unavailable('weather', 'source-unavailable', old), false)
  advance(2000)
  const expired = JSON.parse(owner.read('weather'))
  assert.deepEqual(expired.provenance, value.provenance)
  assert.equal(expired.validUntil, value.validUntil)
  assert.equal(expired.status, 'unavailable')
  assert.equal(expired.data, null)
  owner.close()
})
test('late unsubscribe after close does not corrupt subscriber accounting', () => {
  const { owner } = fixture(); const stop = owner.subscribe('home', () => {})
  owner.close(); stop(); stop(); assert.equal(owner.statistics.subscribers, 0)
})

test('subscription rechecks the bound after synchronous expiry listeners run', () => {
  let clock = 1000
  const { owner } = fixture({ now: () => clock, maxSubscribers: 2 })
  owner.publish('weather', value)
  let stopNested
  const stopWeather = owner.subscribe('weather', wire => {
    if (JSON.parse(wire).status === 'unavailable') {
      stopNested = owner.subscribe('energy', () => {})
    }
  })
  clock = 2000
  assert.throws(() => owner.subscribe('home', () => {}), /subscriber bound/)
  assert.equal(typeof stopNested, 'function')
  assert.equal(owner.statistics.subscribers, 2)
  stopNested()
  stopWeather()
  owner.close()
})

test('a listener removed before delivery is skipped and a self-disposing failure counts once', () => {
  const { owner } = fixture({ maxSubscribers: 2 })
  let stopPrimary, stopSecondary, secondaryCalls = 0
  stopPrimary = owner.subscribe('weather', wire => {
    if (JSON.parse(wire).status !== 'available') return
    stopSecondary()
    stopPrimary()
    throw Error('closed response')
  })
  stopSecondary = owner.subscribe('weather', () => { secondaryCalls++ })
  owner.publish('weather', value)
  assert.equal(secondaryCalls, 1, 'the removed subscriber only received its initial view')
  assert.equal(owner.statistics.subscribers, 0)
  owner.close()
})

test('a retired callback cannot remove a replacement subscription using the same listener', () => {
  const { owner } = fixture({ maxSubscribers: 1 })
  let stopOriginal, stopReplacement, replaced = false
  function listener(wire) {
    if (JSON.parse(wire).status !== 'available' || replaced) return
    replaced = true
    stopOriginal()
    stopReplacement = owner.subscribe('weather', listener)
    throw Error('original request closed')
  }
  stopOriginal = owner.subscribe('weather', listener)
  owner.publish('weather', value)
  stopOriginal()
  assert.equal(owner.statistics.subscribers, 1)
  stopReplacement()
  assert.equal(owner.statistics.subscribers, 0)
  owner.close()
})

test('expiry cannot attach a listener after synchronous owner shutdown', () => {
  let clock = 1000, seen = false
  const { owner } = fixture({ now: () => clock })
  owner.publish('weather', value)
  owner.subscribe('weather', wire => {
    if (JSON.parse(wire).status === 'unavailable') owner.close()
  })
  clock = 2000
  assert.throws(() => owner.subscribe('home', () => { seen = true }), /closed/)
  assert.equal(seen, false)
  assert.deepEqual(owner.statistics, { scopes: 0, subscribers: 0, timerActive: false, closed: true })
})

test('a first delivery that closes the owner and throws leaves zero subscribers', () => {
  const { owner } = fixture()
  assert.throws(() => owner.subscribe('home', () => {
    owner.close()
    throw Error('closed response')
  }), /closed response/)
  assert.equal(owner.statistics.subscribers, 0)
})

test('renewal installs its deadline before synchronous subscriber reads at the old expiry boundary', () => {
  let clock = 1000, timer
  const owner = createPresentationSnapshots({now:()=>clock,schedule(fn){timer=fn;return 1},cancel(){timer=null}})
  owner.publish('weather',value)
  const observed=[]
  const stop=owner.subscribe('weather',wire=>{
    const notification=JSON.parse(wire)
    observed.push({notification,read:JSON.parse(owner.read('weather'))})
  })
  // The timer has not fired yet. A new publication can arrive in the same
  // event-loop turn as the old deadline, and its subscriber can read any scope.
  clock=2000
  owner.publish('weather',{...value,data:{label:'new prepared value'},validUntil:new Date(3000).toISOString()})
  assert.equal(observed.length,2)
  assert.deepEqual(observed[1].read,observed[1].notification)
  assert.equal(observed[1].read.status,'available');assert.equal(observed[1].read.data.label,'new prepared value')
  clock=3000;timer()
  assert.equal(observed.at(-1).notification.status,'unavailable')
  stop();owner.close()
})

test('batch publication rejects superseded generations and isolates out-of-bounds payloads', () => {
  const { owner } = fixture({ maxBytes: 1024 })
  const old = owner.begin('weather')
  owner.begin('weather')
  const energy = owner.begin('energy')
  assert.equal(owner.publishBatch([{ name: 'energy', value, generation: energy },
    { name: 'weather', value, generation: old }]), false)
  assert.equal(JSON.parse(owner.read('energy')).status, 'unavailable')
  owner.publishBatch([{ name: 'energy', value, generation: energy },
    { name: 'weather', value: { ...value, data: 'x'.repeat(2048) } }])
  assert.equal(JSON.parse(owner.read('energy')).status, 'available')
  assert.equal(JSON.parse(owner.read('weather')).reason, 'invalid-presentation')
  owner.close()
})

test('a decision deadline reached during batch serialization is never published as available', () => {
  let time = 1000
  const { owner } = fixture({ now: () => time })
  owner.publishBatch([{ name: 'weather', value }, { name: 'energy', value }])
  const received = []
  const stop = owner.subscribe('weather', wire => received.push(JSON.parse(wire)))
  const crossed = { ...value, data: { toJSON() { time = 1500; return { period: 'before' } } },
    validUntil: new Date(1500).toISOString() }
  const nextEnergy = { ...value, data: { period: 'new' } }
  assert.equal(owner.publishBatch([{ name: 'weather', value: crossed }, { name: 'energy', value: nextEnergy }],
    { retryOnExpiry: true }), null)
  assert.equal(received.length, 1)
  assert.deepEqual(JSON.parse(owner.read('energy')).data, value.data)

  time = 1400
  assert.equal(owner.publishBatch([{ name: 'weather', value: crossed }, { name: 'energy', value: nextEnergy }]), true)
  assert.deepEqual(received.map(view => view.status), ['available', 'unavailable'])
  assert.deepEqual(JSON.parse(owner.read('energy')).data, nextEnergy.data)
  stop(); owner.close()
})

test('a due forecast can retain its last display when expiry reprojection fails', () => {
  let clock = 1000
  const { owner } = fixture({ now: () => clock })
  owner.publish('weather', value)
  owner.publish('thermal-model', value)
  const provenance = { issuedAt: new Date(500).toISOString(), sourceValidUntil: new Date(2000).toISOString() }
  const retained = { historical: true, provenance, data: { label: 'Last forecast' } }
  owner.refreshOnExpiry(['weather', 'thermal-model'], () => { throw Error('Projection failed') }, {
    expiredFallback: name => name === 'weather' ? retained : null,
  })
  clock = 2000
  const weather = JSON.parse(owner.read('weather'))
  assert.equal(weather.status, 'stale')
  assert.equal(weather.validUntil, null)
  assert.deepEqual(weather.data, retained.data)
  assert.deepEqual(weather.provenance, provenance)
  assert.equal(JSON.parse(owner.read('thermal-model')).status, 'unavailable')
  owner.close()
})

test('disjoint expiry owners refresh once per batch and never share a historical fallback', () => {
  const { owner, advance } = fixture({ maxScopes: 3 })
  let weather = 0, home = 0
  const stop = owner.refreshOnExpiry(['weather', 'thermal-model'], () => {
    weather++
    throw Error('projection failed')
  }, { expiredFallback: name => name === 'weather' ? { historical: true, data: value.data, provenance: value.provenance } : null })
  assert.throws(() => owner.refreshOnExpiry(['thermal-model', 'home-live'], () => {}))
  const off = owner.refreshOnExpiry(['home-live'], () => { home++ })
  assert.throws(() => owner.refreshOnExpiry(['extra'], () => {}))
  for (const scope of ['weather', 'home-live', 'thermal-model']) owner.publish(scope, value)
  advance(2000)
  assert.equal(JSON.parse(owner.read('weather')).status, 'stale')
  assert.equal(JSON.parse(owner.read('thermal-model')).status, 'unavailable')
  assert.equal(JSON.parse(owner.read('home-live')).status, 'unavailable')
  assert.equal(weather, 1)
  assert.equal(home, 1)
  off()
  const unsub = owner.refreshOnExpiry(['home-live'], () => {})
  off()
  assert.throws(() => owner.refreshOnExpiry(['home-live'], () => {}))
  stop(); unsub(); owner.close()
  assert.throws(() => owner.refreshOnExpiry(['home-live'], () => {}))
})

test('a synchronous subscriber can read another due scope without withdrawing a refreshed value', () => {
  const { owner, advance } = fixture()
  const next = { ...value, validUntil: new Date(3000).toISOString() }
  const calls = []
  owner.refreshOnExpiry(['home-live'], () => { calls.push('home'); owner.publish('home-live', next) })
  owner.refreshOnExpiry(['weather'], () => { calls.push('weather'); owner.publish('weather', next) })
  owner.publish('home-live', value)
  owner.publish('weather', value)
  const seen = []
  const unsubscribe = owner.subscribe('home-live', () => seen.push(JSON.parse(owner.read('weather')).status))
  advance(2000)
  assert.deepEqual(calls, ['home', 'weather'])
  assert.deepEqual(seen, ['available', 'available'])
  unsubscribe()
  owner.close()
})
