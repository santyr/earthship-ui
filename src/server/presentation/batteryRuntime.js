import { freshCurrentSoc } from '../../lib/battery/currentSoc.js'
import { atomicSocFreshness } from '../../lib/alerts/atomicSoc.js'
import { readChargerSource } from './overviewBatteryDc.js'
import { num, runtimeText } from '../../lib/openhab/values.js'

export const BATTERY_RUNTIME_EVALUATION_ITEM = 'BMS_Runtime_Evaluation_JSON'
export const MAX_RUNTIME_EVALUATION_BYTES = 512
// A changed evaluation can land just before a cron tick and suppress its
// duplicate heartbeat. Two 30-second ticks bound the assessment's display age.
const ASSESSMENT_MAX_AGE_MS = 60_000
const BASIS_LABELS = new Map([['bms', 'live'], ['now', 'projected'], ['evening', 'overnight']])
const SOLAR_BASIS_LABELS = new Map([
  ['bms', 'BMS live · discharging'], ['now', 'Projected · current house load'], ['evening', 'Projected · overnight load'],
])

// Keep the usual compact precision except where rounding would invent an
// endpoint. Only an actual 100% receipt can suppress the time estimate.
export function measuredSocLabel(value, detailed = false) {
  if (value == null) return '—'
  const unit = detailed ? ' %' : '%'
  const rounded = Math.round(value)
  if (!detailed && rounded > 0 && rounded < 100) return rounded + unit
  const decimal = value.toFixed(1)
  if (value > 0 && decimal === '0.0') return '<0.1' + unit
  if (value < 100 && decimal === '100.0') return '<100' + unit
  return (detailed || (value > 0 && value < 100) ? decimal : value) + unit
}

function readEvaluation(raw, nowMs) {
  if (typeof raw !== 'string' || Buffer.byteLength(raw) > MAX_RUNTIME_EVALUATION_BYTES) return null
  const positive = n => Number.isSafeInteger(n) && n > 0
  try {
    const receipt = JSON.parse(raw)
    const { version, evaluatedAt, discharge, charge } = receipt
    if (JSON.stringify(receipt) !== raw
      || Object.keys(receipt).sort().join(',') !== 'charge,discharge,evaluatedAt,version'
      || version !== 1 || !positive(evaluatedAt) || !Number.isSafeInteger(nowMs) || evaluatedAt > nowMs
      || Object.keys(discharge).sort().join(',') !== 'basis,minutes'
      || (discharge.basis === 'off' ? discharge.minutes !== null
        : !BASIS_LABELS.has(discharge.basis) || !(discharge.minutes === null || positive(discharge.minutes)))
      || Object.keys(charge).sort().join(',') !== 'estimator,minutes'
      || (charge.estimator === null ? charge.minutes !== null
        : !['native_register', 'charge_rate'].includes(charge.estimator) || !positive(charge.minutes))) return null
    return receipt
  } catch {
    return null
  }
}

export function prepareBatteryRuntime(items, nowMs) {
  const charger = readChargerSource(items, nowMs)
  const soc = freshCurrentSoc(items, nowMs)
  const socDeadline = soc === null ? Infinity : atomicSocFreshness(items.BMS_SOC_Evidence_JSON, nowMs).validUntil
  const sourceDeadline = Math.min(socDeadline, charger?.validUntil ?? Infinity)
  // An estimator may predate the current SoC. Reaching the display ceiling
  // gives no evidence of charge completion or the time remaining in absorption.
  const atCeiling = soc === 100
  const allowEstimate = soc !== null && !atCeiling
  const unknown = atCeiling && charger && items.ChargerStatus === 'Absorption'
    ? 'Absorption · completion unknown' : 'Completion unknown'
  if (!Object.hasOwn(items, BATTERY_RUNTIME_EVALUATION_ITEM)) {
    const raw = items.BMS_Runtime_Basis
    const basis = raw && !['NULL', 'UNDEF'].includes(raw) ? String(raw).toLowerCase() : ''
    return {
      emptyLabel: runtimeText(num(items.BMS_TimeToDischarge_Smoothed)),
      fullLabel: atCeiling ? 'Unknown' : runtimeText(allowEstimate ? num(items.BMS_TimeToFull_Smoothed) : null),
      basisLabel: BASIS_LABELS.get(basis) ?? (basis || '—'),
      nextEvaluationAt: sourceDeadline,
      provenance: { status: 'legacy', evaluatedAt: null, assessmentDeadline: null },
    }
  }
  const receipt = readEvaluation(items[BATTERY_RUNTIME_EVALUATION_ITEM], nowMs)
  const assessmentDeadline = receipt ? receipt.evaluatedAt + ASSESSMENT_MAX_AGE_MS : null
  const current = receipt && nowMs < assessmentDeadline ? receipt : null
  const discharge = current?.discharge.minutes
  const charge = allowEstimate ? current?.charge.minutes : null
  const emptyLabel = runtimeText(discharge), fullLabel = runtimeText(charge)
  return {
    emptyLabel,
    fullLabel: atCeiling ? 'Unknown' : fullLabel,
    basisLabel: discharge ? BASIS_LABELS.get(current.discharge.basis) : '—',
    solar: {
      emptyLabel: discharge ? emptyLabel : 'Unavailable',
      emptyDetail: discharge ? SOLAR_BASIS_LABELS.get(current.discharge.basis) : null,
      emptyColor: discharge ? discharge < 720 ? 'red' : discharge < 1440 ? 'orange' : 'green' : null,
      fullLabel: charge ? fullLabel : unknown,
    },
    nextEvaluationAt: Math.min(sourceDeadline, current ? assessmentDeadline : Infinity),
    provenance: { status: current ? 'available' : receipt ? 'stale' : 'unavailable',
      evaluatedAt: receipt?.evaluatedAt ?? null, assessmentDeadline,
      ...(atCeiling ? { socValidUntil: socDeadline, charger } : {}) },
  }
}
