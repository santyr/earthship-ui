import { prepareThermalModelPlot } from './thermalModelPlot.js'
const temperature = value => Number.isFinite(value) ? `${Number(value.toFixed(1))}°F` : '—'
function modeledDelta(value) {
  if (!Number.isFinite(value)) return null
  const rounded = Number(Math.abs(value).toFixed(1)), sign = value < 0 ? '−' : value > 0 ? '+' : ''
  return `${sign}${rounded}°F modeled`
}
function ageText(generatedAtMs, currentMs) {
  if (!Number.isFinite(generatedAtMs) || !Number.isFinite(currentMs) || currentMs < generatedAtMs) return null
  const minutes = Math.floor((currentMs - generatedAtMs) / 60000)
  return minutes < 60 ? `${minutes}m old` : `${Math.floor(minutes / 60)}h old`
}
export function prepareThermalModelCard(result, nowMs) {
  if (!Number.isSafeInteger(nowMs)) throw Error('Thermal presentation clock required')
  const unavailable = !result || result.state === 'unavailable'
  if (!unavailable && (!['ready', 'stale'].includes(result.state) || typeof result.confidence !== 'string')) throw Error('Invalid thermal result')
  const reasons = result?.reasons ?? []
  if (!Array.isArray(reasons) || reasons.length > 64 || reasons.some(reason => typeof reason !== 'string' || reason.length > 1024)) throw Error('Thermal reason bound exceeded')
  const outputAge = unavailable ? null : ageText(result.generatedAtMs, nowMs)
  const data = {
    state: result?.state || 'unavailable', unavailable, bundleId: result?.bundleId ?? null, badge: result?.badge || 'SHADOW',
    freshnessLabel: unavailable ? 'Output unavailable' : `Output ${result.state === 'stale' ? 'stale' : 'current'}${outputAge ? ` · ${outputAge}` : ''}`,
    confidenceLabel: unavailable ? 'Confidence unavailable' : `${result.confidence.slice(0, 1).toUpperCase()}${result.confidence.slice(1)} confidence`,
    modelAgeLabel: unavailable ? null : ageText(result.modelCreatedAtMs, nowMs), trainingAgeLabel: unavailable ? null : ageText(result.trainedThroughMs, nowMs),
    revisionLabel: result?.artifactRevision?.slice(0, 12) ?? null, actionWithheld: result?.actionConfidence === 'withheld',
    hallwayHighLabel: temperature(result?.hallwayHigh), hallwayLowLabel: temperature(result?.hallwayLow), morningMassLabel: temperature(result?.morningMass),
    baselineVentAssumption: result?.baselineVentAssumption ?? null, ventWindow: result?.ventWindow ?? null,
    peakDeltaLabel: result?.actionConfidence === 'withheld' ? null : modeledDelta(result?.effect?.hallwayPeakDeltaF),
    massDeltaLabel: result?.actionConfidence === 'withheld' ? null : modeledDelta(result?.effect?.morningMassDeltaF),
    reasons: reasons.map(text => ({ text, warning: /cadence|stale|unavailable|recovered/i.test(text) })),
    calibratedNoteVisible: !unavailable && result.uncertaintyMode === 'calibrated_targets',
    plot: unavailable ? null : prepareThermalModelPlot({ trajectory: result.trajectory, observed: result.observed, uncertaintyMode: result.uncertaintyMode || 'continuous' }),
  }
  if (Buffer.byteLength(JSON.stringify(data)) > 131072) throw Error('Thermal card payload bound exceeded')
  // Preserve age transitions relative to each original evidence clock.
  const nextAgeAt = unavailable ? Infinity : Math.min(...[result.generatedAtMs, result.modelCreatedAtMs, result.trainedThroughMs]
    .filter(Number.isFinite).map(at => at > nowMs ? at : at + (Math.floor((nowMs - at) / 60000) + 1) * 60000))
  return { data, nextEvaluationAt: nextAgeAt }
}
