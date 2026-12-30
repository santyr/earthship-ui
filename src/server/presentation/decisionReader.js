// Shared-state supplement. A staged capsule without both readbacks is invisible.
// Identity checks preserve the original Python number and timestamp encoding.
import { createHash } from 'node:crypto'
import { dirname, resolve } from 'node:path'
import { uniqueObjectKeys } from '../../lib/household/observation.js'
import { readObservation } from '../../lib/household/observationServer.js'
import { wireTree, verifyWireIdentity } from '../../lib/household/stateIntegrity.js'

const digest = v => typeof v === 'string' && /^[0-9a-f]{64}$/.test(v)
const sha = bytes => createHash('sha256').update(bytes).digest('hex')
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b)
const requireMatch = ok => { if (!ok) throw Error('Comparison receipt unavailable') }
const schema = 'earthship-shadow-comparison/v1'
const sources = {
  ac: ['household_demand', 'household', 'inverter_ac_output', 'kWh', 'interval_total'],
  air: ['air_temperature', 'hallway', 'model_state', 'degF', 'point'],
  soc: ['reported_soc', 'battery_bank', 'nominal_storage', 'percent', 'point'],
}

function checkParent(state, hold, alternative) {
  const forecast = state.forecast, advice = state.advisories
  requireMatch(hold.status === 'hold' && hold.scenario_id === 'baseline' && forecast.scenario_id === 'baseline' &&
    same(hold.schedule, []) && digest(alternative.scenario_id) && alternative.schedule?.length === 1 &&
    digest(hold.parent_id) && hold.parent_id === alternative.parent_id &&
    same(hold.products, alternative.products) && same(hold.assumptions, alternative.assumptions))
  const action = alternative.schedule[0]
  requireMatch(action.domain === 'fan' && action.entity_id === 'ventilation_fan' &&
    action.start === hold.start && action.end === hold.end &&
    Date.parse(hold.start) - Date.parse(forecast.origin) === 5 * 3600000 &&
    Date.parse(hold.end) - Date.parse(hold.start) === 3600000)
  const fan = hold.assumptions
  const bounded = (v, max) => Number.isFinite(v) && v >= 0 && v <= max
  requireMatch(action.minutes === fan.minutes_proposed)
  if (fan.source === 'isolated_fixture') {
    requireMatch(bounded(fan.watts, 1000) && bounded(fan.minutes_proposed, 60) &&
      bounded(fan.minutes_in_baseline, 60) && (fan.cooling_f_per_hour === null || bounded(fan.cooling_f_per_hour, 10)) &&
      action.effect_qualified === (fan.cooling_f_per_hour !== null))
  } else {
    requireMatch(fan.source === 'unverified_household_ventilation' && action.effect_qualified === false &&
      [fan.minutes_in_baseline, fan.minutes_proposed, fan.watts, fan.cooling_f_per_hour].every(v => v === null))
  }
  for (const row of [hold, alternative]) {
    requireMatch(row.schema === schema && row.rule === 'fan-schedule/v1' &&
      row.constraint_results?.shadow_only === false && row.eligible === false &&
      row.automatic_actuation === false && row.promotion_allowed === false &&
      !Object.hasOwn(row, 'actions') && !Object.hasOwn(row, 'suggestions') &&
      row.current_snapshot_id === state.snapshot.snapshot_id && row.bundle_id === forecast.bundle_id &&
      row.input_snapshot_id === forecast.input_snapshot_id && row.policy_id === advice.policy_id &&
      row.origin === forecast.origin && row.weather_id === (forecast.weather?.weather_id ?? null) &&
      row.start === hold.start && row.end === hold.end && row.valid_until === hold.valid_until &&
      row.available_at === advice.evaluated_at &&
      Date.parse(row.available_at) < Date.parse(row.valid_until) &&
      Date.parse(row.valid_until) <= Date.parse(forecast.valid_until))
  }
  for (const [key, scope] of Object.entries(sources)) {
    const ref = hold.products[key]
    if (ref === null) {
      requireMatch(hold.values[key] === null && alternative.values[key] === null)
      continue
    }
    const matches = forecast.products.filter(p => p.target === scope[0]), p = matches[0]
    requireMatch(matches.length === 1 && p.product_id === ref.product_id && p.quality !== 'unavailable' &&
      same(scope, [p.target, p.entity_id, p.physical_scope, p.unit, p.temporal_kind]) &&
      p.quality === ref.quality && p.valid_until === ref.valid_until &&
      Date.parse(p.valid_until) >= Date.parse(hold.valid_until) &&
      Date.parse(p.available_at) <= Date.parse(hold.available_at))
    const points = p.intervals.filter(v => Date.parse(v.end) === Date.parse(hold.end) &&
      (key !== 'ac' || Date.parse(v.start) === Date.parse(hold.start)))
    requireMatch(points.length === 1 && points[0].value === hold.values[key] && Number.isFinite(points[0].value))
  }
  const values = alternative.values
  requireMatch(values.soc === null && ['ac', 'air'].every(k => values[k] === null || Number.isFinite(values[k])))
  if (alternative.status === 'illustration') {
    requireMatch(hold.assumptions.source === 'isolated_fixture' && action.effect_qualified === true &&
      Number.isFinite(values.ac) && Number.isFinite(values.air) && alternative.reason === 'synthetic_response')
  } else {
    requireMatch(['revoked', 'withheld'].includes(alternative.status) && values.air === null &&
      (values.ac === null || (alternative.status === 'withheld' && hold.assumptions.source === 'isolated_fixture')))
  }
}

