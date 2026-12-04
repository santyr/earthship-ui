import { createHash } from 'node:crypto'
import { resolve } from 'node:path'
import { homedir } from 'node:os'
import { readObservation } from '../../lib/household/observationServer.js'
import { parseHouseholdObservation, OBSERVATION_MAX_BYTES } from '../../lib/household/observation.js'
import { parseChronologicalSummary } from '../../lib/household/chronology.js'
import { parseBatteryPerformance } from '../../lib/household/batteryPerformance.js'
import { parseCapturedPvPerformance } from '../../lib/household/capturedPvPerformance.js'
const parsers = { observation: parseHouseholdObservation, chronology: parseChronologicalSummary, battery: parseBatteryPerformance, capturedPv: parseCapturedPvPerformance }
const files = { observation: 'observation.json', chronology: 'chronological-summary.json', battery: 'battery-performance.json', capturedPv: 'captured-pv-performance.json' }
const words = value => value == null ? 'unknown' : value.replaceAll('_', ' ')
const format = new Intl.DateTimeFormat('en-US', { timeZone: 'America/Denver', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit', second: '2-digit' })
const date = value => value ? format.format(Date.parse(value)) : null
export function createHouseholdInspectionReader({ directory = resolve(homedir(), '.local/state/household-intel'), observationPath = process.env.HOUSEHOLD_OBSERVATION_CACHE, now = Date.now, read = readObservation } = {}) {
  return { async read() {
    const result = {}
    // Serial fixed-size acquisition; failures are isolated to their own panel.
    for (const [key, file] of Object.entries(files)) {
      try { result[key] = await read(key === 'observation' && observationPath ? observationPath : resolve(directory, file), now(), parsers[key], OBSERVATION_MAX_BYTES) }
      catch { result[key] = null }
    }
    return result
  } }
}
export function prepareHouseholdInspection(input, { nowMs = Date.now() } = {}) {
  let deadline = nowMs + 30000
  const parsed = {}, provenance = {}
  function transition(value) { const at = Date.parse(value); if (at > nowMs) deadline = Math.min(deadline, at) }
  for (const [key, parse] of Object.entries(parsers)) {
    const raw = input?.[key]; parsed[key] = parse(raw, { nowMs })
    provenance[key] = parsed[key] ? { sha256: createHash('sha256').update(raw).digest('hex'), generatedAt: parsed[key].generated_at ?? parsed[key].verified_at, validUntil: parsed[key].valid_until } : null
    if (parsed[key]) transition(parsed[key].valid_until)
  }
  const source = parsed.observation
  let view = null
  if (source) {
    deadline = Math.min(deadline, Date.parse(source.snapshot_as_of) + (source.snapshotAgeSeconds + 1) * 1000)
    const policy = source.policyComparison
    Object.assign(provenance.observation, { snapshotId: source.snapshot_id, receiptSha256: source.receipt_sha256,
      snapshotAsOf: source.snapshot_as_of, decisionAt: source.decision_at,
      sources: source.source_quality.map(row => ({ domain: row.domain, role: row.role, receivedAt: row.received_at, validUntil: row.valid_until })),
      policy: policy ? { evaluatedAt: policy.evaluated_at, validUntil: policy.valid_until, sourceSha256: policy.source_sha256, ruleSha256: policy.rule_sha256 } : null })
    if (policy) transition(policy.valid_until)
    for (const row of source.source_quality) transition(row.valid_until)
    view = { effectiveMode: source.effectiveMode, snapshotAgeSeconds: source.snapshotAgeSeconds,
      snapshot_as_of: date(source.snapshot_as_of), decision_at: date(source.decision_at), valid_until: date(source.valid_until), verified_at: date(source.verified_at),
      plan_status: words(source.plan_status), candidate_generation: { status: words(source.candidate_generation.status), reason: words(source.candidate_generation.reason) },
      separateAdvice: source.candidate_generation.status === 'human_advice_separate', expired: source.expired, confidence: source.confidence,
      policy_comparison: { reason: words(source.policy_comparison.reason) },
      policyComparison: policy ? { expired: policy.expired, status: policy.status, owner_reason: policy.owner_reason ? words(policy.owner_reason) : null,
        owner_scheduling: words(policy.owner_scheduling), gate: words(policy.gate), reason: words(policy.reason),
        comparisons: policy.comparisons.map(row => ({ intent_id: row.intent_id, status: words(row.status) })), evaluated_at: date(policy.evaluated_at), valid_until: date(policy.valid_until) } : null,
      model_identities: source.model_identities.map(row => ({ domain: words(row.domain), confidence: row.confidence, qualification: words(row.qualification), artifact_sha256: row.artifact_sha256, runtime_sha256: row.runtime_sha256, projection_sha256: row.projection_sha256 })),
      snapshot_id: source.snapshot_id, receipt_sha256: source.receipt_sha256,
      source_quality: source.source_quality.map(row => ({ domain: row.domain, role: words(row.role), quality_at_issue: row.quality_at_issue, current_quality: row.current_quality, reason: words(row.reason) })) }
  }
  const chronological = parsed.chronology
  const chronology = chronological ? { expired: chronological.expired, counts: chronological.counts,
    policy_comparisons: chronological.policy_comparisons, missing_evidence: chronological.missing_evidence.map(words).join(', '),
    version_groups: chronological.version_groups.map(group => ({ version_id: group.version_id, counts: group.counts,
      versions: { planner_version: words(group.versions.planner_version), runtime_sha256: group.versions.runtime_sha256, registry_sha256: group.versions.registry_sha256, config_sha256: group.versions.config_sha256,
        models: group.versions.models.map(model => ({ ...model, domain: words(model.domain) })) } })),
    last_decision_at: date(chronological.last_decision_at), generated_at: date(chronological.generated_at) } : null
  const batterySource = parsed.battery
  const battery = batterySource ? { expired: batterySource.expired, rows: ['1', '6', '12', '24'].map(hours => {
    const row = batterySource.by_horizon[hours]
    return { hours, constantLabel: row.count ? row.mae_soc_pct.constant_power.toFixed(2) : 'Collecting', holdLabel: row.count ? row.mae_soc_pct.hold_soc.toFixed(2) : 'Collecting', samplesLabel: `${row.count} / ${row.attempted_count} attempts`, days: row.unique_origin_days }
  }), last_target_at: date(batterySource.last_target_at) ?? 'Collecting', next_mature_at: date(batterySource.next_mature_at), generated_at: date(batterySource.generated_at) } : null
  const pv = parsed.capturedPv
  const capturedPv = pv ? { expired: pv.expired, unique_origin_days: pv.unique_origin_days, rows: ['1', '6', '12', '24'].flatMap(hours => [['constant_load_pv', 'Constant AC load'], ['profiled_load_pv', 'Learned AC load']].map(([key, label]) => {
    const row = pv.by_horizon[hours].models[key]
    return { hours, label, maeLabel: row.count ? row.mae_kwh.toFixed(3) : 'Collecting', persistenceLabel: row.count ? row.persistence_mae_kwh.toFixed(3) : 'Collecting', skillLabel: row.count && row.rmse_skill !== null ? `${(row.rmse_skill * 100).toFixed(1)}%` : 'Unavailable', pairsLabel: `${row.count} / ${row.attempted_count}`, days: row.unique_origin_days }
  })), last_target_at: date(pv.last_target_at) ?? 'Collecting', next_mature_at: date(pv.next_mature_at), generated_at: date(pv.generated_at) } : null
  // Current policy retires all automated intent families (isAutomatedIntent is
  // always false). Do not transmit retained proposals or qualification matrices
  // to this current inspection surface, or infer new actuation authority.
  const data = { view, chronology, battery, capturedPv }
  if (Buffer.byteLength(JSON.stringify(data)) > 98304) throw Error('Inspection presentation bound exceeded')
  return { data, provenance: { ...provenance, automaticActuation: false }, validUntil: new Date(deadline).toISOString(), nextEvaluationAt: deadline }
}
