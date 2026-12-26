import test from 'node:test'
import assert from 'node:assert/strict'
import { prepareHouseholdAdvice, householdAdviceSource, householdAdviceHeaderSource } from '../src/server/presentation/householdAdvice.js'

const issued = '2026-12-13T06:30:15Z'
const now = Date.parse(issued)
const deadline = '2026-12-13T06:45:15Z'
function sample() {
  const refs = { bundle_id: 'a'.repeat(64), input_snapshot_id: 'b'.repeat(64),
    valid_until: deadline, scenario_id: 'baseline' }
  return {
    published_at: issued, forecast: { ...refs },
    advisories: {
      ...refs, schema: 'earthship-household-advisory/v1', advisory_id: 'c'.repeat(64),
      policy_id: 'd'.repeat(64), automatic_actuation: false, evaluated_at: issued,
      reasons: ['pending_energy_policy', 'retained_baseline_comfort_comparison', 'thermal_action_effects_unqualified'],
      suggestions: [{ text: 'Indoor temperature may fall.', domains: ['thermal'] }],
      outlook: { status: 'unavailable', reason: 'reserve_policy_unset', minimum_soc_pct: 84.61,
        minimum_at: '2026-12-13T14:30:15Z', valid_until: deadline, first_cutoff_at: null,
        improvement_started_at: null, improvement_issues: [], last_valid_status: null, last_valid_issue_id: null },
    },
  }
}

test('distinguish a missing reserve target from a missing forecast and retain domain boundaries', () => {
  const state = sample()
  const before = structuredClone(state)
  const { views, energyOutlook, nextEvaluationAt } = prepareHouseholdAdvice(state, now)
  assert.equal(energyOutlook.status, 'unavailable')
  assert.match(energyOutlook.label, /no approved reserve target/)
  assert.match(energyOutlook.minimumLabel, /84\.6%.*MST/)
  assert.equal(views.all.text, views.thermal.text)
  assert.equal(views.energy.text, 'Energy advice pending policy approval')
  assert.equal(views.shades.text, 'Shade effects unqualified')
  assert.equal(views.ventilation.text, 'Ventilation effects unqualified')
  assert.match(views.all.reasonsLabel, /baseline forecast/)
  assert.match(views.all.reasonsLabel, /have not been verified/)
  assert.equal(views.all.scenarioLabel, 'Baseline forecast · advice only')
  assert.doesNotMatch(JSON.stringify(views), /_/)
  assert.equal(nextEvaluationAt, Date.parse(deadline))
  assert.deepEqual(state, before)
  state.advisories.outlook.minimum_soc_pct = null
  assert.equal(prepareHouseholdAdvice(state, now).energyOutlook.label, 'Outlook unavailable')
})

test('hold the prior warning until recovery and keep critical measured warnings distinct', () => {
  const state = sample()
  const outlook = state.advisories.outlook
  for (const status of ['cutoff_risk', 'conserve', 'plan_ahead']) {
    Object.assign(outlook, { status, reason: 'deescalation_pending' })
    const result = prepareHouseholdAdvice(state, now).energyOutlook
    assert.equal(result.status, status)
    assert.match(result.label, /waiting for sustained improvement/)
  }
  Object.assign(outlook, { status: 'actual_critical', reason: 'fresh_measured_critical' })
  assert.equal(prepareHouseholdAdvice(state, now).energyOutlook.label, 'Critical measured battery reserve')
})

test('expiry, withdrawn advice and wrong bundle clear all explanations and minima', () => {
  for (const mode of ['expiry', 'withdrawn', 'mismatch']) {
    const state = sample()
    if (mode === 'withdrawn') state.applicability = { products: { advisories: { available: false } } }
    if (mode === 'mismatch') state.forecast.bundle_id = 'e'.repeat(64)
    const result = prepareHouseholdAdvice(state, mode === 'expiry' ? Date.parse(deadline) : now)
    assert.equal(result.energyOutlook.minimumLabel, null)
    assert.equal(result.energyOutlook.label, 'Outlook unavailable')
    for (const view of Object.values(result.views)) {
      assert.equal(view.available, false)
      assert.equal(view.reasonsLabel + view.scenarioLabel, '')
    }
  }
})

