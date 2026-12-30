import { prepareComparison } from './decisionComparison.js'
import { forecastLineage } from './forecastLineage.js'
import { projectedSnapshotSource } from './projectedSnapshotSource.js'
import { prepareEnergyOutlook, prepareStorageBasis } from './energyOutlook.js'
import { selectHouseholdAdvice, selectForecastProduct } from '../../lib/household/state.js'

// Only display known explanations. Report codes and unknown scenario IDs
// are internal identifiers and do not describe a household action.
const storageReasons = new Map([
  ['ambiguous_storage_forecast', 'Multiple battery forecasts are present.'],
  ['storage_scope_mismatch', 'The battery forecast uses incompatible measurements.'],
  ['storage_forecast_unavailable', 'The battery forecast is unavailable.'],
  ['storage_forecast_outside_window', 'The battery forecast is outside its validity period.'],
  ['bank_configuration_changed_or_unbound', 'The forecast could not be matched to the current battery configuration.'],
])
const thermalReasons = new Map([
  ['thermal_forecast_configuration_changed', 'Waiting for a thermal forecast with the current configuration.'],
  ['thermal_forecast_sensor_identity_changed', 'Waiting for a thermal forecast with the current sensor sources.'],
])
const reasons = new Map([
  ...thermalReasons,
  ...storageReasons,
  ['pending_policy', 'Advice awaits policy approval.'],
  ['pending_energy_policy', 'Energy advice awaits policy approval.'],
  ['no_feasible_or_preferred_scenario', 'No scenario met the current constraints and preferences.'],
  ['thermal_baseline_disabled', 'The baseline comfort comparison is disabled.'],
  ['retained_baseline_comfort_comparison', 'The comfort comparison uses the baseline forecast.'],
  ['thermal_action_effects_unqualified', 'The effects of shade and ventilation changes have not been verified.'],
  ['fresh_measured_critical_precedes_scenarios', 'The current battery reading takes priority over forecast scenarios.'],
])

function emptyAdviceText(domain, advice) {
  if (!advice) return 'Awaiting fresh evidence'
  if ((domain === 'all' || domain === 'energy') &&
      advice.reasons.some(reason => reason === 'pending_energy_policy' || reason === 'pending_policy')) {
    return 'Energy advice pending policy approval'
  }
  if (domain === 'thermal' || domain === 'all') {
    const reason = advice.reasons.find(code => thermalReasons.has(code))
    if (reason) return thermalReasons.get(reason)
  }
  if (advice.reasons.includes('thermal_action_effects_unqualified')) {
    if (domain === 'ventilation') return 'Ventilation effects unqualified'
    if (domain === 'shades') return 'Shade effects unqualified'
  }
  return 'No current suggestion'
}

// Fixed projections reuse the canonical selector; no raw advisory report leaves
// this boundary. Unknown UI scopes receive the same empty view as no evidence.
export function prepareHouseholdAdvice(state, nowMs, review = null) {
  const views = {}
  const advice = selectHouseholdAdvice(state, { nowMs })
  // A configuration withdrawal hides the prior advisory, including its suggestions.
  // Explain the withdrawal only while the corresponding issue is current.
  const rule = state?.applicability?.products?.advisories
  const withdrawn = rule?.available === false && rule.reason === 'bank_configuration_changed_or_unbound' &&
    Date.parse(state.published_at) <= nowMs && nowMs < Date.parse(state.forecast?.valid_until) &&
    nowMs < Date.parse(state.advisories?.valid_until)
  const limitation = withdrawn ? storageReasons.get(rule.reason)
    : storageReasons.get(advice?.reasons.find(reason => storageReasons.has(reason)))
  const comparison = advice && !limitation ? prepareComparison(state, review, nowMs) : null
  const energyOutlook = prepareEnergyOutlook(advice)
  const storage = advice && !limitation && energyOutlook.minimumLabel && Array.isArray(state.forecast.products)
    ? selectForecastProduct(state, { product: 'reported_soc', scenarioId: 'baseline', nowMs }) : null
  const basis = prepareStorageBasis(storage, state?.snapshot, nowMs)
  energyOutlook.basisLabel = basis?.label ?? null
  if (limitation && energyOutlook.status === 'unavailable' && !energyOutlook.minimumLabel) {
    energyOutlook.label = limitation
  }
  const reasonsLabel = advice
    ? [...new Set(advice.reasons.map(reason => reasons.get(reason) ?? 'Additional guidance is unavailable.'))].join(' ')
    : ''
  const scenarioLabel = !advice ? '' : advice.scenario_id === 'baseline'
    ? 'Baseline forecast · advice only'
    : advice.scenario_id ? 'Proposed scenario · advice only' : 'Advice only'
  for (const domain of ['all', 'energy', 'thermal', 'ventilation', 'shades']) {
    const suggestions = advice?.suggestions.filter(s => domain === 'all' || s.domains.includes(domain))
    const explanation = withdrawn || domain === 'energy' || domain === 'all' ? limitation : null
    views[domain] = {
      available: !!advice,
      text: suggestions?.map(s => s.text).join(' · ') || explanation || emptyAdviceText(domain, advice),
      reasonsLabel,
      scenarioLabel,
      ...(comparison ? { comparison: comparison.view } : {}),
    }
  }
  if (Buffer.byteLength(JSON.stringify(views)) > 65536) throw Error('Advice presentation bound exceeded')
  const transitions = [state?.advisories?.evaluated_at, state?.advisories?.valid_until, state?.forecast?.valid_until]
    .map(value => Date.parse(value)).filter(value => Number.isFinite(value) && value > nowMs)
  // This text carries the original opt-in, comfort limits and issue clock.
  // Never reconstruct a second set of policy thresholds from the graph.
  const comparisonText = advice?.scenario_id === 'baseline' &&
    advice.reasons.includes('retained_baseline_comfort_comparison') &&
    advice.outlook.status !== 'actual_critical' &&
    advice.suggestions.some(s => s.domains.includes('thermal')) ? views.thermal.text : null
  return { views, energyOutlook, comparisonText,
    parents: { ...forecastLineage(state?.forecast, basis ? [storage] : []), stateId: state?.state_id ?? null, bundleId: state?.forecast?.bundle_id ?? null },
    nextEvaluationAt: Math.min(basis?.expires ?? Infinity, comparison?.expires ?? Infinity, ...transitions),
    provenance: { ...(comparison ? { comparison: comparison.provenance } : {}), ...(advice && (advice.scenario_id === 'baseline' || advice.scenario_id === null) ? {
      stateId: state.state_id, bundleId: advice.bundle_id, scenarioId: advice.scenario_id,
      inputSnapshotId: advice.input_snapshot_id,
    } : {}), advisoryId: state?.advisories?.advisory_id ?? null, evaluatedAt: state?.advisories?.evaluated_at ?? null } }
}

export function householdAdviceSource(snapshots, source = 'thermal-model') {
  return projectedSnapshotSource(snapshots, source, 'household-advice', 'sharedAdvice')
}

export function householdAdviceHeaderSource(snapshots, source = 'thermal-model') {
  return projectedSnapshotSource(snapshots, source, 'household-advice-header',
    data => ({ text: data.sharedAdvice?.all?.text ?? 'Awaiting fresh evidence' }), ['advice'])
}
