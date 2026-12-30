// Offline check of an old, proposed, then restored UI on the same captured
// issuer. Pair with review_household_issue.py for source and marker custody.
// No clocks or values from today's service, no network and no selection.
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFile, stat } from 'node:fs/promises'
import { join, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'

const hash = bytes => createHash('sha256').update(bytes).digest('hex')
const parse = data => JSON.parse(data.toString())
const captureLimit = 512 * 1024
async function original(file, limit) {
  const info = await stat(file)
  assert(info.isFile() && info.size <= limit)
  const body = await readFile(file)
  assert.equal(body.length, info.size)
  return body
}

async function retained(root) {
  const receipts = parse(await original(join(root, 'receipts.json'), 8192))
  const rows = {}
  for (const name of ['state', 'thermal', 'item', 'storage', 'pv']) {
    const wire = await original(join(root, name + '.json'), name === 'state' ? captureLimit : 65536)
    const ref = receipts[name]
    assert.equal(hash(wire), ref.sha)
    assert.equal(wire.length, ref.bytes)
    rows[name] = parse(wire)
    if (name === 'state') rows.wire = wire.toString()
  }
  rows.at = Date.parse(receipts.thermal.end)
  const { state, item, at, thermal } = rows
  assert(Date.parse(state.published_at) <= at && at < Date.parse(state.forecast.valid_until))
  assert.equal(state.state_id, item.state_id)
  assert.equal(state.forecast.bundle_id, item.bundle_id)
  assert.equal(state.advisories.advisory_id, item.advisory_id)
  for (const view of [thermal, rows.storage, rows.pv]) {
    assert.equal(view.provenance.stateId, state.state_id)
    assert.equal(view.provenance.bundleId, item.bundle_id)
  }
  rows.path = join(root, 'state.json')
  return rows
}

async function exercise(folder, sample, current) {
  const load = name => import(pathToFileURL(join(folder, 'src/server/presentation', name + '.js')))
  const { createSharedStateReader } = await load('sharedStateReader')
  const { createForecastInputsReader } = await load('forecastInputsReader')
  const { createPresentationSnapshots } = await load('snapshots')
  const { createForecastProducer } = await load('forecastProducer')
  const { prepareForecastWithDetails } = await load('forecastDetails')
  const { prepareEnergyForecast } = await load('energyForecast')
  const { prepareStorageForecast } = await load('storageForecast')
  const { prepareSharedForecastPanels } = await load('sharedForecastPanels')
  const { prepareHouseholdAdvice } = await load('householdAdvice')
  const { prepareThermalModel } = await load('thermalModel')
  const { prepareSolarOutlook } = current ? await load('solarOutlook') : {}
  const { state, thermal, at, item } = sample
  let clock = at
  const now = () => clock
  const coreReader = createSharedStateReader({ path: sample.path, now })
  const timers = new Set()
  const tick = { now, schedule(fn) { timers.add(fn); return fn }, cancel: fn => timers.delete(fn) }
  const snapshots = createPresentationSnapshots(tick)
  let successful = true, reads = 0
  const source = createForecastInputsReader({ coreReader,
    supplementReader: { read() { return {} }, close() {} } })
  const reader = { read() {
    reads++
    if (!successful) throw Error('Fixture loss')
    return source.read()
  } }
  const from = fn => ({ core }, options) => fn(core, { ...options, sharedStateEnabled: true })
  const producer = createForecastProducer({ reader, snapshots, ...tick,
    projectPresentation: (input, opts) => prepareForecastWithDetails(input, { ...opts, sharedStateEnabled: true }),
    projectAdvice: ({ core, comparison }, t) => prepareHouseholdAdvice(core, t, comparison),
    companionViews: {
      'energy-forecast': from(prepareEnergyForecast), 'storage-forecast': from(prepareStorageForecast),
      'thermal-model': from(prepareThermalModel), 'shared-forecast-panels': from(prepareSharedForecastPanels),
      ...(current ? { 'solar-outlook': from(prepareSolarOutlook) } : {}),
    } })
  const read = name => JSON.parse(snapshots.read(name))
  const refreshed = async () => {
    const before = reads
    await Promise.all([producer.refresh(), producer.refresh(), producer.refresh()])
    assert.equal(reads, before + 1)
  }
  try {
    await producer.start()
    assert.equal(reads, 1)
    assert.equal(await coreReader.readOriginal(), sample.wire)
    const shared = {}
    for (const name of ['forecast-daily', 'forecast-hourly', 'forecast-advice', 'shared-forecast-panels',
      'thermal-model', 'storage-forecast', 'energy-forecast']) {
      const v = read(name)
      assert.equal(v.status, 'available', name + ' ' + v.reason)
      assert.equal(v.provenance.stateId, state.state_id)
      assert.equal(v.provenance.bundleId, item.bundle_id)
      assert(at < Date.parse(v.validUntil) && Date.parse(v.validUntil) <= Date.parse(state.forecast.valid_until))
      shared[name] = hash(JSON.stringify([v.data, v.provenance, v.validUntil]))
    }
    const advice = read('forecast-advice')
    assert.equal(advice.provenance.advice.advisoryId, item.advisory_id)
    assert.deepEqual(advice.data.sharedAdvice, thermal.data.sharedAdvice)
    assert.deepEqual(advice.data.energyOutlook, thermal.data.energyOutlook)
    assert.deepEqual(read('storage-forecast').data.forecast.points, sample.storage.data.forecast.points)
    assert.deepEqual(read('energy-forecast').data.periods, sample.pv.data.periods)
    const summary = { shared: hash(JSON.stringify(shared)) }
    if (current) {
      const name = 'solar-outlook'
      const { status, provenance: p, data: s, validUntil } = read(name)
      assert.equal(status, 'available')
      assert.equal(p.stateId, state.state_id)
      assert.equal(p.bundleId, item.bundle_id)
      assert.equal(p.advisoryId, item.advisory_id)
      assert.equal(s.rows.length, 24)
      assert.deepEqual([s.automatic_actuation, p.automaticActuation], [false, false])
      assert.equal(p.results.inputSnapshotId, state.forecast.input_snapshot_id)
      assert.equal(p.results.selectionId, state.forecast.selection_id)
      assert.equal(p.results.scenarioId, 'baseline')
      assert.equal(p.resourceId, null) // This witness predates the surface products.
      assert.equal(s.resource, 'Unavailable')
      const metric = label => s.metrics.find(row => row[0] === label)[1]
      assert.equal(metric('Unshaded heat to midnight'), 'Unavailable')
      assert(metric('Array potential · 24 h').includes('kWh DC'))
      assert(metric('Battery low · 24 h').includes('%'))
      assert(!s.pvLabel.includes('Unavailable'))
      assert(!s.previous && !p.historical)
      assert(Date.parse(validUntil) <= Date.parse(state.forecast.valid_until))
      const first = JSON.stringify(s)
      successful = false
      await refreshed()
      assert.notEqual(read(name).status, 'available')
      successful = true
      await refreshed()
      assert.equal(JSON.stringify(read(name).data), first)
      clock = Date.parse(state.forecast.valid_until)
      await refreshed()
      assert.notEqual(read(name).status, 'available')
      summary.companion = { rows: s.rows.length, lines: s.lines.length, bytes: Buffer.byteLength(first),
        sameIssue: true, withdrawn: true, recovered: true, expired: true }
    }
    return summary
  } finally {
    producer.close()
    source.close()
    snapshots.close()
    assert.equal(timers.size, 0)
    assert.equal(snapshots.statistics.subscribers, 0)
    assert.equal(coreReader.statistics.cached, false)
  }
}

const [prior, proposed, ...roots] = process.argv.slice(2)
assert(prior && proposed && roots.length > 0 && roots.length <= 12, 'prior proposed captured-directory ...')
for (const root of roots) {
  const sample = await retained(resolve(root))
  const before = await exercise(resolve(prior), sample, false)
  const candidate = await exercise(resolve(proposed), sample, true)
  const restored = await exercise(resolve(prior), sample, false)
  assert.equal(before.shared, candidate.shared)
  assert.deepEqual(restored, before)
  console.log(JSON.stringify({ generation: sample.state.generation_sequence, ...candidate,
    readback: 'captured', returnedToPrior: true, productionChanged: false }))
}
