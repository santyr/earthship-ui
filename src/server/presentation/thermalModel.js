import { matchingModelTiming } from './sharedThermalPerformance.js'
import { forecastLineage } from './forecastLineage.js'
import { prepareClimateAdvice } from './climateAdvice.js'
import { prepareHouseholdAdvice } from './householdAdvice.js'
import { createHash } from 'node:crypto'
import { parseThermalModelResult } from '../../lib/thermal/modelResult.js'
import { sharedThermalForecast } from '../../lib/household/stateViews.js'
import { selectForecastProduct } from '../../lib/household/state.js'
import { prepareThermalModelCard } from './thermalModelCard.js'
export function prepareThermalModel(input, { sharedStateEnabled, nowMs = Date.now(), dailySnapshot = null, performance = null, advice: preparedAdvice } = {}) {
  let result, sourceDeadline = Infinity, provenance
  const currentPerformance = sharedStateEnabled && performance?.generated <= nowMs && nowMs < performance.expiry
  if (sharedStateEnabled) {
    result = sharedThermalForecast(input, nowMs)
    const products = ['air_temperature', 'mass_temperature'].map(product => selectForecastProduct(input, { product, nowMs }))
    if (result.state === 'ready') sourceDeadline = Math.min(Date.parse(input?.forecast?.valid_until), ...products.map(product => Date.parse(product?.valid_until)))
    if (result.state === 'ready' && (!Number.isFinite(sourceDeadline) || sourceDeadline <= nowMs)) { result = { state: 'unavailable' }; sourceDeadline = Infinity }
    provenance = { ...forecastLineage(input?.forecast, products), source: 'shared_selected_baseline', stateId: input?.state_id ?? null, bundleId: input?.forecast?.bundle_id ?? null, productIds: products.map(product => product?.product_id ?? null), conditional: true,
      issuedAt: result.state === 'ready' ? products[0].origin : null,
      sourceValidUntil: result.state === 'ready' ? new Date(sourceDeadline).toISOString() : null }
    const timing = result.state === 'ready' && currentPerformance && matchingModelTiming(performance, products)
    if (timing) {
      result = { ...result, modelCreatedAtMs: Date.parse(timing.createdAt), trainedThroughMs: Date.parse(timing.trainingEnd) }
      provenance.modelTiming = timing
    }
  } else {
    if (typeof input !== 'string' || Buffer.byteLength(input) > 65536) throw Error('Bounded legacy thermal report required')
    result = parseThermalModelResult(input, nowMs)
    if (result.state === 'ready') sourceDeadline = result.freshUntilMs
    provenance = { source: 'Thermal_Model_JSON', sha256: createHash('sha256').update(input).digest('hex'), conditional: false }
  }
  const climate = prepareClimateAdvice(sharedStateEnabled ? { state: 'unavailable' } : result, input, nowMs)
  const advice = preparedAdvice === undefined
    ? prepareHouseholdAdvice(sharedStateEnabled ? input : null, nowMs)
    : preparedAdvice ?? prepareHouseholdAdvice(null, nowMs)
  const card = prepareThermalModelCard(result, nowMs)
  if (sharedStateEnabled) {
    const { modelTiming, ...display } = performance ?? {}
    card.data.performance = currentPerformance ? display : null
    provenance.performanceView = currentPerformance ? performance.view : null
  }
  const dailyMatchesBundle = !sharedStateEnabled || (provenance.bundleId !== null && dailySnapshot?.provenance?.bundleId === provenance.bundleId)
  const dailyCurrent = dailyMatchesBundle && dailySnapshot?.status === 'available' && Date.parse(dailySnapshot.validUntil) > nowMs
  const tomorrow = dailyCurrent ? dailySnapshot.data?.days?.find(day => day.label === 'Tomorrow') : null
  const deadline = Math.min(nowMs + 30000, currentPerformance ? performance.expiry : Infinity, sourceDeadline, card.nextEvaluationAt, advice.nextEvaluationAt, climate.nextEvaluationAt, dailyCurrent ? Date.parse(dailySnapshot.validUntil) : Infinity)
  return { data: { card: card.data, sharedAdvice: advice.views, energyOutlook: advice.energyOutlook, climateAdvice: climate.views,
    advisoryActive: !sharedStateEnabled && result.state === 'ready' && result.actionConfidence === 'confirmed',
    advisoryLabel: sharedStateEnabled ? result.state === 'ready' ? 'Thermal forecast available · conditional' : 'Thermal forecast unavailable'
      : result.state === 'ready' ? `Thermal forecast available · ${result.badge.toLowerCase()}` : result.state === 'stale' ? 'Thermal forecast stale' : 'Thermal forecast unavailable',
    tomorrowLabel: tomorrow?.highLabel && tomorrow?.lowLabel ? `Tomorrow H ${tomorrow.highLabel} / L ${tomorrow.lowLabel}` : 'Outdoor forecast unavailable',
  }, provenance: { ...provenance, advice: advice.provenance, generatedAtMs: result.generatedAtMs ?? null, daily: dailyCurrent ? dailySnapshot.provenance : null },
  validUntil: new Date(deadline).toISOString(), nextEvaluationAt: deadline }
}
