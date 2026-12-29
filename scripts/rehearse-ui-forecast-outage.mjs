// Run inside the offline replay window with a read-only root and disposable /tmp.
import { energyAnalyticsFixture } from '../tests/fixtures/energyAnalytics.js'
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, renameSync, writeFileSync } from 'node:fs'
import { createServer } from 'node:http'
import { networkInterfaces } from 'node:os'
import { join, resolve } from 'node:path'
import { setTimeout as delay } from 'node:timers/promises'

const [root, original, confirmation, successor, nextConfirmation] = process.argv.slice(2, 7).map(x => resolve(x))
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
function observe(time, soc) {
  start = performance.now()
  at = time
  receipt = JSON.stringify({ version: 1, streamEpoch: '123e4567-e89b-42d3-a456-426614174000',
    observedAt: time, recordedAt: time, scaleObservedAt: time, validUntil: time + 120000,
    status: 'valid', reason: 'ok', soc })
}
function stage(raw, time, soc) {
  observe(time, soc)
  writeFileSync(path + '.tmp', raw, { flag: 'wx', mode: 0o600 })
  renameSync(path + '.tmp', path)
}
const absent = process.argv[7] === '--publisher-absent'
if (absent) observe(Date.parse(first.marker.confirmed_at), 12)
else stage(first.raw, Date.parse(first.marker.confirmed_at), 80)
const { createProductionServer } = await import(root + '/src/server/productionServer.js')
const stopped = absent || process.argv[7] === '--publisher-stopped'
const recovery = process.argv[7] === '--bms-recovery'
const faults = recovery || process.argv[7] === '--bms-faults'
if (stopped) {
  const expiry = Date.parse(JSON.parse(first.raw).forecast.valid_until)
  assert(Date.parse(next.marker.confirmed_at) > expiry, 'Restart requires a confirmed issue after original expiry')
}
const report = stopped || faults ? JSON.stringify(energyAnalyticsFixture()) : undefined
let comms = 'OK', present = '1'
const upstream = createServer((req, res) => {
  if (req.method !== 'GET' && req.method !== 'HEAD') writes++
  const name = req.url.split('/').at(-1)
  const state = { Energy_Analytics_JSON: report, BMS_SOC_Evidence_JSON: receipt, BMS_Comms_Status: comms, BMS_DevicePresent: present }[name]
  if (state === undefined) return res.writeHead(503).end()
  res.writeHead(200, { 'Content-Type': 'application/json' }).end(JSON.stringify({ name, state }))
})
const listen = s => new Promise(resolve => s.listen(0, '127.0.0.1', resolve))
const url = s => 'http://127.0.0.1:' + s.address().port
const scopes = ['energy-forecast', 'storage-forecast', 'shared-forecast-panels', 'thermal-model', 'forecast-daily', 'forecast-hourly']
let browser, page
const mode = process.argv[7]
assert([undefined, '--browser', '--silent-stream', '--publisher-absent', '--publisher-stopped', '--bms-faults', '--bms-recovery'].includes(mode))
const silent = mode === '--silent-stream'
const checkAdvice = process.argv[8] === '--check-advice'
async function checkAdviceViews(expected) {
  const views = await Promise.all(['household-advice', 'household-advice-header', 'energy-outlook'].map(async scope => {
    const res = await fetch(url(app.server) + '/api/presentation/v1/' + scope, { signal: AbortSignal.timeout(2500) })
    assert.equal(res.status, 200)
    const v = await res.json()
    assert.equal(v.scope, scope)
    return v
  }))
  const [details, header, energy] = views
  if (!expected) {
    // Expiry may leave a prepared, explicit unavailable label. Never retain
    // a prior suggestion or minimum in that response.
    for (const v of views) assert(v.data == null || v.status === 'available')
    const advice = details.data?.sharedAdvice
    if (advice) {
      for (const view of Object.values(advice)) assert.equal(view.available, false)
      assert.equal(advice.all.text, 'Awaiting fresh evidence')
    }
    if (header.data) assert.equal(header.data.text, 'Awaiting fresh evidence')
    if (energy.data) {
      assert.equal(energy.data.energyOutlook.status, 'unavailable')
      assert.equal(energy.data.energyOutlook.minimumLabel, null)
    }
    return
  }
  const state = JSON.parse(expected === first.marker ? first.raw : next.raw)
  const advisory = state.advisories
  for (const v of views) {
    const parent = v.provenance.advice
    assert.equal(v.status, 'available')
    assert.equal(parent.advisoryId, advisory.advisory_id)
    assert.equal(parent.stateId, expected.state_id)
    assert.equal(parent.bundleId, expected.bundle_id)
    assert.equal(parent.inputSnapshotId, state.forecast.input_snapshot_id)
    assert(Date.now() < Date.parse(v.validUntil) && Date.parse(v.validUntil) <= Date.parse(advisory.valid_until))
  }
  assert.equal(header.data.text, details.data.sharedAdvice.all.text)
  assert.equal(energy.data.energyOutlook.status, advisory.outlook.status)
  assert.equal(details.data.sharedAdvice.energy.available, true)
}
const errors = []
const streams = new Set()
let streamStarts = 0
await listen(upstream)
try {
  app = await createProductionServer({ distDirectory: root + '/dist', releaseMode: 'safe-compat',
    sharedStateEnabled: true, householdStatePath: path, upstream: url(upstream),
    lastWeatherPath: null, emitReaderCounts: () => {} })
  if (mode) {
    app.server.prependListener('request', (req, res) => {
      if (req.headers.accept !== 'text/event-stream') return
      streamStarts++
      streams.add(res)
      res.once('close', () => streams.delete(res))
    })
  }
  await listen(app.server)
  if (mode) {
    const { chromium } = await import('playwright')
    browser = await chromium.launch({ args: ['--disable-gpu', '--disable-background-networking',
      '--disable-extensions', '--renderer-process-limit=2'] })
    page = await browser.newPage({ serviceWorkers: 'block' })
    page.on('pageerror', error => errors.push(error.name))
    await page.route('**/*', route => {
      const request = route.request()
      if (request.method() !== 'GET' || new URL(request.url()).origin !== url(app.server)) {
        errors.push('unexpected request')
        return route.abort()
      }
      return route.continue()
    })
    await page.addInitScript(time => {
      let offset = time - performance.now()
      window.alignClock = now => { offset = now - performance.now() }
      Date.now = () => Math.floor(offset + performance.now())
    }, Date.now())
    await page.goto(url(app.server), { waitUntil: 'domcontentloaded', timeout: 5000 })
  }
  function withdrawn(scope, view) {
    if (['stale', 'unavailable'].includes(view.status)) return true
    // The panel can still serve independent accuracy history after expiry.
    if (!(stopped || faults) || scope !== 'shared-forecast-panels' || view.status !== 'available') return false
    if (absent) {
      assert.equal(view.provenance.validUntil, null)
      assert.equal(view.provenance.stateId, null)
      assert.equal(view.provenance.bundleId, null)
      assert.equal(view.provenance.lineage, undefined)
    } else {
      if (!(Date.parse(view.provenance.validUntil) <= Date.now())) return false
      assert.deepEqual(view.provenance.lineage.products, [])
    }
    assert.deepEqual(view.provenance.products, [])
    const labels = { weather: ['Outdoor', 'Solar forcing'], thermal: ['Room air', 'Mass proxy'], energy: ['Nominal SoC', 'Array potential'] }
    for (const [domain, names] of Object.entries(labels)) {
      assert.deepEqual(view.data.panels[domain].rows, names.map(label => ({ label, available: false, points: [] })))
    }
    return true
  }
  const lowSoc = ['battery-soc-critical']
  async function check(phase, expected, batteryIds) {
    const critical = batteryIds.length > 0
    if (page) await page.evaluate(now => window.alignClock(now), Date.now())
    let daily, alarm
    const began = performance.now()
    const until = began + 21000
    for (const scope of [...scopes, 'telemetry-alerts']) {
      let view
      do {
        const res = await fetch(url(app.server) + '/api/presentation/v1/' + scope, { signal: AbortSignal.timeout(2500) })
        view = await res.json()
        if (scope === 'telemetry-alerts') {
          // Home can forward a new SoC before the alert reader polls health.
          // Compare fault transitions only after both health reads catch up.
          const acquisition = view.provenance?.acquisition
          const healthRead = !faults || ['BMS_Comms_Status', 'BMS_DevicePresent']
            .every(name => acquisition?.[name] >= at)
          if (view.status === 'available' && view.provenance.socReceiptSha256 === hash(receipt) && healthRead) break
        } else if (expected ? view.status === 'available' && view.provenance.stateId === expected.state_id
          : withdrawn(scope, view)) break
        await delay(100)
      } while (performance.now() < until)
      if (scope === 'telemetry-alerts') {
        assert.equal(view.status, 'available')
        assert.equal(view.provenance.socReceiptSha256, hash(receipt))
        assert.equal(view.provenance.automaticActuation, false)
        if (faults) {
          assert(view.provenance.acquisition.BMS_Comms_Status >= at)
          assert(view.provenance.acquisition.BMS_DevicePresent >= at)
        }
        const battery = view.data.full.ordered.filter(a => a.id.startsWith('battery-') && a.severity === 'critical')
        assert.deepEqual(battery.map(a => a.id), batteryIds)
        alarm = battery[0]
        assert(Date.parse(view.validUntil) > Date.now())
      } else if (expected) {
        assert.equal(view.status, 'available')
        assert.equal(view.provenance.stateId, expected.state_id)
        assert.equal(view.provenance.bundleId, expected.bundle_id)
        assert(Date.parse(view.validUntil) > Date.now())
      } else assert(withdrawn(scope, view), scope)
      if (scope === 'forecast-daily') daily = view
    }
    if (checkAdvice) await checkAdviceViews(expected)
    if (page) {
      const status = daily.status
      const label = daily.data?.lastForecastLabel
      const days = daily.data?.days?.map(({ date, ariaLabel }) => ({ date, ariaLabel })) ?? []
      const count = days.length
      if (absent && !expected) {
        assert.equal(status, 'unavailable')
        assert.equal(count, 0)
      } else assert(count > 0)
      if (!expected && !absent) {
        assert.equal(status, 'stale')
        assert(label?.trim())
      }
      const winner = page.locator('[data-header-alert-winner]')
      try {
        await page.waitForFunction(({ status, label, days, critical, title }) => {
          const retained = document.querySelector('.home-forecast .retained-forecast')
          const cards = document.querySelectorAll('.home-forecast button')
          const alert = document.querySelector('[data-header-alert-winner]')
          return (status === 'stale' ? retained?.innerText === label && retained.offsetHeight > 0 : !retained)
            && cards.length === days.length && days.every(({ date, ariaLabel }, i) =>
              cards[i].dataset.forecastDay === date && cards[i].getAttribute('aria-label') === ariaLabel
              && cards[i].offsetHeight > 0)
            && (critical ? alert?.title === title && alert.offsetHeight > 0 : alert?.dataset.severity !== 'critical')
        }, { status, label, days, critical, title: alarm?.fullText }, { timeout: 4500 })
      } catch (error) {
        console.error(phase, status, count, await page.locator('.home-forecast button').count(),
          await winner.allTextContents(), errors.slice(0, 3))
        throw error
      }
      assert.deepEqual(errors, [])
      console.log('browser', phase, status, count, 'cards, alert verified')
    }
    console.log(phase, scopes.length, 'forecast scopes, critical alert', critical, 'verified after ms', Math.round(performance.now()-began))
  }
  if (absent) await check('cold start', null, lowSoc)
  else await check('initial', first.marker, [])
  if (faults) {
    const expiry = Date.parse(JSON.parse(first.raw).forecast.valid_until)
    const documentStart = await page.evaluate(() => performance.timeOrigin)
    // Faults withdraw trust in an otherwise fresh low SoC. Exercise each
    // independently, both together and recovery without a new forecast.
    const transitions = recovery ? [
      ['ERROR', '1', 12, ['battery-comms-critical']],
      ['OK', '1', 12, lowSoc],
      ['OK', '1', 13, []],
    ] : [
      ['ERROR', '0', 12, ['battery-comms-critical', 'battery-device-critical']],
      ['OK', '0', 12, ['battery-device-critical']],
      ['OK', '1', 12, lowSoc],
    ]
    for (const [status, device, soc, ids] of transitions) {
      comms = status
      present = device
      observe(Math.max(expiry + 1, Date.now() + 2000), soc)
      await check(`BMS ${status} present=${device} SoC=${soc}`, null, ids)
      assert.deepEqual(readFileSync(path), first.raw)
      assert.equal(await page.evaluate(() => performance.timeOrigin), documentStart)
    }
  } else if (stopped) {
    // Advance the simulated clock beyond validity with the original file
    // still in place or with no publication since startup. Only the
    // independent measured receipts change.
    const expiry = Date.parse(JSON.parse(first.raw).forecast.valid_until)
    const documentStart = await page.evaluate(() => performance.timeOrigin)
    for (const soc of [13, 12, 10, 13]) {
      observe(Math.max(expiry + 1, Date.now() + 1), soc)
      const scenario = absent ? 'publisher absent' : 'publisher stopped'
      await check(scenario + ' at ' + soc + '%', null, soc <= 12 ? lowSoc : [])
      if (absent) assert.equal(existsSync(path), false)
      else assert.deepEqual(readFileSync(path), first.raw)
      // Home and alerts publish independently. Bound the wait for the
      // same receipt before comparing the value and the rendered arc.
      const recordedAt = JSON.parse(receipt).recordedAt
      const started = performance.now()
      let home
      do {
        const res = await fetch(url(app.server) + '/api/presentation/v1/home-metrics', { signal: AbortSignal.timeout(2500) })
        assert.equal(res.status, 200)
        home = await res.json()
        if (home.data?.battery?.provenance?.receiptRecordedAt === recordedAt) break
        await delay(100)
      } while (performance.now() - started < 5000)
      console.log('Home receipt after alert check ms', Math.round(performance.now() - started))
      assert.equal(home.status, 'available')
      const battery = home.data.battery
      assert.equal(battery.held, false)
      assert.equal(battery.value, soc)
      assert.equal(battery.provenance.receiptRecordedAt, recordedAt)
      await page.waitForFunction(label => document.querySelector('.battery-arc')?.textContent.includes(label)
        && !document.querySelector('.batt-held'), battery.valueLabel, { timeout: 4000 })
      const analytics = await fetch(url(app.server) + '/api/presentation/v1/energy-analytics').then(r => r.json())
      assert.equal(analytics.status, 'available')
      assert.equal(analytics.provenance.reportSha256, hash(report))
      const section = analytics.data.sections.find(s => s.title === 'Forecast')
      assert(section && !section.rows.some(r => /PV |Predicted|forecast range/.test(r.label)))
      assert.equal(analytics.provenance.lineage?.products.length ?? 0, 0)
      assert.equal(await page.evaluate(() => performance.timeOrigin), documentStart)
    }
    assert(Date.parse(next.marker.confirmed_at) > Date.now())
    stage(next.raw, Date.parse(next.marker.confirmed_at), 12)
    await check('publisher restarted', next.marker, lowSoc)
    assert.equal(await page.evaluate(() => performance.timeOrigin), documentStart)
  } else if (!silent) {
    if (checkAdvice) {
      const damaged = JSON.parse(first.raw)
      damaged.state_id = damaged.state_id.replace(/^./, digit => digit === '0' ? '1' : '0')
      stage(JSON.stringify(damaged), Date.now(), 12)
      await check('corrupt identity', null, lowSoc)
    }
    stage('{', Date.now(), 12)
    await check('malformed', null, lowSoc)
    assert(Date.parse(next.marker.confirmed_at) > Date.now())
    stage(next.raw, Date.parse(next.marker.confirmed_at), 12)
    await check('recovered', next.marker, lowSoc)
  }
  if (page && !stopped && !faults) {
    const starts = streamStarts
    assert.equal(streams.size, 1)
    const documentStart = await page.evaluate(() => performance.timeOrigin)
    const [response] = streams
    const began = performance.now()
    let withheld = 0
    if (silent) {
      // Keep the socket open while suppressing both heartbeats and updates.
      // Only this response is affected. Reconnects use the real server.
      response.write = (_chunk, encoding, callback) => {
        withheld++
        const done = typeof encoding === 'function' ? encoding : callback
        if (done) queueMicrotask(done)
        return true
      }
      assert(Date.parse(next.marker.confirmed_at) > Date.now())
      stage(next.raw, Date.parse(next.marker.confirmed_at), 12)
    } else response.destroy()
    await page.waitForFunction(() =>
      document.querySelector('.home-forecast .forecast-empty')?.offsetHeight > 0
      && !document.querySelector('.home-forecast button')
      && document.querySelector('[data-header-alert-winner]')?.innerText === 'Alerts unavailable',
          null, { timeout: silent ? 48000 : 4000 })
    if (silent) {
      const elapsed = Math.round(performance.now() - began)
      assert(withheld > 0 && elapsed >= 43000 && elapsed < 48000)
      assert.equal(streamStarts, starts)
      console.log('silent stream withdrawal ms', elapsed, 'suppressed writes', withheld)
    }
    console.log('stream interrupted, forecasts and alerts visibly unavailable')
    await page.waitForFunction(() =>
      document.querySelector('[data-header-alert-winner]')?.dataset.severity === 'critical',
      null, { timeout: 9000 })
    await check('reconnected', next.marker, lowSoc)
    assert.equal(await page.evaluate(() => performance.timeOrigin), documentStart)
    assert.equal(streamStarts, starts + 1)
    assert.equal(streams.size, 1)
  }
  if (!silent && !stopped && !faults) {
    const deadline = Date.parse(JSON.parse(next.raw).forecast.valid_until)
    assert(deadline > Date.now())
    stage(next.raw, deadline + 1000, 13)
    await check('expired', null, [])
  }
} finally {
  await browser?.close()
  await app?.close()
  upstream.closeAllConnections()
  await new Promise(resolve => upstream.close(resolve))
  assert.equal(writes, 0)
  assert(!app?.server.listening)
  console.log('closed, no upstream writes')
}
