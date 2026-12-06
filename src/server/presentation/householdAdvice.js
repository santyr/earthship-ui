import { projectedSnapshotSource } from './projectedSnapshotSource.js'
import { prepareEnergyOutlook } from './energyOutlook.js'
import { selectHouseholdAdvice } from '../../lib/household/state.js'

function emptyAdviceText(domain, advice) {
  if (!advice) return 'Awaiting fresh evidence'
  if ((domain === 'all' || domain === 'energy') &&
      advice.reasons.some(reason => reason === 'pending_energy_policy' || reason === 'pending_policy')) {
    return 'Energy advice pending policy approval'
  }
  if (advice.reasons.includes('thermal_action_effects_unqualified')) {
    if (domain === 'ventilation') return 'Ventilation effects unqualified'
    if (domain === 'shades') return 'Shade effects unqualified'
  }
  return 'No current suggestion'
}

// Fixed projections reuse the canonical selector; no raw advisory report leaves
// this boundary. Unknown UI scopes receive the same empty view as no evidence.
export function prepareHouseholdAdvice(state, nowMs) {
  const views = {}
  for (const domain of ['all', 'energy', 'thermal', 'ventilation', 'shades']) {
    const advice = selectHouseholdAdvice(state, { domain: domain === 'all' ? null : domain, nowMs })
    views[domain] = {
      available: !!advice,
      text: advice?.suggestions.map(s => s.text).join(' · ') || emptyAdviceText(domain, advice),
      reasonsLabel: advice?.reasons.join(' · ') ?? '',
      scenarioLabel: advice ? `Scenario ${advice.scenario_id ?? state?.forecast?.scenario_id} · human advice only` : '',
    }
  }
  if (Buffer.byteLength(JSON.stringify(views)) > 65536) throw Error('Advice presentation bound exceeded')
  const transitions = [state?.advisories?.evaluated_at, state?.advisories?.valid_until, state?.forecast?.valid_until]
    .map(value => Date.parse(value)).filter(value => Number.isFinite(value) && value > nowMs)
  return { views, energyOutlook: prepareEnergyOutlook(selectHouseholdAdvice(state, { nowMs })), nextEvaluationAt: Math.min(Infinity, ...transitions),
    provenance: { advisoryId: state?.advisories?.advisory_id ?? null, evaluatedAt: state?.advisories?.evaluated_at ?? null } }
}

export function householdAdviceSource(snapshots) {
  return projectedSnapshotSource(snapshots, 'thermal-model', 'household-advice', 'sharedAdvice')
}

export function householdAdviceHeaderSource(snapshots) {
  return projectedSnapshotSource(snapshots, 'thermal-model', 'household-advice-header',
    data => ({ text: data.sharedAdvice?.all?.text ?? 'Awaiting fresh evidence' }), ['advice'])
}
