import { sharedEnergyForecast } from '../../lib/household/stateViews.js'
import { forecastLineage } from './forecastLineage.js'
import { createHash } from 'node:crypto'
import { homedir } from 'node:os'
import { resolve } from 'node:path'
import { parseCalibratedPerformance } from '../../lib/household/calibratedEnergy.js'
import { readObservation } from '../../lib/household/observationServer.js'
import { formatCalibratedReport } from './profiledEnergy.js'
import { selectForecastProduct } from '../../lib/household/state.js'
const definitions = { weather: [['outdoor_temperature', 'Outdoor', '°F'], ['solar_radiation', 'Solar forcing', 'W/m²']], thermal: [['air_temperature', 'Room air', '°F'], ['mass_temperature', 'Mass proxy', '°F']], energy: [['reported_soc', 'Nominal SoC', '%'], ['potential_pv', 'Array potential', 'kWh']] }
const pointTime = new Intl.DateTimeFormat('en-US', { timeZone: 'America/Denver', weekday: 'short', hour: 'numeric' })
const intervalTime = new Intl.DateTimeFormat('en-US', { timeZone: 'America/Denver', hour: 'numeric', minute: '2-digit' })
export function parseSharedEnergyPerformance(raw, options) {
  const report = parseCalibratedPerformance(raw, options)
  if (report?.schema !== 'earthship-household-calibrated-energy-performance/v4' || report.expired) return null
  const suffix = /,"view_sha256":"([a-f0-9]{64})"}$/.exec(raw)
  if (!suffix || createHash('sha256').update(raw.slice(0, suffix.index) + '}').digest('hex') !== report.view_sha256) return null
  return report
}

export async function readSharedEnergyPerformance(path = resolve(homedir(), '.local/state/household-intel/calibrated-energy-performance.json')) {
  let report
  try {
    await readObservation(path, Date.now(), (raw, options) => (report = parseSharedEnergyPerformance(raw, options)), 32768)
    return report
  } catch { return null }
}

export function prepareSharedForecastPanels(state, { nowMs = Date.now(), performance = null } = {}) {
  let deadline = nowMs + 30000
  const bundle = state?.forecast, products = [], selected = [], panels = {}
  for (const source of [bundle, ...(bundle?.products ?? [])]) {
    for (const value of [source?.available_at, source?.valid_until]) {
      const at = Date.parse(value); if (at > nowMs) deadline = Math.min(deadline, at)
    }
  }
  for (const [domain, definitionsForDomain] of Object.entries(definitions)) {
    panels[domain] = { bundleId: bundle?.bundle_id ?? null,
      issueLabel: bundle?.origin ? `Issued ${pointTime.format(Date.parse(bundle.origin))} · baseline · conditional` : null,
      rows: definitionsForDomain.map(([target, label, unit]) => {
        const product = selectForecastProduct(state, { product: target, nowMs })
        if (!product) return { label, available: false, points: [] }
        // Native PV steps can straddle a boundary. Use the same elapsed-time
        // energy buckets as the Energy outlook, never a single sampled step.
        const pv = target === 'potential_pv' ? sharedEnergyForecast(state, nowMs) : null
        if (target === 'potential_pv' && !pv) return { label, available: false, points: [] }
        selected.push(product)
        products.push({ target, productId: product.product_id, origin: product.origin, availableAt: product.available_at, validUntil: product.valid_until, temporalKind: product.temporal_kind, unit: product.unit })
        if (pv) {
          const points = pv.periods.map(({ at, pv: kwh }) => {
            const start = Date.parse(at)
            return {
              timeLabel: `${intervalTime.format(start)}–${intervalTime.format(start + 3 * 3600000)}`,
              valueLabel: `${kwh.toFixed(1)} ${unit}`,
            }
          })
          return { label, available: true, points }
        }
        return { label, available: true, points: product.intervals.filter(row => (Date.parse(row.end) - Date.parse(product.origin)) % 10800000 === 0).slice(0, 8).map(row => ({
          timeLabel: product.temporal_kind === 'interval_total' ? `${intervalTime.format(Date.parse(row.start))}–${intervalTime.format(Date.parse(row.end))}` : pointTime.format(Date.parse(row.end)),
          valueLabel: `${row.value.toFixed(1)} ${unit}`,
        })) }
      }) }
  }
  const expiry = Date.parse(performance?.valid_until)
  const current = performance && Date.parse(performance.generated_at) <= nowMs && nowMs < expiry
  panels.energy.performance = current ? { ...formatCalibratedReport(performance), cohortLabel: performance.cohort_id.slice(0, 12) } : null
  const energyScore = current ? { cohort: performance.cohort_id, model: performance.calibration_model_sha256,
    view: performance.view_sha256, generatedAt: performance.generated_at, validUntil: performance.valid_until } : null
  if (current) deadline = Math.min(deadline, expiry)
  const data = { panels }
  if (Buffer.byteLength(JSON.stringify(data)) > 16384) throw Error('Shared forecast panel bound exceeded')
  return { data, validUntil: new Date(deadline).toISOString(), nextEvaluationAt: deadline,
    provenance: { ...forecastLineage(bundle, selected), energyScore, stateId: state?.state_id ?? null, bundleId: bundle?.bundle_id ?? null, origin: bundle?.origin ?? null, validUntil: bundle?.valid_until ?? null, products, conditional: true, automaticActuation: false } }
}
