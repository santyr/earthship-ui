import assert from 'node:assert/strict'
import { test } from 'node:test'
import { mkdtemp, readFile, rm, stat, writeFile } from 'node:fs/promises'
import { join } from 'node:path'
import { tmpdir } from 'node:os'
import { createForecastProducer } from '../src/server/presentation/forecastProducer.js'
import { createLastWeatherForecast } from '../src/server/presentation/lastWeatherForecast.js'
import { createPresentationSnapshots } from '../src/server/presentation/snapshots.js'

test('weather presentation retains the last original through expiry, failed reads, restart, and recovery', async t => {
  const directory = await mkdtemp(join(tmpdir(), 'earthship-last-weather-'))
  const path = join(directory, 'shared-v1.json')
  t.after(() => rm(directory, { recursive: true, force: true }))
  let at = Date.parse('2026-12-01T16:36:00Z')
  const now = () => at
  const iso = ms => new Date(ms).toISOString()
  const first = { bundleId: 'first', issuedAt: iso(at - 15000), sourceValidUntil: iso(at + 10000) }
  let provenance = first, offline = false
  const detail = 'forecast-detail-0'
  const day = { date: '2026-12-01', detailScope: detail }
  const projectPresentation = () => {
    const deadline = Date.parse(provenance.sourceValidUntil)
    if (at >= deadline) return { data: { days: [] }, provenance: {}, validUntil: iso(at + 30000) }
    return { data: { days: [day] }, hourlyData: { icons: [{ rainLabel: '0.07″', windLabel: '24 mph' }] },
      scopes: { [detail]: { date: day.date } }, provenance, validUntil: iso(deadline) }
  }
  function system() {
    const snapshots = createPresentationSnapshots({ now })
    const lastWeather = createLastWeatherForecast({ path, now })
    const producer = createForecastProducer({ snapshots, lastWeather, projectPresentation, additionalScopes: [detail], now,
      reader: { async read() { if (offline) throw Error('offline'); return {} } },
      companionViews: { 'energy-forecast': () => null } })
    t.after(() => { producer.close(); snapshots.close() })
    return { producer, lastWeather, read: name => JSON.parse(snapshots.read(name)) }
  }
  const original = system()
  await original.producer.start()
  await original.lastWeather.settled()
  assert.equal(original.read('forecast-daily').status, 'available')
  assert.equal((await stat(path)).mode & 0o777, 0o600)
  const snapshot = JSON.parse(await readFile(path, 'utf8'))
  assert.deepEqual(snapshot.views['forecast-daily'].provenance, first)
  at += 10000
  for (const name of ['forecast-daily', 'forecast-hourly', detail]) {
    const view = original.read(name)
    assert.equal(view.status, 'stale')
    assert.equal(view.reason, 'source-expired')
    assert.equal(view.validUntil, null)
    assert.deepEqual(view.provenance, first)
    assert.match(view.data.lastForecastLabel, /Dec 1, 9:35 AM MST/)
  }
  assert.equal(original.read('forecast-hourly').data.icons[0].rainLabel, '0.07″')
  assert.equal(original.read('energy-forecast').status, 'unavailable')
  offline = true
  await original.producer.refresh()
  assert.equal(original.read('forecast-daily').reason, 'source-unavailable')
  original.producer.close()
  const restarted = system()
  await restarted.producer.start()
  assert.equal(restarted.read(detail).status, 'stale')
  assert.deepEqual(restarted.read(detail).provenance, first)
  offline = false
  provenance = { bundleId: 'new', issuedAt: iso(at), sourceValidUntil: iso(at + 120000) }
  await restarted.producer.refresh()
  assert.equal(restarted.read('forecast-daily').status, 'available')
  assert.deepEqual(restarted.read('forecast-daily').provenance, provenance)
  await restarted.lastWeather.settled()
  await writeFile(path, 'x'.repeat(1600000))
  offline = true
  const invalid = system()
  await invalid.producer.start()
  assert.equal(invalid.read('forecast-daily').status, 'unavailable')
})

test('persists a newly available hourly view from the same original issue', async t => {
  const directory = await mkdtemp(join(tmpdir(), 'earthship-last-weather-scope-'))
  t.after(() => rm(directory, { recursive: true, force: true }))
  const path = join(directory, 'shared-v1.json')
  const at = Date.parse('2026-12-01T16:36:00Z')
  const provenance = { bundleId: 'original', issuedAt: '2026-12-01T16:35:00Z', sourceValidUntil: '2026-12-01T16:45:00Z' }
  const daily = { name: 'forecast-daily', value: { provenance, data: { days: [{ date: '2026-12-01' }] } } }
  const hourly = { name: 'forecast-hourly', value: { provenance, data: { icons: [{ rainLabel: '0.07″', windLabel: '24 mph' }] } } }
  const writer = createLastWeatherForecast({ path, now: () => at })
  writer.remember([daily])
  await writer.settled()
  writer.remember([daily, hourly])
  await writer.settled()

  const restarted = createLastWeatherForecast({ path, now: () => at })
  await restarted.load()
  const view = restarted.read('forecast-hourly')
  assert.deepEqual(view?.data.icons, hourly.value.data.icons)
  assert.deepEqual(view?.provenance, provenance)
  assert.equal(view?.historical, true)
})

