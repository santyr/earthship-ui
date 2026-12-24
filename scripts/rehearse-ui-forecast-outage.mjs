// Run inside the offline replay window with a read-only root and disposable /tmp.
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { mkdirSync, mkdtempSync, readFileSync, readdirSync, renameSync, writeFileSync } from 'node:fs'
import { createServer } from 'node:http'
import { networkInterfaces } from 'node:os'
import { join, resolve } from 'node:path'
import { setTimeout as delay } from 'node:timers/promises'

const [root, original, confirmation, successor, nextConfirmation] = process.argv.slice(2).map(x => resolve(x))
assert(Object.values(networkInterfaces()).flat().every(entry => entry.internal))
assert.equal(readdirSync('/tmp').length, 0)
process.env.HOME = mkdtempSync('/tmp/forecast-outage-')
const folder = join(process.env.HOME, '.local/state/household-intel/shared-state')
mkdirSync(folder, { recursive: true, mode: 0o700 })
const path = join(folder, 'current.json')
const hash = value => createHash('sha256').update(value).digest('hex')
function load(file, receipt) {
  const raw = readFileSync(file)
  const marker = JSON.parse(readFileSync(receipt))
  assert(marker.root_readback_verified && marker.issued && !marker.automatic_actuation)
  assert.equal(hash(raw), marker.state_bytes_sha256)
  const state = JSON.parse(raw)
  assert.equal(marker.state_id, state.state_id)
  assert.equal(marker.bundle_id, state.forecast.bundle_id)
  return { raw, marker }
}
const first = load(original, confirmation)
const next = load(successor, nextConfirmation)
assert.notEqual(first.marker.bundle_id, next.marker.bundle_id)
let start, at, receipt, writes = 0, app
Date.now = () => at + Math.floor(performance.now() - start)
function stage(raw, time, soc) {
  start = performance.now()
  at = time
  receipt = JSON.stringify({ version: 1, streamEpoch: '123e4567-e89b-42d3-a456-426614174000',
    observedAt: time, recordedAt: time, scaleObservedAt: time, validUntil: time + 120000,
    status: 'valid', reason: 'ok', soc })
  writeFileSync(path + '.tmp', raw, { flag: 'wx', mode: 0o600 })
  renameSync(path + '.tmp', path)
}
stage(first.raw, Date.parse(first.marker.confirmed_at), 80)
const { createProductionServer } = await import(root + '/src/server/productionServer.js')
const upstream = createServer((req, res) => {
  if (req.method !== 'GET' && req.method !== 'HEAD') writes++
  const name = req.url.split('/').at(-1)
  const state = { BMS_SOC_Evidence_JSON: receipt, BMS_Comms_Status: 'OK', BMS_DevicePresent: '1' }[name]
  if (state === undefined) return res.writeHead(503).end()
  res.writeHead(200, { 'Content-Type': 'application/json' }).end(JSON.stringify({ name, state }))
})
const listen = s => new Promise(resolve => s.listen(0, '127.0.0.1', resolve))
const url = s => 'http://127.0.0.1:' + s.address().port
const scopes = ['energy-forecast', 'storage-forecast', 'shared-forecast-panels', 'thermal-model', 'forecast-daily', 'forecast-hourly']
await listen(upstream)
try {
  app = await createProductionServer({ distDirectory: root + '/dist', releaseMode: 'safe-compat',
    sharedStateEnabled: true, householdStatePath: path, upstream: url(upstream),
    lastWeatherPath: null, emitReaderCounts: () => {} })
  await listen(app.server)
  async function check(phase, expected, critical) {
    const began = performance.now()
    const until = began + 21000
    for (const scope of [...scopes, 'telemetry-alerts']) {
      let view
      do {
        const res = await fetch(url(app.server) + '/api/presentation/v1/' + scope, { signal: AbortSignal.timeout(2500) })
        view = await res.json()
        if (scope === 'telemetry-alerts') {
          if (view.status === 'available' && view.provenance.socReceiptSha256 === hash(receipt)) break
        } else if (expected ? view.status === 'available' && view.provenance.stateId === expected.state_id
          : ['stale', 'unavailable'].includes(view.status)) break
        await delay(100)
      } while (performance.now() < until)
      if (scope === 'telemetry-alerts') {
        assert.equal(view.status, 'available')
        assert.equal(view.provenance.socReceiptSha256, hash(receipt))
        assert.equal(view.provenance.automaticActuation, false)
        assert.equal(view.data.full.ordered.some(a => a.id === 'battery-soc-critical' && a.severity === 'critical'), critical)
        assert(Date.parse(view.validUntil) > Date.now())
      } else if (expected) {
        assert.equal(view.status, 'available')
        assert.equal(view.provenance.stateId, expected.state_id)
        assert.equal(view.provenance.bundleId, expected.bundle_id)
        assert(Date.parse(view.validUntil) > Date.now())
      } else assert(['stale', 'unavailable'].includes(view.status), scope)
    }
    console.log(phase, scopes.length, 'forecast scopes, critical alert', critical, 'verified after ms', Math.round(performance.now()-began))
  }
  await check('initial', first.marker, false)
  stage('{', Date.now(), 12)
  await check('malformed', null, true)
  assert(Date.parse(next.marker.confirmed_at) > Date.now())
  stage(next.raw, Date.parse(next.marker.confirmed_at), 12)
  await check('recovered', next.marker, true)
  const deadline = Date.parse(JSON.parse(next.raw).forecast.valid_until)
  assert(deadline > Date.now())
  stage(next.raw, deadline + 1000, 13)
  await check('expired', null, false)
} finally {
  await app?.close()
  upstream.closeAllConnections()
  await new Promise(resolve => upstream.close(resolve))
  assert.equal(writes, 0)
  assert(!app?.server.listening)
  console.log('closed, no upstream writes')
}
