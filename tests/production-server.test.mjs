import { buildIdentity } from '../src/server/buildIdentity.js'
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { mkdtemp, writeFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { createServer, request } from 'node:http'
import { createProductionServer } from '../src/server/productionServer.js'
import { openhabProxyGuard } from '../src/server/openhabProxyGuard.js'
const listen = server => new Promise(resolve => server.listen(0, '127.0.0.1', resolve))
function get(server, path) {
  return new Promise((resolve, reject) => {
    const req = request({ hostname: '127.0.0.1', port: server.address().port, path }, res => {
      let body = ''; res.on('data', data => { body += data }); res.on('end', () => resolve({ status: res.statusCode, body }))
    }); req.on('error', reject); req.end()
  })
}
test('production composition serves built HTML, owner endpoints, guarded Things and REST without Vite', async t => {
  const dir = await mkdtemp(join(tmpdir(), 'earthship-runtime-'))
  t.after(() => rm(dir, { recursive: true, force: true }))
  await writeFile(join(dir, 'index.html'), '<main>Production fixture</main>')
  await writeFile(join(dir, 'build-identity.json'), JSON.stringify(buildIdentity('maintenance', '<main>Production fixture</main>')))
  const generatedAt = new Date().toISOString(), field = 'AmbientWeatherWS2902A_WeatherDataWs2902a_Temperature'
  const stationRaw = JSON.stringify({ schema: 'earthship-station-ingestion/v2', generatedAt, sensors: { outdoor: { status: 'fresh' } }, fields: { [field]: { role: 'outdoor', status: 'fresh', value: 65, receivedAt: generatedAt, validUntil: new Date(Date.now() + 60000).toISOString() } }, flat: { [field]: 65 } })
  const upstream = createServer((req, res) => {
    res.setHeader('Content-Type', 'application/json')
    res.end(JSON.stringify(req.url === '/rest/items/WeatherStation_Quality_JSON' ? { name: 'WeatherStation_Quality_JSON', state: stationRaw } : req.url === '/rest/things' ? [{ UID: 'thing', statusInfo: { status: 'ONLINE' }, configuration: { password: 'private' } }] : []))
  })
  await listen(upstream)
  t.after(() => new Promise(resolve => { upstream.close(resolve); upstream.closeAllConnections() }))
  const origin = `http://127.0.0.1:${upstream.address().port}`
  let closed = 0
  const reports = []
  const runtime = await createProductionServer({ emitReaderCounts: row => reports.push(row), distDirectory: dir, sharedStateEnabled: false, upstream: origin, presentationScopes: ['weather'], plugins: [
    openhabProxyGuard('maintenance', origin, null),
    { configureServer(server) { server.middlewares.use('/api/owner', (req, res) => res.end(req.url)) }, closeBundle() { closed++ } },
  ] })
  t.after(() => runtime.close()); await listen(runtime.server)
  assert.equal((await get(runtime.server, '/')).body, '<main>Production fixture</main>')
  assert.equal((await get(runtime.server, '/api/owner/events')).body, '/events')
  await get(runtime.server, '/api/household-calibrated-energy-observation?ignored=yes')
  const things = await get(runtime.server, '/rest/things')
  assert.deepEqual(JSON.parse(things.body), [{ UID: 'thing', statusInfo: { status: 'ONLINE' } }])
  assert.equal(things.body.includes('private'), false)
  assert.equal((await get(runtime.server, '/rest/items')).status, 200)
  assert.equal((await get(runtime.server, '/@vite/client')).status, 404)
  let station
  for (let attempt = 0; attempt < 20; attempt++) {
    station = JSON.parse((await get(runtime.server, '/api/presentation/v1/station-status')).body)
    if (station.status === 'available') break
    await new Promise(resolve => setTimeout(resolve, 10))
  }
  assert.equal(station.status, 'available'); assert.equal(station.data.status, 'fresh')
  assert.equal(station.provenance.generatedAt, generatedAt)
  assert.equal(station.data.visible, false)
  const pending = await get(runtime.server, '/api/presentation/v1/weather')
  assert.equal(JSON.parse(pending.body).status, 'unavailable')
  runtime.presentations.publish('weather', { data: { label: 'server prepared' }, provenance: { original: 'fixture' }, validUntil: new Date(Date.now() + 60000).toISOString() })
  const live = await new Promise((resolve, reject) => {
    const req = request({ hostname: '127.0.0.1', port: runtime.server.address().port, path: '/api/presentation/v1/weather/events' }, res => {
      res.once('data', chunk => resolve({ req, res, initial: String(chunk) }))
    }); req.on('error', reject); req.end()
  })
  assert.match(live.initial, /server prepared/)
  const update = new Promise(resolve => live.res.once('data', chunk => resolve(String(chunk))))
  runtime.presentations.unavailable('weather')
  assert.match(await update, /source-unavailable/)
  const streamClosed = new Promise(resolve => live.res.once('close', resolve))
  await Promise.all([runtime.close(), runtime.close()]); await streamClosed
  assert.equal(reports.length, 1)
  assert.equal(reports[0].final, true)
  assert.equal(reports[0].totals.calibrated.loopback, 1)
  assert.ok(reports[0].totals.presentation.loopback >= 2)
  assert.equal(closed, 1); assert.equal(runtime.presentations.statistics.subscribers, 0)
})
test('default middleware owners mount in production without injected replacements', async t => {
  const dir = await mkdtemp(join(tmpdir(), 'earthship-runtime-owners-')); t.after(() => rm(dir, { recursive: true, force: true }))
  const html = '<main>Owner parity fixture</main>'
  await writeFile(join(dir, 'index.html'), html); await writeFile(join(dir, 'build-identity.json'), JSON.stringify(buildIdentity('maintenance', html)))
  let upstreamPosts = 0, analyticsReads = 0
  const upstream = createServer((req, res) => {
    if (req.method === 'POST') upstreamPosts++
    if (req.url === '/rest/items/Energy_Analytics_JSON') analyticsReads++
    if (req.url === '/rest/items/LivingRoom_Skylights_Presentation_JSON') {
      const now = Date.now()
      res.setHeader('Content-Type','application/json')
      res.end(JSON.stringify({state:JSON.stringify({schema:'earthship-skylights-presentation/v1',generatedAt:now,validUntil:now+30000,data:{available:true,statusLabel:'All 3 Skylights on',power:{checked:true,enabled:true,label:'All Skylights'},brightness:{value:70,min:0,max:100,step:5,enabled:true,label:'Brightness 70%'},temperature:{value:4000,min:2700,max:6500,step:50,enabled:false,label:'White temperature 4000 K'},circadian:{checked:true,enabled:true,label:'Circadian white'},installationLabel:'Controller + 2 panels'}})}))
      return
    }
    res.statusCode = 503;res.end()
  }); await listen(upstream)
  t.after(() => new Promise(resolve => { upstream.close(resolve); upstream.closeAllConnections() }))
  const runtime = await createProductionServer({ distDirectory: dir, sharedStateEnabled: false, upstream: `http://127.0.0.1:${upstream.address().port}` })
  t.after(() => runtime.close()); await listen(runtime.server)
  const installation = await get(runtime.server, '/api/shades-installation')
  assert.equal(installation.status, 200)
  const payload = JSON.parse(installation.body)
  assert.ok(payload && typeof payload === 'object')
  const blocked = await get(runtime.server, '/rest/rules'); assert.equal(blocked.status, 403)
  const status = await get(runtime.server, '/api/presentation/v1/station-status'); assert.equal(status.status, 200)
  assert.equal(JSON.parse(status.body).status, 'unavailable')
  assert.equal((await get(runtime.server, '/src/main.js')).status, 404)
  const lighting = await get(runtime.server, '/api/skylights/v1/view')
  assert.equal(lighting.status,200)
  const prepared = JSON.parse(lighting.body)
  assert.equal(prepared.schema,'earthship-skylights-http/v1')
  assert.equal(prepared.presentation.data.temperature.value,4000)
  for(const field of ['power','brightness','temperature','circadian'])assert.equal(prepared.presentation.data[field].enabled,false)
  const mutation = await fetch(`http://127.0.0.1:${runtime.server.address().port}/api/skylights/v1/commands`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'power',value:false})})
  assert.equal(mutation.status,503);assert.equal(upstreamPosts,0)

  // The actual owner plugins share one stream across their independent views.
  const legacyPolicy = await get(runtime.server, '/api/shades-policy/presentation')
  assert.equal(legacyPolicy.status, 200)
  const stream = await new Promise((resolve, reject) => {
    const req = request({ hostname: '127.0.0.1', port: runtime.server.address().port,
      path: '/api/presentation/v1/events?scopes=clock,shades,shade-policy,skylights' }, res => {
      if (res.statusCode !== 200) { res.resume(); reject(Error('Combined owner stream: ' + res.statusCode)); return }
      let text = ''
      res.on('data', chunk => {
        text += chunk
        const packets = [...text.matchAll(/^data: (.+)$/gm)].map(match => JSON.parse(match[1]))
        if (['skylights', 'shade-policy'].every(scope => packets.some(packet => packet.scope === scope && packet.status === 'available'))) {
          resolve({ req, res, packets })
        }
      })
    })
    req.setTimeout(3000, () => req.destroy(Error('Combined owner stream timeout')))
    req.on('error', reject); req.end()
  })
  assert.deepEqual([...new Set(stream.packets.map(packet => packet.scope))], ['clock', 'shades', 'shade-policy', 'skylights'])
  const streamedLighting = stream.packets.find(packet => packet.scope === 'skylights' && packet.status === 'available')
  assert.deepEqual(streamedLighting.data, prepared.presentation.data)
  assert.equal(streamedLighting.validUntil, new Date(prepared.presentation.validUntil).toISOString())
  const streamedPolicy = stream.packets.find(packet => packet.scope === 'shade-policy' && packet.status === 'available')
  assert.deepEqual(streamedPolicy.data, JSON.parse(legacyPolicy.body).data)
  assert.equal(streamedPolicy.validUntil, JSON.parse(legacyPolicy.body).validUntil)
  const shade = await get(runtime.server, '/api/presentation/v1/shades')
  assert.equal(JSON.parse(shade.body).epoch, stream.packets[1].epoch)
  assert.equal((await get(runtime.server, '/api/shades-installation')).status, 200)
  for (let i = 0; i < 100 && !analyticsReads; i++) await new Promise(resolve => setTimeout(resolve, 10))
  assert.equal(analyticsReads, 1, 'acquire analytics during the first poll even when startup saturates the reader')
  stream.req.destroy()
  await runtime.close()
  assert.equal(runtime.presentations.statistics.subscribers, 0)
})
