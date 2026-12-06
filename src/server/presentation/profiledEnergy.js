import { parsePvPerformance } from '../../lib/energy/pvPerformance.js'
import { createHash } from 'node:crypto'
import { resolve } from 'node:path'
import { homedir } from 'node:os'
import { readObservation } from '../../lib/household/observationServer.js'
import { parseProfiledObservation, parseProfiledPerformance } from '../../lib/household/profiledObservation.js'
import { parseCalibratedEnergy, parseCalibratedPerformance } from '../../lib/household/calibratedEnergy.js'
import { createLegacyEnergyReader } from './energyForecast.js'
const directory = resolve(homedir(), '.local/state/household-intel')
const formatter = new Intl.DateTimeFormat('en-US', { timeZone: 'America/Denver', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })
const date = value => value ? formatter.format(Date.parse(value)) : null
const kwh = value => value == null ? null : `${value.toFixed(2)} kWh`
const fixed = (value, places) => value == null ? '—' : value.toFixed(places)
const line = (rows, key, scale) => rows.map((r, i) => `${42 + (i + .5) * 26},${180 - r[key] / scale * 150}`).join(' ')
function scoreCoverage(metric) {
  let counts = `${metric.count} / ${metric.attempted_count}`
  if (metric.current_count !== undefined) counts += ` (${metric.current_count})`
  if (!metric.attempted_count) return counts + ' · no mature forecasts'
  if (!metric.count) return counts + ' · no scored observations'
  if (metric.current_count === 0) return counts + ' · no current-demand comparison'
  return counts
}