for (const phase of ['before serialization', 'during serialization']) {
  test(`a forecast crossing both deadlines ${phase} emits the saved weather once`, async t => {
    let at = Date.parse('2026-12-03T15:55:30Z')
    const now = () => at
    const iso = ms => new Date(ms).toISOString()
    const provenance = { bundleId: 'confirmed', issuedAt: iso(at - 15000), sourceValidUntil: iso(at + 90000) }
    let cross = false, projects = 0
    const snapshots = createPresentationSnapshots({ now })
    const producer = createForecastProducer({
      reader: { async read() { return {} } },
      snapshots, lastWeather: createLastWeatherForecast({ now }), now,
      projectPresentation: (_, { nowMs }) => {
        projects++
        const nextEvaluationAt = cross ? nowMs + 1 : nowMs + 20000
        return { data: { days: [{ date: '2026-12-03' }] }, hourlyData: { icons: [{ rainLabel: '0.07″' }] },
          provenance, validUntil: provenance.sourceValidUntil, nextEvaluationAt }
      },
      companionViews: { 'thermal-model': (_, { dailySnapshot }) => {
        if (!cross) return dailySnapshot
        if (phase === 'before serialization') {
          at += 2
          return dailySnapshot
        }
        return { ...dailySnapshot, data: { toJSON() {
          at += 2
          return dailySnapshot.data
        } } }
      } },
    })
    t.after(() => { producer.close(); snapshots.close() })
    await producer.start()
    const frames = []
    const stop = snapshots.subscribe('forecast-daily', wire => frames.push(JSON.parse(wire)))
    t.after(stop)
    cross = true
    await producer.refresh()

    assert.equal(projects, 3)
    assert.deepEqual(frames.map(frame => frame.status), ['available', 'stale'])
    assert.deepEqual(frames[1].provenance, provenance)
    assert.equal(frames[1].validUntil, null)
    assert.equal(frames[1].data.days.length, 1)
    assert.equal(JSON.parse(snapshots.read('forecast-hourly')).data.icons[0].rainLabel, '0.07″')
    const thermal = JSON.parse(snapshots.read('thermal-model'))
    assert.equal(thermal.status, 'unavailable')
    assert.equal(thermal.data, null)
  })
}

