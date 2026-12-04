import { test } from 'node:test'
import assert from 'node:assert/strict'
import { createServer, request } from 'node:http'
import { createRestProxy } from '../src/server/restProxy.js'
import { createMiddlewareStack } from '../src/server/middlewareStack.js'
const listen = server => new Promise(resolve => server.listen(0, '127.0.0.1', resolve))
const stop = server => new Promise(resolve => { server.close(resolve); server.closeAllConnections() })
function get(server, path, options = {}) {
  return new Promise((resolve, reject) => {
    const req = request({ hostname: '127.0.0.1', port: server.address().port, path, ...options }, res => {
      let body = ''; res.on('data', chunk => { body += chunk }); res.on('end', () => resolve({ status: res.statusCode, body }))
    }); req.on('error', reject); req.end()
  })
}
test('REST forwards authorized reads and server credentials, blocks policy and raw Things', async t => {
  const received = []
  const upstream = createServer((req, res) => { received.push({ url: req.url, authorization: req.headers.authorization, cookie: req.headers.cookie }); res.end('ok') })
  await listen(upstream); t.after(() => stop(upstream))
  const proxy = createRestProxy({ upstream: `http://127.0.0.1:${upstream.address().port}`, authorization: 'Basic server-only' })
  t.after(() => proxy.close())
  const app = createMiddlewareStack(); app.use(proxy.middleware)
  const server = createServer(app); await listen(server); t.after(() => stop(server))
  assert.equal((await get(server, '/rest/items?recursive=false', { headers: { authorization: 'client', cookie: 'private' } })).body, 'ok')
  assert.deepEqual(received, [{ url: '/rest/items?recursive=false', authorization: 'Basic server-only', cookie: undefined }])
  for (const path of ['/rest/things', '/rest/things/id', '/rest/rules', '/rest/services']) assert.equal((await get(server, path)).status, 403)
  assert.equal((await get(server, '/rest/items/Unknown', { method: 'POST' })).status, 403)
  assert.equal(received.length, 1)
})
test('SSE streams immediately, caps connections, and releases upstream on disconnect', async t => {
  let upstreamClosed
  const closed = new Promise(resolve => { upstreamClosed = resolve })
  const upstream = createServer((_req, res) => { res.writeHead(200, { 'Content-Type': 'text/event-stream' }); res.write('data: ready\n\n'); res.once('close', upstreamClosed) })
  await listen(upstream); t.after(() => stop(upstream))
  const proxy = createRestProxy({ upstream: `http://127.0.0.1:${upstream.address().port}`, maxConnections: 1 })
  t.after(() => proxy.close())
  const app = createMiddlewareStack(); app.use(proxy.middleware)
  const server = createServer(app); await listen(server); t.after(() => stop(server))
  const stream = await new Promise((resolve, reject) => {
    const req = request({ hostname: '127.0.0.1', port: server.address().port, path: '/rest/events' }, res => res.once('data', chunk => resolve({ req, res, text: String(chunk) })))
    req.on('error', reject); req.end()
  })
  assert.equal(stream.text, 'data: ready\n\n'); assert.equal(proxy.activeConnections, 1)
  assert.equal((await get(server, '/rest/items')).status, 503)
  stream.res.destroy(); stream.req.destroy(); await closed
  assert.equal(proxy.activeConnections, 0)
})