export function formatCalibratedReport(cr) {
  return { expired: cr.expired, first_issue: date(cr.first_issue), last_issue: date(cr.last_issue), generated_at: date(cr.generated_at), independent_origin_days: cr.independent_origin_days,
    rows: ['1', '6', '12', '24'].map(h => {
      const { load, soc } = cr.by_horizon[h]
      return { hourLabel: `${h}h`, learnedLabel: fixed(load.mae_kwh.learned_ac, 3),
        currentLabel: fixed(load.mae_kwh.current_ac, 3), loadSamples: scoreCoverage(load),
        socValues: ['calibrated_pv', 'raw_pv', 'hold_soc'].map(model => fixed(soc.mae_soc_pct[model], 2)),
        socSamples: scoreCoverage(soc) }
    }) }
}
export function createCalibratedEnergyReader(options = {}) {
  return createLegacyEnergyReader({ path: resolve(directory, 'calibrated-energy-observation.json'), validate: parseCalibratedEnergy, maxBytes: 131072, ...options })
}
export function createProfiledEnergyReader({ calibratedReader, root = directory, now = Date.now, read = readObservation }) {
  return { async read() {
    const result = {}
    try { result.calibrated = await calibratedReader.read() } catch { result.calibrated = null }
    for (const [key, file, parse, max] of [['forecast', 'profiled-energy-observation.json', parseProfiledObservation, 32768], ['report', 'profiled-energy-performance.json', parseProfiledPerformance, 32768], ['calibratedReport', 'calibrated-energy-performance.json', parseCalibratedPerformance, 131072], ['pv', 'daily-pv-performance.json', parsePvPerformance, 32768]]) {
      try { result[key] = await read(resolve(root, file), now(), parse, max) } catch { result[key] = null }
    }
    return result
  } }
}
export function prepareProfiledEnergy(input, { nowMs = Date.now() } = {}) {
  const f = parseProfiledObservation(input?.forecast, { nowMs }), r = parseProfiledPerformance(input?.report, { nowMs })
  const c = parseCalibratedEnergy(input?.calibrated, { nowMs }), cr = parseCalibratedPerformance(input?.calibratedReport, { nowMs })
  const sameModel = !!f?.cohort_id && f.cohort_id === r?.cohort_id
  const sameCalibratedModel = Boolean(c && cr?.calibration_model_sha256 === c.calibration_model_sha256 && cr?.calibration_policy_sha256 === c.calibration_policy_sha256
    && (c.schema !== 'earthship-household-calibrated-energy-observation/v4' || cr.procedure_sha256 === c.procedure_sha256 && cr.baseline_rule === c.baseline_rule && cr.measurement_cohort_sha256 === c.measurement_cohort_sha256 && cr.cohort_id === c.cohort_id))
  let deadline = nowMs + 30000
  const provenance = { automaticActuation: false }
  for (const [key, value] of [['forecast', f], ['report', r], ['calibrated', c], ['calibratedReport', cr]]) {
    provenance[key] = value ? { sha256: createHash('sha256').update(input[key]).digest('hex'), generatedAt: value.generated_at, issuedAt: value.issued_at ?? null, validUntil: value.valid_until, cohortId: value.cohort_id ?? null,
      calibrationModel: value.calibration_model_sha256 ?? null, calibrationPolicy: value.calibration_policy_sha256 ?? null, procedure: value.procedure_sha256 ?? null, baselineRule: value.baseline_rule ?? null, measurementCohort: value.measurement_cohort_sha256 ?? null } : null
    const expiry = Date.parse(value?.valid_until); if (expiry > nowMs) deadline = Math.min(deadline, expiry)
  }
  let forecast = f ? { status: f.status, reason: f.reason, expired: f.expired } : null
  if (f?.status === 'conditional') {
    const maximum = Math.max(1, ...f.trajectory.flatMap(row => [row.profiled_ac_w, row.constant_ac_w]))
    Object.assign(forecast, { total_ac_kwh: kwh(f.total_ac_kwh), current_ac_w: fixed(f.current_ac_w, 0), initial_soc_pct: fixed(f.initial_soc_pct, 1),
      profiled_captured_pv_24h_kwh: kwh(f.profiled_captured_pv_24h_kwh), constant_captured_pv_24h_kwh: kwh(f.constant_captured_pv_24h_kwh),
      issued_at: date(f.issued_at), trained_through: date(f.trained_through), endLabel: date(f.trajectory.at(-1).at), maxLoadLabel: fixed(maximum, 0),
      loadLine: line(f.trajectory, 'profiled_ac_w', maximum), constantLoadLine: line(f.trajectory, 'constant_ac_w', maximum), socLine: line(f.trajectory, 'profiled_soc_pct', 100), constantSocLine: line(f.trajectory, 'constant_soc_pct', 100),
      hours: Object.fromEntries(f.trajectory.map((row, i) => [i + 1, `Hour ${i + 1} · ending ${date(row.at)}: ${fixed(row.profiled_ac_w, 0)} W learned demand, from ${row.minimum_support_days} independent days. Past observed range: ${fixed(row.training_spread_ac_w[0], 0)}–${fixed(row.training_spread_ac_w[1], 0)} W.`])) })
  }
  const calibrated = c ? { schema: c.schema, status: c.status, load_status: c.load_status, profiled_storage_status: c.profiled_storage_status, expired: c.expired,
    issued_at: date(c.issued_at), load_trained_through: date(c.load_trained_through), endLabel: c.trajectory.length ? date(c.trajectory.at(-1).at) : null,
    load_total_ac_kwh: kwh(c.load_total_ac_kwh), calibrated_potential_kwh: kwh(c.calibrated_potential_kwh), raw_potential_kwh: kwh(c.raw_potential_kwh), profiled_captured_pv_kwh: kwh(c.profiled_captured_pv_kwh), initial_soc_pct: fixed(c.initial_soc_pct, 1),
    source_support: c.source_support ? { native_hours: c.source_support.native_hours, fallback_hours: c.source_support.fallback_hours } : null,
    nativeComponents: c.schema === 'earthship-household-calibrated-energy-observation/v4',
    calibrationExplanation: c.calibration_mode === 'experimental_production' ? 'The fitted gain applies to supported native components.' : 'The projection uses raw physics.',
    loadLine: c.load_status === 'projected' ? line(c.trajectory, 'mean_ac_w', Math.max(1, ...c.trajectory.map(row => row.mean_ac_w))) : '',
    socLine: c.profiled_storage_status === 'conditional_nominal_simulation' ? line(c.trajectory, 'calibrated_soc_pct', 100) : '',
    rawSocLine: c.profiled_storage_status === 'conditional_nominal_simulation' ? line(c.trajectory, 'raw_soc_pct', 100) : '' } : null
  const calibratedReport = sameCalibratedModel ? formatCalibratedReport(cr) : null
  const report = !c && sameModel ? { expired: r.expired, model_version_count: r.model_version_count,
    rows: ['1', '6', '12', '24'].map(h => { const { load, soc } = r.by_horizon[h]; return { hourLabel: `${h}h`, learnedLabel: load.count ? fixed(load.mae_kwh.profiled_load, 3) : 'Collecting', currentLabel: load.count ? fixed(load.mae_kwh.current_load, 3) : 'Collecting', loadSamples: `${load.count} / ${load.attempted_count}`, socValues: ['profiled_load_pv', 'constant_load_pv', 'constant_power', 'hold_soc'].map(model => soc.count ? fixed(soc.mae_soc_pct[model], 2) : 'Collecting'), socSamples: `${soc.count} / ${soc.attempted_count}` } }) } : null
  const pv = parsePvPerformance(input?.pv, { nowMs })
  const pvExpiry = Date.parse(pv?.valid_until); if (pvExpiry > nowMs) deadline = Math.min(deadline, pvExpiry)
  provenance.pv = pv ? { sha256: createHash('sha256').update(input.pv).digest('hex'), generatedAt: pv.generated_at, validUntil: pv.valid_until } : null
  const pvAccuracy = pv ? { expired: pv.expired, status: pv.status,
    hasDailyIntervals: pv.cohorts.some(row => row.metric_population === 'constituent_five_minute_power_of_published_daily_totals'),
    hasSharedIntervals: pv.cohorts.some(row => row.metric_population === 'selected_array_dc_original_five_minute_power'),
    cohorts: pv.cohorts.map(row => ({ cohort_id: row.cohort_id,
      title: `Model ${row.model_sha256}; policy ${row.calibration_policy_sha256 ?? row.procedure_sha256 ?? 'legacy short-horizon'}; method ${row.scoring_runtime_sha256}`,
      modelLabel: row.model_sha256.slice(0, 8), native: !!row.baseline_rule, shared: row.metric_population === 'selected_array_dc_original_five_minute_power',
      policyLabel: `Policy ${(row.calibration_policy_sha256 ?? row.procedure_sha256)?.slice(0,8) ?? 'legacy'} · method ${row.scoring_runtime_sha256.slice(0,8)}`,
      windowLabel: `${date(row.first_window_start)}–${date(row.last_window_end)}`,
      baselineLabel: fixed(row.baseline_mae_w, 1), candidateLabel: fixed(row.candidate_mae_w, 1), countsLabel: `${row.eligible_bins} / ${row.adjusted_bins}`, days: row.local_target_dates ?? row.independent_target_days,
      exclusionLabel: `Excluded: ${row.censored_bins} charging/clipping proxy, ${row.low_generation_bins} low-generation, ${row.unqualified_bins} missing/unqualified measurement, ${row.missing_forecast_bins} missing forecast, ${row.unknown_coverage_bins} unknown older coverage.` })),
    windowLabel: `Seven-day window: ${pv.scored_hours} recorded hours; ${pv.unscored_hours} hours without a recorded score. Updated ${date(pv.generated_at)}.`, omitted_cohort_count: pv.omitted_cohort_count } : null
  const data = { forecast, calibrated, report, calibratedReport, pvAccuracy }
  if (Buffer.byteLength(JSON.stringify(data)) > 65536) throw Error('Profiled energy presentation bound exceeded')
  return { data, provenance, validUntil: new Date(deadline).toISOString(), nextEvaluationAt: deadline }
}