test('unknown reason identifiers and proposed scenario IDs stay out of public labels', () => {
  const state = sample()
  state.advisories.reasons = Array(32).fill('other_internal_reason')
  state.forecast.scenario_id = state.advisories.scenario_id = 'internal_scenario'
  const { views } = prepareHouseholdAdvice(state, now)
  assert.equal(views.all.reasonsLabel, 'Additional guidance is unavailable.')
  assert.equal(views.all.scenarioLabel, 'Proposed scenario · advice only')
  state.advisories.scenario_id = null
  assert.equal(prepareHouseholdAdvice(state, now).views.energy.scenarioLabel, 'Advice only')
})

test('explain battery forecast limitations independently of thermal suggestions and reserve approval', () => {
  for (const [reason, pattern] of [
    ['ambiguous_storage_forecast', /multiple battery forecasts/i],
    ['storage_scope_mismatch', /battery forecast.*incompatible/i],
    ['storage_forecast_unavailable', /battery forecast is unavailable/i],
    ['storage_forecast_outside_window', /battery forecast is outside/i],
  ]) {
    const state = sample()
    state.advisories.reasons.push(reason)
    Object.assign(state.advisories.outlook, { minimum_soc_pct: null, minimum_at: null })
    const { views, energyOutlook } = prepareHouseholdAdvice(state, now)
    assert.match(views.energy.text, pattern)
    assert.match(views.energy.reasonsLabel, pattern)
    assert.match(views.energy.reasonsLabel, /policy approval/)
    assert.match(energyOutlook.label, pattern)
    assert.equal(energyOutlook.minimumLabel, null)
    assert.equal(views.all.text, 'Indoor temperature may fall.')
    assert.equal(views.thermal.text, views.all.text)
    assert.doesNotMatch(JSON.stringify(prepareHouseholdAdvice(state, Date.parse(deadline))), pattern)
  }
})

test('current battery configuration withdrawal withholds earlier suggestions and explains why', () => {
  const state = sample()
  state.applicability = { products: { advisories: { available: false, reason: 'bank_configuration_changed_or_unbound' } } }
  const result = prepareHouseholdAdvice(state, now)
  assert.equal(result.views.all.available, false)
  assert.match(result.views.all.text, /current battery configuration/)
  assert.match(result.energyOutlook.label, /current battery configuration/)
  assert.doesNotMatch(JSON.stringify(result), /Indoor temperature|84\.6/)
  assert.equal(prepareHouseholdAdvice(state, Date.parse(deadline)).views.all.text, 'Awaiting fresh evidence')
})

test('a storage limitation cannot override a fresh measured warning', () => {
  const state = sample()
  state.advisories.reasons = ['storage_forecast_unavailable', 'fresh_measured_critical_precedes_scenarios']
  state.advisories.suggestions = [{text: 'Preserve essential loads.', domains: ['energy']}]
  Object.assign(state.advisories.outlook, {status: 'actual_critical', reason: 'fresh_measured_critical',
    minimum_at: null, minimum_soc_pct: null})
  const result = prepareHouseholdAdvice(state, now)
  assert.equal(result.energyOutlook.label, 'Critical measured battery reserve')
  assert.equal(result.views.energy.text, 'Preserve essential loads.')
  assert.match(result.views.energy.reasonsLabel, /battery forecast is unavailable/i)
})

test('unknown, expired and future withdrawal contexts keep the ordinary fallback', () => {
  for (const [reason, time] of [['internal_status', now], ['bank_configuration_changed_or_unbound', now - 1],
    ['bank_configuration_changed_or_unbound', Date.parse(deadline)]]) {
    const state = sample()
    state.applicability = { products: { advisories: { available: false, reason } } }
    const result = prepareHouseholdAdvice(state, time)
    assert.equal(result.views.all.text, 'Awaiting fresh evidence')
    assert.equal(result.energyOutlook.label, 'Outlook unavailable')
  }
})

