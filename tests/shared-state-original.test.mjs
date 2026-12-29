import assert from 'node:assert/strict'
import { EventEmitter } from 'node:events'
import { chmod, mkdtemp, readFile, rename, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import test from 'node:test'
import { householdObservationPlugin, readObservation } from '../src/lib/household/observationServer.js'
import { HOUSEHOLD_STATE_MAX_BYTES, parseHouseholdState } from '../src/lib/household/state.js'
import { createSharedStateReader } from '../src/server/presentation/sharedStateReader.js'

const raw = await readFile(new URL('./fixtures/shared-state-forecast.json', import.meta.url), 'utf8')
const state = JSON.parse(raw)
const now = () => Date.parse(state.published_at) + 100

function route(path, reader) {
  let serve
  const plugin = householdObservationPlugin({ sharedStateEnabled: true, householdStatePath: path,
    sharedStateReader: reader, now })
  plugin.configureServer({ middlewares: { use(handler) { serve = handler } } })
  return async (method = 'GET', suffix = '') => {
    const headers = {}
    let code, text
    await serve({ method, url: '/api/household-state' + suffix }, {
      setHeader(name, value) { headers[name] = value },
      writeHead(status) { code = status; return this },
      end(body) { text = body },
    }, () => assert.fail('shared route was not owned'))
    assert.equal(headers['Cache-Control'], 'no-store')
    return { code, text }
  }
}

test('simultaneous state GETs and presentation share one validation and return exact original bytes', async t => {
  const dir = await mkdtemp(join(tmpdir(), 'shared-read-'))
  const path = join(dir, 'current.json')
  await writeFile(path, raw, { mode: 0o600 })
  let validations = 0, reads = 0
  const reader = createSharedStateReader({ path, now,
    async read(...args) { reads++; return readObservation(...args) },
    async validate(...args) { validations++; return parseHouseholdState(...args) },
  })
  t.after(async () => { reader.close(); await rm(dir, { recursive: true, force: true }) })
  const get = route(path, reader)
  assert.equal((await get('POST')).code, 405)
  assert.equal((await get('GET', '?model=other')).code, 400)
  assert.equal(reads, 0)
  const requests = Array.from({ length: 24 }, () => get())
  // A request must acquire the input even before any presentation consumer joins.
  await Promise.resolve()
  assert.equal(reads, 1)
  const parsed = reader.read()
  for (const response of await Promise.all(requests)) {
    assert.equal(response.code, 200)
    assert.ok(response.text === raw)
  }
  assert.equal((await parsed).state_id, state.state_id)
  assert.equal(reads, 1)
  assert.equal(validations, 1)
  // Simulate an absent watcher. Direct GET cannot reuse a prior good result.
  for (const invalid of ['{}', ' '.repeat(HOUSEHOLD_STATE_MAX_BYTES + 1)]) {
    await writeFile(join(dir, 'new'), invalid, { mode: 0o600 })
    await rename(join(dir, 'new'), path)
    const [a, b] = await Promise.all([get(), get()])
    assert.deepEqual(a, { code: 503, text: '{"status":"unavailable"}' })
    assert.deepEqual(b, a)
    assert.equal(reader.statistics.cached, false)
  }
  assert.equal(reads, 3)
  assert.equal(validations, 2)
  await writeFile(path, raw)
  assert.equal((await get()).code, 200)
  assert.equal(reads, 4)
  assert.equal(validations, 3)
  // A later request must recheck file custody even inside the acquisition cache lifetime.
  await chmod(path, 0o640)
  assert.deepEqual(await get(), { code: 503, text: '{"status":"unavailable"}' })
  assert.equal(reader.statistics.cached, false)
  assert.equal(validations, 3)
  await chmod(path, 0o600)
  assert.equal((await get()).text, raw)
  assert.equal(validations, 4)
})

test('direct GET joins the single replacement read, preserving old and new wire identities', async t => {
  let notify, release, reads = 0
  const events = new EventEmitter()
  events.close = () => {}
  const reader = createSharedStateReader({ now,
    watch(dir, options, fn) { notify = fn; return events },
    async read(file, at, accept) {
      const wire = ++reads === 1 ? 'first' : 'second'
      if (reads === 1) await new Promise(resolve => { release = resolve })
      await accept(wire)
      return wire
    },
    validate: label => Object.freeze({ label }),
  })
  reader.onChange(() => {})
  t.after(() => reader.close())
  const get = route('/absent', reader)
  const before = get()
  await new Promise(resolve => setImmediate(resolve))
  assert.equal(reads, 1)
  notify('rename', 'current.json')
  const next = reader.read()
  const after = Array.from({ length: 20 }, () => get())
  assert.equal(reads, 1)
  release()
  assert.equal((await before).text, 'first')
  assert.equal((await next).label, 'second')
  for (const response of await Promise.all(after)) assert.equal(response.text, 'second')
  assert.equal(reads, 2)
})

test('failed and closed reads cannot strand requests or publish prior state', async () => {
  let available = false, close
  const reader = createSharedStateReader({
    read: (file, at, accept) => {
      if (!available) throw Error('private read failure')
      return new Promise(resolve => { close = async () => { await accept('held'); resolve('held') } })
    },
    validate: label => ({ label }),
  })
  const get = route('/absent', reader)
  const unavailable = { code: 503, text: '{"status":"unavailable"}' }
  assert.deepEqual(await get(), unavailable)
  assert.equal(reader.statistics.pending, false)
  available = true
  const request = get()
  await new Promise(resolve => setImmediate(resolve))
  assert.equal(reader.statistics.pending, true)
  reader.close()
  await close()
  assert.deepEqual(await request, unavailable)
  assert.deepEqual(await get(), unavailable)
  assert.deepEqual(reader.statistics, { closed: true, cached: false, pending: false })
})

test('one failed acquisition still releases the queued replacement and all listeners', async t => {
  let change, fail, reads = 0, closes = 0
  const events = new EventEmitter()
  events.close = () => { closes++ }
  const reader = createSharedStateReader({ now,
    watch(dir, options, fn) {
      events.on('change', fn)
      change = (...args) => events.emit('change', ...args)
      return events
    },
    async read(file, at, accept) {
      if (++reads === 1) await new Promise((resolve, reject) => { fail = reject })
      await accept('replacement')
      return 'replacement'
    },
    validate: label => Object.freeze({ label }),
  })
  t.after(() => reader.close())
  const stop = reader.onChange(() => {})
  const get = route('/absent', reader)
  const old = get()
  await new Promise(resolve => setImmediate(resolve))
  change('rename', 'current.json')
  const after = get()
  change('change', 'current.json')
  const next = reader.read()
  assert.equal(reader.read(), next)
  fail(Error('read invalidated'))
  assert.equal((await old).code, 503)
  assert.equal((await after).text, 'replacement')
  assert.equal((await next).label, 'replacement')
  assert.equal(reads, 2)
  stop()
  reader.close()
  assert.equal(closes, 1)
  assert.equal(events.listenerCount('error'), 0)
  assert.equal(events.listenerCount('change'), 0)
  assert.deepEqual(reader.statistics, { closed: true, cached: false, pending: false })
})
