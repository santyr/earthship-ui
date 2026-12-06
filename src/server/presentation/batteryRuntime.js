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
  if (!Object.hasOwn(items, BATTERY_RUNTIME_EVALUATION_ITEM)) {
    const raw = items.BMS_Runtime_Basis
    const basis = raw && !['NULL', 'UNDEF'].includes(raw) ? String(raw).toLowerCase() : ''
    return {
      emptyLabel: runtimeText(num(items.BMS_TimeToDischarge_Smoothed)),
      fullLabel: runtimeText(num(items.BMS_TimeToFull_Smoothed)),
      basisLabel: BASIS_LABELS.get(basis) ?? (basis || '—'),
      nextEvaluationAt: Infinity,
      provenance: { status: 'legacy', evaluatedAt: null, assessmentDeadline: null },
    }
  }
  const receipt = readEvaluation(items[BATTERY_RUNTIME_EVALUATION_ITEM], nowMs)
  const assessmentDeadline = receipt ? receipt.evaluatedAt + ASSESSMENT_MAX_AGE_MS : null
  const current = receipt && nowMs < assessmentDeadline ? receipt : null
  const discharge = current?.discharge.minutes
  const charge = current?.charge.minutes
  const emptyLabel = runtimeText(discharge), fullLabel = runtimeText(charge)
  return {
    emptyLabel,
    fullLabel,
    basisLabel: discharge ? BASIS_LABELS.get(current.discharge.basis) : '—',
    solar: {
      emptyLabel: discharge ? emptyLabel : 'Unavailable',
      emptyDetail: discharge ? SOLAR_BASIS_LABELS.get(current.discharge.basis) : null,
      emptyColor: discharge ? discharge < 720 ? 'red' : discharge < 1440 ? 'orange' : 'green' : null,
      fullLabel: charge ? fullLabel : 'Completion unknown',
    },
    nextEvaluationAt: current ? assessmentDeadline : Infinity,
    provenance: { status: current ? 'available' : receipt ? 'stale' : 'unavailable',
      evaluatedAt: receipt?.evaluatedAt ?? null, assessmentDeadline },
  }
}
