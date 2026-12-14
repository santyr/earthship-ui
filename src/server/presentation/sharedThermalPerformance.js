import { createHash } from 'node:crypto'
import { readObservation } from '../../lib/household/observationServer.js'

const horizons = ['1', '6', '12', '24']
const models = [['model', 'Model'], ['persistence', 'Persistence'], ['recent_cycle', 'Recent cycle']]
const digest = value => typeof value === 'string' && /^[a-f0-9]{64}$/.test(value)
const count = value => Number.isInteger(value) && value >= 0 && value <= 169
const timestamp = value => typeof value === 'string' && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?\+00:00$/.test(value) ? Date.parse(value) : NaN

// Compare all six fractional digits before reducing timestamps to the
// millisecond clock used for display. Date.parse can normalize invalid days.
function instant(value) {
  const ms = timestamp(value)
  if (!Number.isFinite(ms) || new Date(ms).toISOString().slice(0, 19) !== value.slice(0, 19)) return null
  return value.slice(0, 19) + '.' + (value.match(/\.(\d+)/)?.[1] ?? '').padEnd(6, '0')
}

function parseModelTiming(report) {
  const value = report.model_timing
  if (!value || Object.keys(value).length !== 6 || value.schema !== 'earthship-thermal-fit-times/v1' ||
      value.artifact_sha256 !== report.artifact_sha256 || !digest(value.receipt_sha256)) return null
  const clocks = [value.training_end, value.created_at, value.verified_at, report.first_issue].map(instant)
  if (!clocks.every((time, i) => time && (!i || time >= clocks[i-1]))) return null
  return { artifact: value.artifact_sha256, receiptSha256: value.receipt_sha256, createdAt: value.created_at,
    verifiedAt: value.verified_at, trainingEnd: value.training_end }
}

// An hourly performance report can still cover the previous model. Never
// attach its clocks to a new selection, or to a forecast issued before it.
export function matchingModelTiming(performance, products) {
  const timing = performance?.modelTiming
  if (!timing || performance.artifact !== timing.artifact || products.length !== 2) return null
  const verified = instant(timing.verifiedAt)
  if (!verified || !products.every(product => product?.model_id === timing.artifact &&
      instant(product.origin) >= verified)) return null
  return timing
}

export function parseSharedThermalPerformance(raw) {
  if (typeof raw !== 'string' || Buffer.byteLength(raw) > 32768) return null
  // The writer places the digest last in its sorted Python JSON. Hash its
  // original number spellings, including trailing .0 and exponent notation.
  const suffix = /,"view_sha256":"([a-f0-9]{64})"}$/.exec(raw)
  if (!suffix || createHash('sha256').update(raw.slice(0, suffix.index) + '}').digest('hex') !== suffix[1]) return null
  let report
  try { report = JSON.parse(raw) } catch { return null }
  const generated = timestamp(report.generated_at), expiry = timestamp(report.valid_until)
  if (report.schema !== 'earthship-shared-thermal-performance/v1' ||
      report.forecast_population !== 'confirmed_shared_independent_thermal/v1' ||
      report.sampling_policy !== 'first_confirmed_independent_origin_per_utc_hour/v1' ||
      !digest(report.artifact_sha256) || !digest(report.cohort_id) ||
      expiry - generated !== 3600000 || report.automatic_actuation !== false ||
      report.causal_benefit_qualified !== false || report.physical_calibration_qualified !== false ||
      !count(report.independent_origin_days) || report.independent_origin_days > 8) return null
  const first = timestamp(report.first_issue), last = timestamp(report.last_issue)
  if (report.independent_origin_days ? !(generated - 7 * 86400000 <= first && first <= last && last <= generated)
      : report.first_issue !== null || report.last_issue !== null) return null
  if (Object.keys(report.by_horizon ?? {}).length !== horizons.length) return null
  const rows = []
  for (const horizon of horizons) {
    const row = report.by_horizon[horizon]
    if (!row || ![row.scored_count, row.pending_count, row.attempted_count].every(count) ||
        row.scored_count + row.pending_count !== row.attempted_count ||
        (!report.independent_origin_days && row.attempted_count)) return null
    const comparisons = []
    for (const [key, label] of models) {
      const metric = row.models?.[key]
      if (!metric || !count(metric.count) || metric.count > row.scored_count ||
          (key !== 'recent_cycle' && metric.count !== row.scored_count)) return null
      if (metric.count) {
        if (!Number.isFinite(metric.bias_f) || !Number.isFinite(metric.mae_f) || metric.mae_f < 0) return null
        const bias = (metric.bias_f > 0 ? '+' : '') + metric.bias_f.toFixed(2)
        comparisons.push(label + ' · ' + metric.count + ' scored · MAE ' + metric.mae_f.toFixed(2) + ' °F · bias ' + bias + ' °F')
      } else {
        if (metric.mae_f !== null || metric.bias_f !== null) return null
        comparisons.push(label + ' · no scored observations')
      }
    }
    rows.push({ label: horizon + ' h · ' + row.scored_count + ' of ' + row.attempted_count + ' mature forecasts scored · ' + row.pending_count + ' pending', comparisons })
  }
  return { generated, expiry, modelTiming: parseModelTiming(report), summary: report.independent_origin_days + ' independent origin ' + (report.independent_origin_days === 1 ? 'day' : 'days') + ' (Denver)',
    firstIssue: report.first_issue, lastIssue: report.last_issue, generatedAt: report.generated_at,
    revisionLabel: report.artifact_sha256.slice(0, 12), artifact: report.artifact_sha256, cohort: report.cohort_id, view: report.view_sha256, rows }
}

export async function readSharedThermalPerformance(path) {
  if (!path) return null
  let parsed
  try {
    await readObservation(path, Date.now(), raw => (parsed = parseSharedThermalPerformance(raw)), 32768)
    return parsed
  } catch { return null }
}
