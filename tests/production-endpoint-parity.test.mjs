import { test } from 'node:test'
import assert from 'node:assert/strict'
import { createServer, request } from 'node:http'
import { mkdtemp, mkdir, writeFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { createServer as createViteServer } from 'vite'
import { householdMiddlewarePlugins } from '../src/server/householdMiddleware.js'
import { householdObservationPlugin } from '../src/lib/household/observationServer.js'
import { householdAdvicePlugin } from '../src/lib/household/adviceServer.js'
import { createProductionServer } from '../src/server/productionServer.js'
import { buildIdentity } from '../src/server/buildIdentity.js'
import { RELEASE_MODES } from '../src/lib/releaseMode.js'
import { observation, AT } from './fixtures/household-observation.js'

// These are the fixed observation routes in the selected household runtime.
// The test exercises the actual owners through Vite's Connect host and the
// production adapter. Every path uses private disposable files, never live data.
const observations = [
  ['household-state', 'householdStatePath'],
  ['weather-sensitivity', 'weatherSensitivityPath'],
  ['weather-production', 'weatherProductionPath'],
  ['weather-rain-shadow', 'weatherRainPath'],
  ['weather-marginals', 'weatherMarginalsPath'],
  ['weather-capabilities', 'weatherCapabilitiesPath'],
  ['daily-pv-performance', 'pvPerformanceCachePath'],
  ['daily-pv-potential', 'dailyPvCachePath'],
  ['household-chronological-summary', 'chronologicalCachePath'],
  ['household-observation', 'cachePath'],
  ['household-captured-pv-performance', 'capturedPvCachePath'],
  ['household-battery-performance', 'batteryCachePath'],
  ['household-energy-observation', 'energyCachePath'],
  ['household-energy-performance', 'energyPerformanceCachePath'],
  ['household-calibrated-energy-observation', 'calibratedCachePath'],
  ['household-calibrated-energy-performance', 'calibratedPerformanceCachePath'],
  ['household-profiled-energy-observation', 'profiledCachePath'],
  ['household-profiled-energy-performance', 'profiledPerformanceCachePath'],
]
const adviceReads = [
  ['household-advice', 503], ['household-advice-feedback', 200],
  ['household-advice-state', 200], ['household-advice-context', 200],
  ['household-shade-observations', 503], ['household-advice-presentation', 200],
]
const listen = server => new Promise(resolve => server.listen(0, '127.0.0.1', resolve))
const stop = server => new Promise(resolve => { server.close(resolve); server.closeAllConnections() })
function send(base, path, method = 'GET', headers = {}) {
  return new Promise((resolve, reject) => {
    const req = request(base + path, { method, headers }, res => {
      const chunks = []
      res.on('data', chunk => chunks.push(chunk))
      res.on('end', () => resolve({ status: res.statusCode,
        contentType: res.headers['content-type'], cache: res.headers['cache-control'],
        allow: res.headers.allow, body: Buffer.concat(chunks).toString() }))
    })
    req.setTimeout(5000, () => req.destroy(Error('Parity request timed out')))
    req.on('error', reject); req.end()
  })
}
function stream(base, path) {
  return new Promise((resolve, reject) => {
    const req = request(base + path, res => {
      res.once('data', chunk => resolve({ req, res, status: res.statusCode,
        type: res.headers['content-type'], first: chunk.toString() }))
    })
    req.setTimeout(5000, () => req.destroy(Error('Parity stream timed out')))
    req.on('error', reject); req.end()
  })
}

for (const releaseMode of RELEASE_MODES) {
  for (const sharedStateEnabled of [false, true]) {
    test(`production retains household endpoint contracts: ${releaseMode}, shared=${sharedStateEnabled}`, async t => {
      const dir = await mkdtemp(join(tmpdir(), 'earthship-parity-'))
      t.after(() => rm(dir, { recursive: true, force: true }))
      const privateDir = join(dir, 'private'), dist = join(dir, 'dist')
      await mkdir(privateDir, { mode: 0o700 }); await mkdir(dist)
      const html = '<main>Production endpoint qualification</main>'
      await writeFile(join(dist, 'index.html'), html)
      await writeFile(join(dist, 'build-identity.json'), JSON.stringify(buildIdentity(releaseMode, html, sharedStateEnabled)))
      await writeFile(join(privateDir, 'household-observation.json'), JSON.stringify(observation()), { mode: 0o600 })
      const upstreamRequests = []
      const upstream = createServer((req, res) => {
        upstreamRequests.push({ method: req.method, path: req.url })
        res.writeHead(503).end()
      })
      await listen(upstream); t.after(() => stop(upstream))
      const origin = `http://127.0.0.1:${upstream.address().port}`
      const configuredPaths = Object.fromEntries(observations.map(([name, key]) => [key, join(privateDir, name + '.json')]))
      function plugins() {
        const all = householdMiddlewarePlugins({ releaseMode, upstream: origin, sharedStateEnabled,
          terrainReader: { read: async () => null, close() {} } })
        // Replace only private file bindings, retaining the actual factory order
        // and implementation. Dispose unused owners before replacing them.
        return all.map(plugin => {
          if (plugin.name === 'household-observation') return householdObservationPlugin({ ...configuredPaths, sharedStateEnabled, now: () => AT })
          if (plugin.name === 'household-human-advice') {
            plugin.closeBundle()
            return householdAdvicePlugin({ directory: privateDir, now: () => AT })
          }
          return plugin
        })
      }
      const vite = await createViteServer({ configFile: false, envFile: false, root: dist,
        publicDir: false, plugins: plugins(), server: { host: '127.0.0.1', port: 0, fs: { strict: true, allow: [dist] } },
        optimizeDeps: { noDiscovery: true }, logLevel: 'silent' })
      t.after(() => vite.close()); await vite.listen()
      const production = await createProductionServer({ distDirectory: dist, upstream: origin,
        releaseMode, sharedStateEnabled, plugins: plugins() })
      t.after(() => production.close()); await listen(production.server)
      const bases = [`http://127.0.0.1:${vite.httpServer.address().port}`, `http://127.0.0.1:${production.server.address().port}`]
      async function parity(path, status, method = 'GET', headers) {
        const responses = await Promise.all(bases.map(base => send(base, path, method, headers)))
        for (const response of responses) assert.equal(response.status, status, `${method} ${path}`)
        assert.deepEqual(responses[1], responses[0], `${method} ${path} contract`)
        return responses[1]
      }
      for (const [name] of observations) {
        const path = '/api/' + name
        const result = await parity(path, name === 'household-observation' ? 200 : 503)
        assert.equal(result.cache, 'no-store')
        if (name === 'household-observation') assert.deepEqual(JSON.parse(result.body), observation())
        else assert.deepEqual(JSON.parse(result.body), { status: 'unavailable' })
        await parity(path, 405, 'POST'); await parity(path + '?file=other', 400)
      }
      for (const [name, status] of adviceReads) {
        await parity('/api/' + name, status)
        await parity('/api/' + name, 405, 'DELETE')
        await parity('/api/' + name + '?other=1', 400)
      }
      for (const name of ['household-advice-feedback', 'household-advice-state',
        'household-advice-interactions/prepare', 'household-advice-interactions/submit', 'household-advice-interactions/view']) {
        await parity('/api/' + name, 403, 'POST', { 'content-type': 'application/json' })
      }
      await parity('/api/terrain-daylight', 503)
      await parity('/api/terrain-daylight?day=other', 400)
      await parity('/api/terrain-daylight', 405, 'POST')
      const installation = JSON.parse((await parity('/api/shades-installation', 200)).body)
      assert.equal(installation.automaticReleased, false)
      assert.equal(installation.manualOwnerAvailable, false)
      await parity('/api/shades-installation', 405, 'POST')
      await parity('/api/shades/manual', 405)
      await parity('/api/shades/manual', 403, 'POST')
      await parity('/api/shades-preview', 405)
      await parity('/api/shades-preview', 403, 'POST')
      await parity('/api/shades-policy', 403, 'POST')
      await parity('/api/shades-policy/presentation', 405, 'POST')
      await parity('/api/shades-policy?other=1', 400)
      const policies = await Promise.all(bases.map(base => send(base, '/api/shades-policy')))
      for (const result of policies) assert.equal(result.status, 200)
      const values = policies.map(result => JSON.parse(result.body))
      for (const value of values) {
        assert.match(value.sessionId, /^[a-f0-9-]{36}$/)
        // Each independently constructed owner has its own session identity.
        value.sessionId = 'independent-owner-session'
      }
      assert.deepEqual(values[1], values[0])
      for (const path of ['/api/household-advice-events', '/api/shades-preview/events']) {
        const streams = await Promise.all(bases.map(base => stream(base, path)))
        for (const current of streams) {
          assert.equal(current.status, 200); assert.match(current.type, /^text\/event-stream/)
          assert.match(current.first, /(?:connected|positions)/)
          current.res.destroy(); current.req.destroy()
        }
      }
      // In particular, malformed browser interactions cannot cause upstream
      // Item writes, rule execution, policy changes or equipment commands.
      assert.ok(upstreamRequests.every(req => req.method === 'GET'), JSON.stringify(upstreamRequests))
      await production.close(); await vite.close()
    })
  }
}