test('header and detail transport follow withdrawal and expiry without exporting old suggestions', () => {
  const state = sample()
  state.applicability = { products: { advisories: { available: false, reason: 'bank_configuration_changed_or_unbound' } } }
  let at = now
  const source = { read(scope) {
    assert.equal(scope, 'thermal-model')
    const current = prepareHouseholdAdvice(state, at)
    return JSON.stringify({ scope, validUntil: deadline, data: { sharedAdvice: current.views, unrelated: 'unused' },
      provenance: current.provenance })
  } }
  const details = householdAdviceSource(source), header = householdAdviceHeaderSource(source)
  for (at of [now, Date.parse(deadline)]) {
    const wire = details.read(), summary = header.read()
    assert.doesNotMatch(wire + summary, /Indoor temperature|unused|bank_configuration_changed_or_unbound/)
    assert.equal(JSON.parse(wire).data.sharedAdvice.all.text, JSON.parse(summary).data.text)
    assert.equal(JSON.parse(wire).validUntil, deadline)
    assert.match(JSON.parse(summary).data.text, at === now ? /battery configuration/ : /Awaiting fresh evidence/)
  }
})

test('thermal transition explains the wait only during the original issue', () => {
  for (const [code, message] of [
    ['thermal_forecast_configuration_changed', /current configuration/],
    ['thermal_forecast_sensor_identity_changed', /current sensor sources/],
  ]) {
    const state = sample()
    state.advisories.reasons = [code]
    state.advisories.suggestions = []
    const { views } = prepareHouseholdAdvice(state, now)
    assert.match(views.thermal.text, message)
    assert.equal(views.all.text, views.thermal.text)
    assert.equal(views.thermal.reasonsLabel, views.thermal.text)
    assert.equal(views.energy.text, 'No current suggestion')
    state.advisories.suggestions.push({ domains: ['energy'], text: 'Conserve' })
    assert.equal(prepareHouseholdAdvice(state, now).views.all.text, 'Conserve')
    const expired = prepareHouseholdAdvice(state, Date.parse(deadline)).views.thermal
    assert.equal(expired.text, 'Awaiting fresh evidence')
    assert.equal(expired.reasonsLabel, '')
  }
})

const stageKey = 'energy/charge_controller/phase/source_update_context'
function withStorage() {
  const state = sample()
  const mapping = '577361e585f10acede0887829a8aa8d12ed26f5eb976c4af64d86db713e025b8'
  state.snapshot = { fields: { [stageKey]: { key: stageKey, value: 'absorption', status: 'available',
    kind: 'derived_estimate', unit: 'enum', value_type: 'enum', temporal_kind: 'enum_state',
    source_id: 'ChargerStatus:validated_native_code_context', transform_version: 'charger_stage_context/v1',
    source_epoch: mapping, mapping_epoch: mapping, observed_at: issued, available_at: issued,
    max_age_seconds: 120, valid_until: '2026-12-13T06:31:15Z' } } }
  state.forecast.available_at = issued
  state.forecast.products = [{ target: 'reported_soc', entity_id: 'battery_bank', physical_scope: 'nominal_storage',
    unit: 'percent', temporal_kind: 'point', quality: 'conditional', scenario_id: 'baseline', origin: issued,
    available_at: issued, valid_until: deadline, horizon_end: '2026-12-14T06:30:15Z',
    intervals: [{ end: '2026-12-14T06:30:15Z', value: 100 }],
    uncertainty: { qualification: 'provisional', assumptions: { charge_completion_modeled: false } } }]
  return state
}

