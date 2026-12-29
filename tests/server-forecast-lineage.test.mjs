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
  assert.deepEqual(value.provenance.lineage.weather, { weatherId: source.forecast.weather.weather_id,
    parentIds: source.forecast.weather.parent_ids })
  const saved = createLastWeatherForecast({ now: () => nowMs })
  saved.remember([{ name: 'forecast-daily', value }])
  nowMs = Date.parse(source.forecast.valid_until)
  assert.equal(sharedDailyForecastPresentation(source, { nowMs }), null)
  const old = saved.read('forecast-daily')
  assert.equal(old.historical, true)
  assert.deepEqual(old.provenance.lineage, value.provenance.lineage)
})

function irregularPv(start, hours = 24) {
  const origin = new Date(start).toISOString()
  const end = start + hours * 3600000
  const intervals = []
  for (let a = start; a < end;) {
    const b = Math.min(end, (Math.floor(a / 300000) + 1) * 300000)
    const kw = intervals.length % 2 === 0 ? 2 : 0
    intervals.push({ start: new Date(a).toISOString(), end: new Date(b).toISOString(), value: kw * (b - a) / 3600000 })
    a = b
  }
  const times = { origin, available_at: origin, valid_until: new Date(start + 900000).toISOString() }
  const product = { ...bundle.products.find(p => p.target === 'potential_pv'), ...times, horizon_end: new Date(end).toISOString(), intervals }
  return { ...state, forecast: { ...bundle, ...times, products: [product] } }
}

test('Earthship uses the same eight array-energy totals as Energy across off-grid and DST issues', () => {
  for (const issue of ['2026-12-13T21:10:15Z', '2026-03-08T07:00:15Z', '2026-11-01T06:00:15Z']) {
    const nowMs = Date.parse(issue)
    const input = irregularPv(nowMs)
    const energy = prepareEnergyForecast(input, { ...options, nowMs }).data
    const panel = prepareSharedForecastPanels(input, { nowMs }).data.panels.energy
    const row = panel.rows.find(r => r.label === 'Array potential')
    assert.equal(row.available, true)
    assert.equal(row.points.length, 8)
    assert.deepEqual(row.points.map(p => p.valueLabel), energy.periods.map(p => p.energyLabel))
    assert.deepEqual(row.points.map(p => p.valueLabel), Array(8).fill('3.0 kWh'))
    const [first, second] = row.points
    assert.equal(first.timeLabel.split('–')[1], second.timeLabel.split('–')[0])
    if (issue.startsWith('2026-03')) assert.equal(first.timeLabel, '12:00 AM–4:00 AM')
    if (issue.startsWith('2026-11')) assert.equal(first.timeLabel, '12:00 AM–2:00 AM')
  }
})

test('a short, expired or wrong-domain grid cannot masquerade as a 24-hour array outlook', () => {
  const nowMs = Date.parse('2026-12-13T21:10:15Z')
  for (const problem of ['short', 'expired', 'domain', 'gap']) {
    const input = irregularPv(nowMs, problem === 'short' ? 23 : 24)
    const product = input.forecast.products[0]
    if (problem === 'domain') product.physical_scope = 'modeled_capture'
    if (problem === 'expired') product.valid_until = product.origin
    if (problem === 'gap') product.intervals.splice(5, 1)
    const panel = prepareSharedForecastPanels(input, { nowMs }).data.panels.energy
    const row = panel.rows.find(r => r.label === 'Array potential')
    assert.equal(row.available, false, problem)
    assert.deepEqual(row.points, [])
  }
})

test('weather references are bounded to the selected scenario and copied without detail', () => {
  const weather = { weather_id: '1'.repeat(64), parent_ids: ['2'.repeat(64)],
    input_snapshot_id: '3'.repeat(64), scenario_id: 'baseline', detail: { private: true } }
  const bundle = { weather, input_snapshot_id: weather.input_snapshot_id,
    selection_id: '4'.repeat(64), scenario_id: 'baseline' }
  const project = w => forecastLineage({ ...bundle, weather: w }, [], { includeWeather: true })
  const ref = project(weather).lineage.weather
  assert.deepEqual(ref, { weatherId: weather.weather_id, parentIds: [...weather.parent_ids] })
  assert.notEqual(ref.parentIds, weather.parent_ids)
  assert.equal(forecastLineage(bundle).lineage.weather, undefined)
  for (const bad of [{ scenario_id: 'other' }, { input_snapshot_id: '5'.repeat(64) },
    { weather_id: 'raw' }, { parent_ids: [] }, { parent_ids: ['text'] },
    { parent_ids: Array(65).fill('6'.repeat(64)) }]) {
    assert.deepEqual(project({ ...weather, ...bad }), {})
  }
  assert.deepEqual(project(null), {})
})
