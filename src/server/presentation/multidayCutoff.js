import { createHash } from 'node:crypto'
import { homedir } from 'node:os'
import { resolve } from 'node:path'
import { readObservation } from '../../lib/household/observationServer.js'
import { HOUSEHOLD_TIMEZONE } from '../../lib/site.js'

const horizons = [24, 48, 72]
const digest = value => typeof value === 'string' && /^[0-9a-f]{64}$/.test(value)
const estimateSchema = 'earthship-cutoff-unmet-demand/v1'
const nominalHours = 72
const hourMs = 3600000
const timeLabel = new Intl.DateTimeFormat('en-US', {
  timeZone: HOUSEHOLD_TIMEZONE, weekday: 'short', hour: 'numeric', minute: '2-digit', timeZoneName: 'short',
})

function nominalRiskLabels(candidate, floor, forecast) {
  const summary = candidate.horizons?.[nominalHours]
  const minimum = summary?.minimum_soc_pct
  const origin = Date.parse(candidate.origin)
  const minimumAt = Date.parse(summary?.minimum_at)
  const firstCutoff = summary?.first_cutoff_at
  const firstAt = Date.parse(firstCutoff)
  // Older receipts used elapsed hours only. New ones can also report a
  // turning point at an endpoint of the selected PV product.
  const native = summary?.extrema_grid === 'pv_and_load_boundaries/v1'
  if (!native && summary?.extrema_grid !== undefined) return null
  let pv
  if (native) {
    pv = forecast.products?.find(p => p.target === 'potential_pv' && p.product_id === candidate.pv_product_id)
    if (!digest(candidate.pv_product_id) || !Array.isArray(pv?.intervals) || pv.intervals.length > 576
        || Date.parse(pv.origin) !== origin || !(Date.parse(pv.intervals.at(-1)?.end) >= origin + nominalHours * hourMs)) return null
  }
  const withinTrajectory = at => Number.isFinite(at)
    && at >= origin && at <= origin + nominalHours * hourMs
    && ((at - origin) % hourMs === 0 || (native && pv.intervals.some(row => Date.parse(row.end) === at)))
  if (summary?.predictive_qualification !== 'not_established'
    || !Number.isFinite(minimum) || minimum < 0 || minimum > 100 || !withinTrajectory(minimumAt)
    || (minimum <= floor
      ? !withinTrajectory(firstAt) || firstAt > minimumAt
      : firstCutoff !== null)) return null
  return {
    minimumLabel: `${nominalHours} h nominal minimum SoC ${minimum.toFixed(1)}% · ${timeLabel.format(minimumAt)}`,
    firstCutoffLabel: firstCutoff === null ? null : `First nominal SoC at or below ${floor}% · ${timeLabel.format(firstAt)}`,
  }
}

