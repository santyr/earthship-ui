import { test } from 'node:test'
import assert from 'node:assert/strict'
import { EventEmitter } from 'node:events'
import { createMiddlewareStack, attachHouseholdMiddleware } from '../src/server/middlewareStack.js'

function response() {
  return { headers: {}, setHeader(k, v) { this.headers[k] = v }, end(body) { this.body = body; this.writableEnded = true }, destroy() { this.destroyed = true } }
}
test('mounts preserve query, isolate path siblings, and restore URL for subsequent owners', () => {
  const app = createMiddlewareStack(), seen = []
  app.use('/api/shades', (req, _res, next) => { seen.push([req.url, req.originalUrl]); next(); next() })
  app.use((req, res) => { seen.push(req.url); res.end('ok') })
  app({ url: '/api/shades?view=1' }, response())
  assert.deepEqual(seen, [['/?view=1', '/api/shades?view=1'], '/api/shades?view=1'])
  seen.length = 0
  app({ url: '/api/shades-other' }, response())
  assert.deepEqual(seen, ['/api/shades-other'])
})
test('async failures end with generic error without exposing private exception text', async () => {
  const app = createMiddlewareStack(), res = response()
  app.use(async () => { throw Error('private token') })
  app({ url: '/' }, res)
  await new Promise(resolve => setImmediate(resolve))
  assert.equal(res.statusCode, 500)
  assert.equal(res.body.includes('private token'), false)
})
test('streaming middleware owns response until it closes without fallthrough', () => {
  const app = createMiddlewareStack(), res = response()
  let stream
  app.use('/events', (_req, response) => { stream = response; response.headersSent = true })
  app.use(() => { throw Error('must not fall through') })
  app({ url: '/events' }, res)
  assert.equal(stream, res)
  assert.equal(res.writableEnded, undefined)
})
test('all private-root validation precedes mounting, and shutdown runs once', async () => {
  const events = [], httpServer = new EventEmitter(), middlewares = createMiddlewareStack()
  const plugins = [1, 2].map(id => ({
    configResolved() { events.push('validate' + id) },
    configureServer(server) { assert.equal(server.httpServer, httpServer); events.push('mount' + id); return () => events.push('after' + id) },
    closeBundle() { events.push('close' + id) },
  }))
  const runtime = await attachHouseholdMiddleware({ plugins, config: {}, middlewares, httpServer })
  assert.deepEqual(events, ['validate1', 'validate2', 'mount1', 'mount2', 'after1', 'after2'])
  await runtime.close(); httpServer.emit('close')
  assert.deepEqual(events.slice(6), ['close1', 'close2'])
})
test('invalid private configuration refuses mounting and cleans up created owners', async () => {
  let mounts = 0, closes = 0
  await assert.rejects(attachHouseholdMiddleware({ plugins: [{
    configResolved() { throw Error('invalid private root') },
    configureServer() { mounts++ }, closeBundle() { closes++ },
  }], config: {}, middlewares: createMiddlewareStack(), httpServer: new EventEmitter() }), /invalid private root/)
  assert.equal(mounts, 0); assert.equal(closes, 1)
})
