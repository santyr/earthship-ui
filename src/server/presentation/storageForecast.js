import { forecastLineage } from './forecastLineage.js'
import { resolve } from 'node:path'
import { homedir } from 'node:os'
import { createHash } from 'node:crypto'
import { storageForecastPresentation, predictedLowSoc } from '../../lib/energy/storageForecast.js'
import { sharedStorageForecast } from '../../lib/household/stateViews.js'
import { readObservation } from '../../lib/household/observationServer.js'
import { parseCalibratedEnergy } from '../../lib/household/calibratedEnergy.js'
import { HOUSEHOLD_TIMEZONE } from '../../lib/site.js'

export function prepareStorageForecast(input, { sharedStateEnabled, cutoff, nowMs = Date.now() }) {
  const forecast = sharedStateEnabled ? sharedStorageForecast(input, nowMs) : storageForecastPresentation(input.calibrated, { fallbackRaw: input.energy, nowMs })
  if (!forecast) return null
  if (forecast.points.length > 73) throw Error('Storage series bound exceeded')
  const target = predictedLowSoc(forecast, nowMs)
  const cutoffUntil = Date.parse(cutoff?.provenance.sourceValidUntil)
  const currentCutoff = sharedStateEnabled && cutoff?.provenance.bundleId === input.forecast.bundle_id
    && nowMs < cutoffUntil && cutoffUntil <= Date.parse(input.forecast.valid_until) ? cutoff : null
  const time = target ? new Intl.DateTimeFormat('en-US', { timeZone: HOUSEHOLD_TIMEZONE, weekday: 'short', hour: 'numeric', minute: '2-digit', ...(sharedStateEnabled ? { timeZoneName: 'short' } : {}) }).format(target[0]) : null
  const windowLabel = sharedStateEnabled
    ? `Lowest SoC in the issued ${forecast.horizonHours ?? 24}-hour forecast, including the initial SoC`
    : `Lowest upcoming SoC in the next ${forecast.horizonHours ?? 24}-hour forecast`
  const data = { forecast,
    lowLabel: target ? `Predicted low SoC ${target[1].toFixed(1)}% · ${time} · dashed` : 'Predicted low SoC unavailable',
    lowTitle: target ? `${forecast.basis}. ${windowLabel}. The dashed line shows the provisional forecast.` : null,
    ...(sharedStateEnabled ? { cutoffEstimate: currentCutoff ? {
      title: currentCutoff.title, basis: currentCutoff.basis, nominal: currentCutoff.nominal,
      horizons: currentCutoff.horizons,
    } : { title: 'Cutoff-aware unmet demand unavailable' } } : {}),
  }
  if (Buffer.byteLength(JSON.stringify(data)) > 16384) throw Error('Storage presentation exceeds bound')
  const validUntil = sharedStateEnabled ? Math.min(forecast.validUntilMs, Date.parse(input.forecast.valid_until)) : forecast.validUntilMs
  return { data, validUntil: new Date(validUntil).toISOString(),
    nextEvaluationAt: Math.min(validUntil, currentCutoff ? cutoffUntil : Infinity, ...forecast.points.filter(point => point[0] > nowMs).map(point => point[0])),
    provenance: { ...(sharedStateEnabled ? forecastLineage(input.forecast,
      [input.forecast.products.find(p => p.target === 'reported_soc')]) : {}), issuedAt: new Date(forecast.issuedAtMs).toISOString(), sourceValidUntil: new Date(forecast.validUntilMs).toISOString(), source: forecast.source,
      stateId: sharedStateEnabled ? input.state_id : null, bundleId: sharedStateEnabled ? input.forecast.bundle_id : null,
      ...(currentCutoff ? { cutoffEstimate: currentCutoff.provenance } : {}),
      calibratedSha256: !sharedStateEnabled && typeof input.calibrated === 'string' ? createHash('sha256').update(input.calibrated).digest('hex') : null,
      energySha256: !sharedStateEnabled && typeof input.energy === 'string' ? createHash('sha256').update(input.energy).digest('hex') : null } }
}
export function createLegacyStorageReader({ energyReader, calibratedReader, path = resolve(homedir(), '.local/state/household-intel/calibrated-energy-observation.json'), now = Date.now, read = readObservation }) {
  return { async read() {
    const [energy, calibrated] = await Promise.allSettled([energyReader.read(), calibratedReader ? calibratedReader.read() : read(path, now(), parseCalibratedEnergy, 131072)])
    return { energy: energy.status === 'fulfilled' ? energy.value : null, calibrated: calibrated.status === 'fulfilled' ? calibrated.value : null }
  } }
}