export function createMultidayCutoffReader({ directory = resolve(homedir(), '.local/state/household-intel/calibrated-energy'), read = readObservation, now = Date.now } = {}) {
  let cached = null

  async function load(path, limit, expectedDigest) {
    let value
    await read(path, now(), raw => {
      value = JSON.parse(raw)
      return value !== null && typeof value === 'object' && !Array.isArray(value)
    }, limit, expectedDigest ? bytes => {
      if (createHash('sha256').update(bytes).digest('hex') !== expectedDigest) throw Error('Cutoff receipt bytes changed')
    } : null)
    return value
  }

  return async function readMultidayCutoff(core) {
    const forecast = core?.forecast
    if (!forecast || Date.parse(forecast.valid_until) <= now()) return null
    const checkpoint = await load(resolve(directory, 'last-result.json'), 524288)
    const offer = checkpoint.shared_state?.multiday_candidate
    if (checkpoint.automatic_actuation !== false || checkpoint.forecast_bundle_id !== forecast.bundle_id
      || checkpoint.shared_state?.openhab_projection?.status !== 'confirmed' || offer?.status !== 'retained'
      || offer.origin !== forecast.origin || offer.operationally_selected !== false || offer.available_while_fresh !== true
      || ![offer.receipt_id, offer.candidate_id, offer.retention_id].every(digest)) return null
    const availability = Date.parse(offer.available_at)
    if (!(Date.parse(forecast.origin) <= availability && availability <= now())) return null
    const key = JSON.stringify([forecast.bundle_id, forecast.input_snapshot_id, offer.receipt_id, offer.candidate_id, offer.retention_id, offer.available_at])
    if (cached?.key === key) return now() < cached.deadline ? cached.view : null

    const directoryPath = resolve(directory, 'forecasts')
    const marker = await load(resolve(directoryPath, `${offer.receipt_id}.multiday-retention-v2.json`), 32768)
    if (marker.schema !== 'earthship-retained-multiday-candidate/v2' || marker.automatic_actuation !== false
      || marker.operationally_selected !== false || marker.available_while_fresh !== true
      || !['receipt_id', 'candidate_id', 'retention_id', 'available_at'].every(field => marker[field] === offer[field])
      || !digest(marker.receipt_bytes_sha256)) return null
    const path = resolve(directoryPath, `${marker.receipt_bytes_sha256}.multiday-energy-v2.json`)
    if (marker.receipt_path !== path) return null
    const receipt = await load(path, 2 * 1024 * 1024, marker.receipt_bytes_sha256)
    const candidate = receipt.candidate
    const original = receipt.inputs?.state?.forecast
    const deadline = Date.parse(candidate?.valid_until)
    if (receipt.schema !== 'earthship-multiday-energy-receipt/v2' || receipt.receipt_id !== offer.receipt_id
      || receipt.automatic_actuation !== false || receipt.promotion_allowed !== false
      || candidate?.status !== 'conditional' || candidate.candidate_id !== offer.candidate_id
      || candidate.automatic_actuation !== false || candidate.promotion_allowed !== false || candidate.near_term_parity_verified !== true
      || ![candidate.bundle_id, original?.bundle_id].every(value => value === forecast.bundle_id)
      || ![candidate.origin, original.origin].every(value => value === forecast.origin)
      || ![candidate.forecast_input_snapshot_id, original.input_snapshot_id].every(value => value === forecast.input_snapshot_id)
      || !(availability < deadline && now() < deadline && deadline <= Date.parse(forecast.valid_until))) return null

    const cutoff = candidate.cutoff_unmet_demand
    const values = cutoff?.cumulative_modeled_unserved_dc_kwh
    if (cutoff?.schema !== estimateSchema || cutoff.physical_scope !== 'inverter_dc_input' || cutoff.unit !== 'kWh'
      || cutoff.predictive_qualification !== 'not_established'
      || cutoff.policy !== 'array_potential_offsets_demand_then_storage_discharges_only_above_floor'
      || cutoff.discharge_floor_soc_pct !== 10
      || cutoff.discharge_floor_soc_pct !== receipt.inputs.cutoff_soc_pct || cutoff.discharge_floor_soc_pct !== candidate.cutoff_soc_pct
      || !values || Object.keys(values).sort().join(',') !== '24,48,72'
      || !horizons.every((hour, i) => Number.isFinite(values[hour]) && values[hour] >= (i ? values[horizons[i - 1]] : 0))) return null
    const nominal = nominalRiskLabels(candidate, cutoff.discharge_floor_soc_pct, forecast)
    if (!nominal) return null
    const labels = horizons.map(hour => {
      const amount = values[hour]
      return { hours: hour, label: `${hour} h · ${amount > 0 && amount < 0.01 ? '<0.01' : amount.toFixed(2)} kWh` }
    })
    const view = {
      schema: estimateSchema,
      nominal,
      title: values[nominalHours] > 0
        ? `Conditional unmet demand at inverter input · ${labels.at(-1).label}`
        : 'Conditional unmet demand at inverter input',
      basis: `The model uses a ${cutoff.discharge_floor_soc_pct}% discharge floor and forecast array potential. Scenario accuracy is unverified.`,
      horizons: labels,
      provenance: { bundleId: forecast.bundle_id, receiptId: offer.receipt_id, retentionId: offer.retention_id,
        sourceValidUntil: candidate.valid_until, availableAt: offer.available_at, issuedAt: candidate.origin },
    }
    cached = { key, deadline, view }
    return view
  }
}
