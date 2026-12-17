import { test } from 'node:test'
import assert from 'node:assert/strict'
import { mkdtemp, mkdir, writeFile, symlink, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { createServer, request } from 'node:http'
import { createStaticAssets } from '../src/server/staticAssets.js'
import { createMiddlewareStack } from '../src/server/middlewareStack.js'

test('built assets support GET/HEAD; source, missing APIs, traversal and symlinks stay inaccessible', async t => {
  const base = await mkdtemp(join(tmpdir(), 'earthship-static-'))
  t.after(() => rm(base, { recursive: true, force: true }))
  const dist = join(base, 'dist'); await mkdir(dist)
  await writeFile(join(dist, 'index.html'), '<main>Built</main>')
  await writeFile(join(dist, 'config.json'), '{"openhabUrl":""}')
  await writeFile(join(base, 'private.json'), '{"secret":true}')
  await symlink(join(base, 'private.json'), join(dist, 'linked.json'))
  await symlink(base, join(dist, 'outside'))
  const app = createMiddlewareStack(); app.use(await createStaticAssets(dist))
  const server = createServer(app)
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve))
  t.after(() => new Promise(resolve => { server.close(resolve); server.closeAllConnections() }))
  async function get(path, method = 'GET') {
    return new Promise((resolve, reject) => {
      const req = request({ host: '127.0.0.1', port: server.address().port, path, method }, res => {
        let body = ''; res.on('data', data => { body += data }); res.on('end', () => resolve({ status: res.statusCode, headers: res.headers, body }))
      }); req.on('error', reject); req.end()
    })
  }
  assert.equal((await get('/')).body, '<main>Built</main>')
  const head = await get('/', 'HEAD'); assert.equal(head.status, 200); assert.equal(head.body, ''); assert.equal(head.headers['content-length'], '18')
  assert.equal((await get('/config.json?v=1')).status, 200)
  for (const path of ['/src/main.js', '/@vite/client', '/api/missing', '/../private.json', '/%2e%2e/private.json', '/linked.json', '/outside/private.json', '/.env', '/missing.js']) {
    const result = await get(path); assert.equal(result.status, 404, path); assert.equal(result.body.includes('secret'), false)
  }
  assert.equal((await get('/%xx')).status, 400)
  assert.equal((await get('/', 'POST')).status, 404)
})

test('startup requires a built regular index', async t => {
  const base = await mkdtemp(join(tmpdir(), 'earthship-static-invalid-'))
  t.after(() => rm(base, { recursive: true, force: true }))
  await assert.rejects(createStaticAssets(base))
  await writeFile(join(base, 'other.html'), 'x'); await symlink(join(base, 'other.html'), join(base, 'index.html'))
  await assert.rejects(createStaticAssets(base), /Built index/)
})
