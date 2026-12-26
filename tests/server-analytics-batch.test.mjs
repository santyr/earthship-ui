import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { parseHouseholdState } from '../src/lib/household/state.js'
import { prepareEnergyAnalytics } from '../src/server/presentation/energyAnalytics.js'
import { createForecastProducer } from '../src/server/presentation/forecastProducer.js'
import { createPresentationSnapshots } from '../src/server/presentation/snapshots.js'
import { energyAnalyticsFixture } from './fixtures/energyAnalytics.js'

const nowMs = Date.parse('2026-10-31T12:01:00Z')
const state = await parseHouseholdState(await readFile(new URL('./fixtures/shared-state-multiday.json', import.meta.url), 'utf8'), { nowMs })
const raw = JSON.stringify(energyAnalyticsFixture())

test('analytics references only the products used by the selected forecast', () => {
  const { provenance } = prepareEnergyAnalytics({ raw, state }, { nowMs, sharedStateEnabled: true })
  assert.equal(provenance.lineage.selectionId, state.forecast.selection_id)
  assert.equal(provenance.lineage.inputSnapshotId, state.forecast.input_snapshot_id)
  assert.equal(provenance.lineage.scenarioId, state.forecast.scenario_id)
  const targets = ['potential_pv', 'reported_soc', 'air_temperature']
  assert.deepEqual(provenance.lineage.products, state.forecast.products.filter(p => targets.includes(p.target))
    .map(p => ({ productId: p.product_id, parentIds: p.parent_ids })))
  assert.equal(prepareEnergyAnalytics({ raw }, { nowMs }).provenance.lineage, undefined)
})

test('pending report never holds up forecasts or restores a previous core', async t => {
  let core = state, at = nowMs
  const timers = new Map()
  const clock = { now: () => at, schedule: (fn, ms) => { timers.set(fn, ms); return fn }, cancel: fn => timers.delete(fn) }
  const snapshots = createPresentationSnapshots(clock)
  const read = name => JSON.parse(snapshots.read(name))
  const reports = []
  const producer = createForecastProducer({ ...clock, snapshots,
    reader: { async read() { if (!core) throw Error('offline'); return { core } } },
    projectPresentation: ({ core }) => ({ data: { days: [1] }, provenance: { stateId: core.state_id }, validUntil: core.forecast.valid_until }),
    readAnalytics: () => new Promise(resolve => reports.push(resolve)),
  })
  t.after(() => { producer.close(); snapshots.close() })
  const seen = []
  snapshots.subscribe('forecast-daily', () => seen.push(read('energy-analytics').provenance?.stateId))
  assert.deepEqual(seen.splice(0), [undefined]) // initial unavailable envelope
  await producer.start()
  assert.equal(read('forecast-daily').status, 'available')
  core = { ...state, state_id: 'e'.repeat(64) }
  await producer.refresh()
  assert.deepEqual(seen, [state.state_id, core.state_id])
  reports.shift()(raw)
  await new Promise(setImmediate)
  const latest = read('energy-analytics')
  assert.equal(latest.provenance.stateId, core.state_id)
  assert.equal(latest.data.available, true)
  core = null
  await producer.refresh()
  const offline = read('energy-analytics')
  assert.equal(offline.provenance.stateId, null)
  assert.equal(offline.data.available, true)
  assert.equal(offline.provenance.reportSha256, latest.provenance.reportSha256)
  at += 30001
  assert.equal(read('energy-analytics').data?.available ?? false, false)
  producer.close()
  snapshots.close()
  assert.equal(timers.size, 0)
})

test('analytics failures and completion after shutdown cannot affect the forecast or reschedule work', async () => {
  const timers = new Set()
  const clock = { now: () => nowMs, schedule: fn => { timers.add(fn); return fn }, cancel: fn => timers.delete(fn) }
  const snapshots = createPresentationSnapshots(clock)
  let finish, calls = 0
  const producer = createForecastProducer({ ...clock, snapshots,
    reader: { async read() { return { core: state } } },
    readAnalytics: async () => {
      if (++calls === 1) throw Error('report missing')
      return new Promise(resolve => { finish = resolve })
    },
    projectPresentation: () => ({ data: { days: [1] }, provenance: {}, validUntil: state.forecast.valid_until }),
  })
  await producer.start()
  assert.equal(JSON.parse(snapshots.read('forecast-daily')).status, 'available')
  assert.equal(JSON.parse(snapshots.read('energy-analytics')).data.available, false)
  const poll = [...timers].find(fn => fn.name === 'refreshReport')
  timers.delete(poll)
  const pending = poll()
  producer.close()
  snapshots.close()
  finish(raw)
  await pending
  assert.equal(timers.size, 0)
})
