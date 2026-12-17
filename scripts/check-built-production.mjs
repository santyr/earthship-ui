import assert from 'node:assert/strict'
import { createServer } from 'node:http'
import { createHash } from 'node:crypto'
import { resolve } from 'node:path'
import { createProductionServer } from '../src/server/productionServer.js'

// Functional check against isolated loopback listeners. Upstream is deliberately
// unavailable; no equipment/command request is made and no live listener moves.
const [directory, sharedMode, releaseMode = 'maintenance'] = process.argv.slice(2)
if (!directory || !['true', 'false'].includes(sharedMode)) throw Error('Usage: check-built-production.mjs DIST SHARED_MODE [RELEASE_MODE]')
const upstream = createServer((_req, res) => { res.writeHead(503); res.end() })
await new Promise(resolve => upstream.listen(0, '127.0.0.1', resolve))
let runtime
try {
  runtime = await createProductionServer({ distDirectory: resolve(directory), upstream: `http://127.0.0.1:${upstream.address().port}`, releaseMode, sharedStateEnabled: sharedMode === 'true' })
  await new Promise(resolve => runtime.server.listen(0, '127.0.0.1', resolve))
  const base = `http://127.0.0.1:${runtime.server.address().port}`
  const response = await fetch(base), html = await response.text()
  assert.equal(response.status, 200)
  assert.ok(!html.includes('/@vite/client')); assert.ok(!html.includes('/src/main.js'))
  const assets = [...html.matchAll(/(?:src|href)="(\/assets\/[^\"]+)"/g)].map(match => match[1])
  assert.ok(assets.length >= 2)
  const checks = []
  for (const path of assets) {
    const response = await fetch(base + path), bytes = Buffer.from(await response.arrayBuffer())
    assert.equal(response.status, 200)
    checks.push({ path, status: response.status, bytes: bytes.length, sha256: createHash('sha256').update(bytes).digest('hex'), contentType: response.headers.get('content-type') })
  }
  for (const [path, status] of [['/@vite/client', 404], ['/src/main.js', 404], ['/api/shades-installation', 200], ['/rest/rules', 403], ['/api/presentation/v1/forecast-daily', 200]]) {
    const response = await fetch(base + path); await response.arrayBuffer()
    assert.equal(response.status, status, path); checks.push({ path, status })
  }
  console.log(JSON.stringify({ at: new Date().toISOString(), scope: 'temporary loopback production server with unavailable fake OpenHAB; no live deployment', releaseMode: runtime.releaseMode, sharedStateEnabled: runtime.sharedStateEnabled, checks }, null, 2))
} finally {
  await runtime?.close()
  await new Promise(resolve => { upstream.close(resolve); upstream.closeAllConnections() })
}