test('Energy and Storage retain prepared values independently of weather through expiry and restart', async t => {
  const directory = await mkdtemp(join(tmpdir(), 'earthship-last-companion-'))
  const path = join(directory, 'shared-v1.json')
  t.after(() => rm(directory, { recursive: true, force: true }))
  let at = Date.parse('2026-12-05T11:50:15Z')
  const now = () => at
  const iso = ms => new Date(ms).toISOString()
  const first = { stateId: 'first-state', bundleId: 'first', issuedAt: iso(at), sourceValidUntil: iso(at + 15000) }
  const energy = {
    remainingLabel: '3 kWh potential left', predictionLabel: '3 kWh potential remaining today',
    curtailmentActive: true, curtailmentLabel: '1 kWh', outlookNote: '3-hour potential energy',
    periods: [{ at: iso(at + 10000), valueLabel: '3.0' }],
  }
  const storage = {
    lowLabel: 'Predicted low SoC 37% · Sat, 5:05 AM · dashed',
    forecast: { points: [[at + 10000, 37]] },
    cutoffEstimate: { title: 'Potential unmet demand', horizons: [{}] },
  }
  let issue = first, offline = false, storageAvailable = true
  const prepare = data => at < Date.parse(issue.sourceValidUntil)
    ? { data, provenance: issue, validUntil: issue.sourceValidUntil }
    : null
  function system() {
    const snapshots = createPresentationSnapshots({ now })
    const lastWeather = createLastWeatherForecast({ path, now })
    const producer = createForecastProducer({
      snapshots, lastWeather, now, projectPresentation: () => null,
      reader: { async read() { if (offline) throw Error('offline'); return {} } },
      companionViews: { 'energy-forecast': () => prepare(energy), 'storage-forecast': () => storageAvailable ? prepare(storage) : null },
    })
    t.after(() => { producer.close(); snapshots.close() })
    return { producer, lastWeather, read: name => JSON.parse(snapshots.read(name)) }
  }

  const initial = system()
  await initial.producer.start()
  await initial.lastWeather.settled()
  assert.equal(initial.read('forecast-daily').status, 'unavailable')
  assert.equal(initial.read('energy-forecast').status, 'available')
  assert.equal(initial.read('storage-forecast').status, 'available')
  at += 15000
  for (const scope of ['energy-forecast', 'storage-forecast']) {
    const view = initial.read(scope)
    assert.equal(view.status, 'stale')
    assert.equal(view.reason, 'source-expired')
    assert.equal(view.validUntil, null)
    assert.deepEqual(view.provenance, first)
    assert.match(view.data.lastForecastLabel, /Last forecast/)
  }
  assert.deepEqual(initial.read('energy-forecast').data.periods, energy.periods)
  assert.equal(initial.read('energy-forecast').data.curtailmentActive, false)
  assert.match(initial.read('energy-forecast').data.remainingLabel, /Last forecast · 3 kWh/)
  assert.deepEqual(initial.read('storage-forecast').data.forecast.points, storage.forecast.points)
  assert.equal(initial.read('storage-forecast').data.cutoffEstimate, null)
  assert.match(initial.read('storage-forecast').data.lowLabel, /Last forecast low SoC 37%/)

  initial.producer.close()
  offline = true
  const restart = system()
  await restart.producer.start()
  assert.equal(restart.read('energy-forecast').status, 'stale')
  assert.deepEqual(restart.read('storage-forecast').provenance, first)
  assert.equal(restart.read('thermal-model').data, null)

  issue = { ...first, stateId: 'second-state', bundleId: 'second', issuedAt: iso(at), sourceValidUntil: iso(at + 15000) }
  offline = false
  storageAvailable = false
  await restart.producer.refresh()
  assert.equal(restart.read('energy-forecast').status, 'available')
  assert.deepEqual(restart.read('energy-forecast').provenance, issue)
  assert.equal(restart.read('storage-forecast').status, 'stale')
  assert.deepEqual(restart.read('storage-forecast').provenance, first)
  await restart.lastWeather.settled()

  const archive = JSON.parse(await readFile(path, 'utf8'))
  archive.companions['energy-forecast'].data.periods = Array(25).fill(energy.periods[0])
  await writeFile(path, JSON.stringify(archive))
  offline = true
  const damaged = system()
  await damaged.producer.start()
  assert.equal(damaged.read('energy-forecast').status, 'unavailable')
  assert.equal(damaged.read('storage-forecast').status, 'stale')
})

test('thermal display retains the last conditional trajectory without advice through source loss and restart', async t => {
  const directory = await mkdtemp(join(tmpdir(), 'earthship-last-thermal-'))
  t.after(() => rm(directory, { recursive: true, force: true }))
  const path = join(directory, 'last.json')
  const issue = Date.parse('2026-12-06T21:30:15Z')
  let at = issue + 1000, available = true
  const now = () => at
  const provenance = { stateId: 'current-state', bundleId: 'thermal-bundle',
    issuedAt: new Date(issue).toISOString(), sourceValidUntil: new Date(issue + 300000).toISOString() }
  const plot = { series: [{ data: [60, 61] }] }
  function runtime() {
    const snapshots = createPresentationSnapshots({ now }), lastWeather = createLastWeatherForecast({ path, now })
    const producer = createForecastProducer({
      reader: { async read() { return {} } }, snapshots, lastWeather, now,
      projectPresentation: () => null,
      companionViews: { 'thermal-model': () => ({
        data: available ? { card: { state: 'ready', plot, bundleId: provenance.bundleId, actionWithheld: true,
          performance: { badge: 'Current performance' }, ventWindow: 'Do not retain this' },
        advisoryActive: true, sharedAdvice: { shade: 'live only' }, climateAdvice: { ventilation: 'live only' } }
          : { card: { state: 'unavailable' } },
        provenance, validUntil: new Date(at + 30000).toISOString(),
      }) },
    })
    t.after(() => { producer.close(); snapshots.close() })
    return { producer, lastWeather, read: () => JSON.parse(snapshots.read('thermal-model')) }
  }
  const first = runtime()
  await first.producer.start()
  assert.equal(first.read().status, 'available')
  await first.lastWeather.settled()
  available = false
  at = issue + 300001
  await first.producer.refresh()
  for (const value of [first.read(), await (async () => {
    const restarted = runtime()
    await restarted.producer.start()
    return restarted.read()
  })()]) {
    assert.equal(value.status, 'stale')
    assert.equal(value.validUntil, null)
    assert.deepEqual(value.provenance, provenance)
    assert.deepEqual(value.data.card.plot, plot)
    assert.equal(value.data.card.state, 'stale')
    assert.equal(value.data.card.actionWithheld, true)
    assert.equal(value.data.card.performance, null)
    assert.equal(value.data.card.ventWindow, null)
    assert.equal(value.data.advisoryActive, false)
    assert.equal(value.data.sharedAdvice, undefined)
    assert.equal(value.data.climateAdvice, undefined)
  }
})
