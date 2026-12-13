import test from 'node:test'
import assert from 'node:assert/strict'
import { prepareHouseholdAdvice } from '../src/server/presentation/householdAdvice.js'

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