test('reserve basis separates the forecast horizon, controller stage and charge completion', () => {
  const state = withStorage()
  const view = prepareHouseholdAdvice(state, now)
  assert.match(view.energyOutlook.basisLabel, /24 hours.*Sat, 11:30 PM MST.*Sun, 11:30 PM MST/)
  assert.match(view.energyOutlook.basisLabel, /provisional/i)
  assert.match(view.energyOutlook.basisLabel, /Absorption.*completion unknown/i)
  assert.doesNotMatch(view.energyOutlook.basisLabel, /0 min|fully charged/)
  assert.equal(view.nextEvaluationAt, now + 60000)
  const later = prepareHouseholdAdvice(state, now + 60000)
  assert.doesNotMatch(later.energyOutlook.basisLabel, /Absorption/)
  assert.match(later.energyOutlook.basisLabel, /stage unavailable/i)
  assert.equal(later.energyOutlook.minimumLabel, view.energyOutlook.minimumLabel)
  assert.equal(later.nextEvaluationAt, Date.parse(deadline))
})

test('stage requires the original mapping, evidence clocks, and a current field', () => {
  for (const patch of [{status:'unavailable'}, {value:'unknown'}, {source_epoch:'a'.repeat(64)},
    {mapping_epoch:'a'.repeat(64)}, {observed_at:deadline}, {available_at:deadline},
    {observed_at:'2026-12-13T06:28:14Z'}, {valid_until:'invalid'}, {max_age_seconds:null}]) {
    const state = withStorage()
    Object.assign(state.snapshot.fields[stageKey], patch)
    const result = prepareHouseholdAdvice(state, now)
    assert.match(result.energyOutlook.basisLabel, /stage unavailable/i)
    assert.equal(result.nextEvaluationAt, Date.parse(deadline))
  }
})

test('expired advice and withdrawn storage never retain the previous forecast basis', () => {
  const state = withStorage()
  assert.equal(prepareHouseholdAdvice(state, Date.parse(deadline)).energyOutlook.basisLabel, null)
  state.applicability = { products: { reported_soc: { available: false } } }
  assert.equal(prepareHouseholdAdvice(state, now).energyOutlook.basisLabel, null)
})

test('all nine native stages preserve unknown completion and never infer direction', () => {
  for (const [stage, label] of Object.entries({not_charging:'Not charging',bulk:'Bulk',absorption:'Absorption',
    overcharge:'Overcharge',equalize:'Equalize',float:'Float',no_float:'No float',constant_vi:'Constant VI',disabled:'Disabled'})) {
    const state = withStorage()
    state.snapshot.fields[stageKey].value = stage
    const { basisLabel } = prepareHouseholdAdvice(state, now).energyOutlook
    assert.ok(basisLabel.includes(label))
    assert.match(basisLabel,/completion unknown/)
    assert.doesNotMatch(basisLabel,/discharging|fully charged|0 min/)
  }
})

test('battery horizon uses elapsed time and both Denver offsets over fall-back', () => {
  const state = withStorage()
  const product = state.forecast.products[0]
  product.origin = '2026-11-01T07:30:00Z'
  product.horizon_end = product.intervals[0].end = '2026-11-02T07:30:00Z'
  const { basisLabel } = prepareHouseholdAdvice(state, now).energyOutlook
  assert.match(basisLabel, /24 hours.*1:30 AM MDT.*12:30 AM MST/)
})

