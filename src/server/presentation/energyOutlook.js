const labels = { actual_critical: 'Critical measured battery reserve', cutoff_risk: 'Cutoff risk', conserve: 'Conserve', plan_ahead: 'Plan ahead', on_track: 'On track', unavailable: 'Outlook unavailable' }
const formatter = new Intl.DateTimeFormat('en-US', { timeZone: 'America/Denver', weekday: 'short', hour: 'numeric', minute: '2-digit', timeZoneName: 'short' })
const at = value => value ? formatter.format(Date.parse(value)) : 'Unknown'
// Input is the canonical selected advisory, never an unvalidated raw report.
export function prepareEnergyOutlook(report) {
  const value = report?.outlook, status = value?.status ?? 'unavailable'
  let label = labels[status] ?? labels.unavailable
  if (status === 'unavailable' && value?.reason === 'reserve_policy_unset' && value.minimum_soc_pct != null) {
    label = 'Reserve outlook unavailable · no approved reserve target'
  } else if (value?.reason === 'deescalation_pending' && ['cutoff_risk', 'conserve', 'plan_ahead'].includes(status)) {
    label += ' · waiting for sustained improvement'
  }
  return { status, label,
    glyph: status === 'cutoff_risk' || status === 'actual_critical' ? '⚠' : status === 'unavailable' ? '○' : '●',
    minimumLabel: value?.minimum_soc_pct != null ? `Minimum ${value.minimum_soc_pct.toFixed(1)}% · ${at(value.minimum_at)}` : null,
    cutoffLabel: value?.first_cutoff_at ? `First at or below 10% · ${at(value.first_cutoff_at)}` : null }
}

// The MPPT controller stage has its own observation clock. A stage never
// establishes battery current direction, time to full or completed absorption.
const stageKey = 'energy/charge_controller/phase/source_update_context'
const stageMapping = '577361e585f10acede0887829a8aa8d12ed26f5eb976c4af64d86db713e025b8'
const stages = new Map([
  ['not_charging', 'Not charging'], ['bulk', 'Bulk'], ['absorption', 'Absorption'],
  ['overcharge', 'Overcharge'], ['equalize', 'Equalize'], ['float', 'Float'],
  ['no_float', 'No float'], ['constant_vi', 'Constant VI'], ['disabled', 'Disabled'],
])

function currentStage(field, nowMs) {
  if (field?.key !== stageKey || field.status !== 'available' || field.kind !== 'derived_estimate' ||
      field.source_id !== 'ChargerStatus:validated_native_code_context' ||
      field.transform_version !== 'charger_stage_context/v1' ||
      field.mapping_epoch !== stageMapping || field.source_epoch !== stageMapping ||
      field.value_type !== 'enum' || field.unit !== 'enum' || field.temporal_kind !== 'enum_state' ||
      field.max_age_seconds !== 120 || !stages.has(field.value)) return null
  const observed = Date.parse(field.observed_at)
  const available = Date.parse(field.available_at)
  const expires = Math.min(Date.parse(field.valid_until), observed + field.max_age_seconds * 1000)
  if (!(observed <= available && available <= nowMs && nowMs < expires)) return null
  return { label: stages.get(field.value), expires }
}

export function prepareStorageBasis(product, snapshot, nowMs) {
  if (!product || product.scenario_id !== 'baseline') return null
  const end = product.intervals.at(-1)?.end
  const hours = (Date.parse(end) - Date.parse(product.origin)) / 3600000
  if (!(hours > 0) || Date.parse(end) !== Date.parse(product.horizon_end)) return null
  const window = Number.isInteger(hours) ? `${hours} ${hours === 1 ? 'hour' : 'hours'} · ` : ''
  const confidence = product.uncertainty?.qualification === 'provisional' ? 'Provisional' : 'Conditional'
  const stage = currentStage(snapshot?.fields?.[stageKey], nowMs)
  const charger = stage ? `Controller stage · ${stage.label}` : 'Controller stage unavailable'
  return {
    label: `${confidence} baseline for nominal battery storage. ${window}${at(product.origin)} to ${at(end)}. ${charger}. Charge completion unknown.`,
    expires: Math.min(Date.parse(product.valid_until), stage?.expires ?? Infinity),
  }
}