async function readVerified({ path, state, wireSha, nowMs }) {
  async function record(folder, id, max, key) {
    requireMatch(digest(id))
    const raw = await readObservation(resolve(dirname(path), folder, id + '.json'), nowMs, () => true, max)
    const value = JSON.parse(raw)
    uniqueObjectKeys(raw)
    const tree = wireTree(raw)
    requireMatch(digest(value[key]) && await verifyWireIdentity(raw, tree, key, value[key]))
    return { raw, tree, value }
  }
  const id = state.state_id
  const { raw, tree, value: capsule } = await record('advice-originals', id, 128 * 1024, 'evidence_id')
  const rows = capsule.inputs?.candidate_scenarios
  if (!Array.isArray(rows) || rows[0]?.schema !== schema) return null
  requireMatch(rows.length === 2 &&
    ['earthship-household-advice-original/v2', 'earthship-household-advice-original/v3'].includes(capsule.schema) &&
    capsule.issued === false && capsule.automatic_actuation === false && capsule.state_id === id &&
    capsule.advisory_id === state.advisories.advisory_id && capsule.bundle_id === state.forecast.bundle_id &&
    capsule.input_snapshot_id === state.forecast.input_snapshot_id && capsule.state_bytes_sha256 === wireSha &&
    capsule.producer_revision === state.producer_revision)
  const section = tree.fields.get('inputs').fields.get('candidate_scenarios')
  requireMatch(section.end - section.start <= 8192)
  for (const [i, row] of rows.entries()) {
    requireMatch(digest(row.comparison_id) && await verifyWireIdentity(raw, section.children[i], 'comparison_id', row.comparison_id))
  }
  const [hold, alternative] = rows
  checkParent(state, hold, alternative)
  // All fields here are ASCII strings and booleans in canonical key order.
  const adviceMarker = {
    advisory_id: capsule.advisory_id, automatic_actuation: false, evidence_id: capsule.evidence_id, issued: true,
    root_published_at: state.published_at, root_readback_verified: true, schema: 'earthship-confirmed-shared-advice/v1',
    state_bytes_sha256: wireSha, state_id: id,
  }
  const confirmationId = sha(JSON.stringify(adviceMarker))
  const [{ value: advice }, { value: root }] = await Promise.all([
    record('advice-originals', confirmationId, 4096, 'confirmation_id'),
    record('state-emissions', id, 4096, 'confirmation_id'),
  ])
  requireMatch(advice.confirmation_id === confirmationId && root.schema === 'earthship-confirmed-shared-state/v1' &&
    root.state_bytes_sha256 === wireSha && root.state_id === id && root.root_published_at === state.published_at &&
    root.bundle_id === state.forecast.bundle_id && root.automatic_actuation === false && root.issued === true &&
    root.root_readback_verified === true && Date.parse(root.confirmed_at) >= Date.parse(state.published_at) &&
    Date.parse(root.confirmed_at) <= nowMs && Date.parse(root.confirmed_at) < Date.parse(hold.valid_until))
  return { hold, alternative, confirmedAt: root.confirmed_at, evidenceId: capsule.evidence_id, stateId: id }
}

// One memoized immutable selection. Never pin a missing or half-written
// confirmation. The owner will try it again on its next ordinary acquisition.
export function createDecisionReader({ path, now }) {
  let last, pending
  return {
    read(state, wireSha) {
      const t = now()
      if (!state?.advisories || !state.forecast || !digest(wireSha) ||
          !(t < Date.parse(state.advisories.valid_until))) return null
      if (last?.wireSha === wireSha) return last.value
      if (pending) return pending.wireSha === wireSha ? pending.value : null
      const request = { wireSha }
      pending = request
      request.value = readVerified({ path, state, wireSha, nowMs: t }).then(value => {
        if (request === pending) last = { wireSha, value }
        return value
      }).catch(() => null).finally(() => { if (pending === request) pending = null })
      return request.value
    },
    clear() { last = null; pending = null },
  }
}