test('thermal failure cannot hide or renew independent advice through replay, expiry and disconnect', async t => {
  const { createPresentationSnapshots } = await import('../src/server/presentation/snapshots.js')
  const { createForecastProducer } = await import('../src/server/presentation/forecastProducer.js')
  const { projectedSnapshotSource } = await import('../src/server/presentation/projectedSnapshotSource.js')
  const state = sample()
  state.state_id = 'e'.repeat(64)
  state.forecast.selection_id = 'f'.repeat(64)
  state.advisories.suggestions = [{ domains: ['energy'], text: 'Protect essential loads.' }]
  state.advisories.outlook.status = 'plan_ahead'
  const end = Date.parse(deadline)
  let at = end - 10000, connected = true, broken = false, projections = 0
  const snapshots = createPresentationSnapshots({ now: () => at })
  const archived = { historical: true, data: { card: { state: 'stale' } }, provenance: { bundleId: 'previous' } }
  const producer = createForecastProducer({
    snapshots, now: () => at, reader: { async read() {
      if (!connected) throw Error('unreachable')
      return { core: state }
    } },
    lastWeather: {
      async load() {},
      read(name) { return name === 'thermal-model' ? archived : null },
      remember(changes) { assert.ok(!changes.some(change => change.name === 'forecast-advice')) },
    },
    projectPresentation: () => null,
    projectAdvice({ core }, time) {
      projections++
      return prepareHouseholdAdvice(core, time)
    },
    companionViews: { 'thermal-model': (_, { advice }) => {
      if (broken) throw Error('thermal unavailable')
      return { data: { card: { state: 'unavailable' }, sharedAdvice: advice.views },
        provenance: {}, validUntil: deadline }
    } },
  })
  t.after(() => { producer.close(); snapshots.close() })
  const details = householdAdviceSource(snapshots, 'forecast-advice')
  const header = householdAdviceHeaderSource(snapshots, 'forecast-advice')
  const energy = projectedSnapshotSource(snapshots, 'forecast-advice', 'energy-outlook', 'energyOutlook')
  await producer.start()
  for (const [index, time] of [end - 10000, end - 1].entries()) {
    if (index) { at = time; broken = true; state.advisories.scenario_id = null; await producer.refresh() }
    const thermal = JSON.parse(snapshots.read('thermal-model'))
    assert.equal(thermal.status, 'stale')
    assert.equal(thermal.provenance.bundleId, 'previous')
    assert.equal(thermal.data.sharedAdvice, undefined)
    assert.equal(JSON.parse(details.read()).data.sharedAdvice.energy.text, 'Protect essential loads.')
    assert.equal(JSON.parse(header.read()).data.text, 'Protect essential loads.')
    const view = JSON.parse(energy.read())
    assert.equal(view.data.energyOutlook.status, 'plan_ahead')
    assert.equal(view.provenance.advice.bundleId, state.forecast.bundle_id)
    assert.equal(view.provenance.stateId, state.state_id)
    assert.equal(view.provenance.bundleId, state.forecast.bundle_id)
    assert.equal(view.provenance.lineage.selectionId, state.forecast.selection_id)
    assert.equal(view.provenance.advice.scenarioId, state.advisories.scenario_id)
    assert.equal(Date.parse(view.validUntil), end)
    assert.equal(projections, index + 1)
  }
  at = end
  assert.equal(JSON.parse(energy.read()).data.energyOutlook.status, 'unavailable')
  assert.equal(JSON.parse(header.read()).data.text, 'Awaiting fresh evidence')
  await producer.refresh()
  assert.equal(JSON.parse(details.read()).data.sharedAdvice.energy.available, false)
  connected = false
  await producer.refresh()
  for (const source of [energy, details, header]) assert.equal(JSON.parse(source.read()).data, null)
})

test('reserve basis carries the selected storage parents only until product expiry', () => {
  const state = withStorage()
  state.forecast.selection_id = '1'.repeat(64)
  const [storage] = state.forecast.products
  const until = now + 30000
  Object.assign(storage, { product_id: '2'.repeat(64), parent_ids: ['3'.repeat(64)],
    input_snapshot_id: state.forecast.input_snapshot_id, valid_until: new Date(until).toISOString() })
  const result = prepareHouseholdAdvice(state, now)
  assert.deepEqual(result.parents.lineage.products, [{ productId: storage.product_id, parentIds: storage.parent_ids }])
  assert.equal(result.nextEvaluationAt, until)
  const expired = prepareHouseholdAdvice(state, until)
  assert.deepEqual(expired.parents.lineage.products, [])
  assert.equal(expired.energyOutlook.basisLabel, null)
})
