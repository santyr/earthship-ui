import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { parseHouseholdState } from '../src/lib/household/state.js'
import { forecastLineage } from '../src/server/presentation/forecastLineage.js'
import { prepareStorageForecast } from '../src/server/presentation/storageForecast.js'
import { prepareEnergyForecast } from '../src/server/presentation/energyForecast.js'
import { prepareThermalModel } from '../src/server/presentation/thermalModel.js'
import { prepareSharedForecastPanels } from '../src/server/presentation/sharedForecastPanels.js'
import { sharedDailyForecastPresentation } from '../src/server/presentation/sharedDailyForecast.js'
import { createLastWeatherForecast } from '../src/server/presentation/lastWeatherForecast.js'

const options = { sharedStateEnabled: true, nowMs: Date.parse('2026-10-31T12:01:00Z') }
const fixture = name => readFile(new URL('./fixtures/shared-state-' + name + '.json', import.meta.url), 'utf8')
const state = await parseHouseholdState(await fixture('multiday'), options)
const bundle = state.forecast
test('companion views bind only their selected product parents to the frozen forecast', () => {
  const current = { ...state, snapshot: { ...state.snapshot, snapshot_id: '1'.repeat(64) } }
  for (const [project, targets] of [
    [prepareStorageForecast, ['reported_soc']],
    [prepareEnergyForecast, ['potential_pv', 'captured_pv']],
    [prepareThermalModel, ['air_temperature', 'mass_temperature']],
    [prepareSharedForecastPanels, ['air_temperature', 'mass_temperature', 'reported_soc', 'potential_pv']],
  ]) {
    const { lineage } = project(current, options).provenance
    assert.equal(lineage.scenarioId, bundle.scenario_id)
    assert.equal(lineage.selectionId, bundle.selection_id)
    assert.equal(lineage.inputSnapshotId, bundle.input_snapshot_id)
    assert.deepEqual(lineage.products, targets.map(target => {
      const p = bundle.products.find(x => x.target === target)
      return { productId: p.product_id, parentIds: p.parent_ids }
    }))
  }
})
test('unrecognized or unbounded references never pass through to the browser', () => {
  const p = bundle.products[0]
  for (const bad of [{ parent_ids: ['private'] }, { parent_ids: Array(17).fill('a'.repeat(64)) },
    { scenario_id: 'unrelated' }, { input_snapshot_id: '0'.repeat(64) }]) {
    assert.deepEqual(forecastLineage(bundle, [{ ...p, ...bad }]), {})
  }
  assert.deepEqual(forecastLineage({ ...bundle, scenario_id: 'private' }), {})
  assert.deepEqual(forecastLineage(null), {})
})
test('retained weather keeps its original scenario and snapshot when the live issue expires', async () => {
  const raw = await fixture('fitted-weather-compact')
  let nowMs = Date.parse('2026-01-16T09:31:00Z')
  const source = await parseHouseholdState(raw, { nowMs })
  const value = sharedDailyForecastPresentation(source, { nowMs })
  assert.equal(value.provenance.lineage.inputSnapshotId, source.forecast.input_snapshot_id)
  const saved = createLastWeatherForecast({ now: () => nowMs })
  saved.remember([{ name: 'forecast-daily', value }])
  nowMs = Date.parse(source.forecast.valid_until)
  assert.equal(sharedDailyForecastPresentation(source, { nowMs }), null)
  const old = saved.read('forecast-daily')
  assert.equal(old.historical, true)
  assert.deepEqual(old.provenance.lineage, value.provenance.lineage)
})
