import { forecastLineage } from './forecastLineage.js'
import { selectForecastProduct } from '../../lib/household/state.js'
import { resolve } from 'node:path'
import { homedir } from 'node:os'
import { createHash } from 'node:crypto'
import { readObservation } from '../../lib/household/observationServer.js'
import { parseEnergyObservation } from '../../lib/household/energyObservation.js'
import { sharedEnergyForecast } from '../../lib/household/stateViews.js'
import { energyForecastPresentation } from '../../lib/energy/forecastPresentation.js'
import { curtailmentColor } from '../../lib/ui/homeCardState.js'

export function prepareEnergyForecast(input, { sharedStateEnabled, nowMs = Date.now() }) {
  const view = sharedStateEnabled ? sharedEnergyForecast(input, nowMs) : energyForecastPresentation(input, { nowMs })
  if (!view) return null
  const report = sharedStateEnabled ? null : parseEnergyObservation(input, { nowMs })
  const products = sharedStateEnabled ? ['potential_pv', 'captured_pv', 'remaining_day_potential_pv'].map(product => selectForecastProduct(input, { product, nowMs })).filter(Boolean) : []
  const validUntil = sharedStateEnabled ? Math.min(Date.parse(input.forecast.valid_until), ...products.map(p => Date.parse(p.valid_until))) : Date.parse(report.valid_until)
  if (!Number.isFinite(validUntil) || validUntil <= nowMs) return null
  const curtail = view.curtailment24hKwh
  const data = { remainingLabel: view.potentialRemainingTodayKwh == null ? null : `${view.potentialRemainingTodayKwh.toFixed(1)} kWh potential left`,
    curtailmentLabel: curtail === null ? '—' : `${curtail.toFixed(1)} kWh`, curtailmentActive: curtail !== null && curtail > 0, curtailmentColor: curtailmentColor(curtail),
    predictionLabel: view.potentialRemainingTodayKwh == null ? 'PV forecast unavailable' : `${view.potentialRemainingTodayKwh.toFixed(1)} kWh potential remaining today`,
    accuracyBadge: sharedStateEnabled ? 'Selected potential · conditional' : 'Potential estimate · uncalibrated',
    curtailmentDisplay: curtail === null ? 'Unavailable' : `${curtail.toFixed(1)} kWh`, curtailmentPct: view.curtailmentPct ?? 0,
    outlookNote: `3-hour potential energy · kWh · ${sharedStateEnabled ? 'conditional' : 'uncalibrated'}${view.captured24hKwh === null ? ' · capture estimate unavailable' : ` · ${view.captured24hKwh.toFixed(1)} kWh modeled capture`}`,
    periods: view.periods.map(p => ({ at: p.at, label: p.label, energyLabel: `${p.pv.toFixed(1)} kWh`, valueLabel: p.pv.toFixed(1), pct: p.pct })) }
  if (data.periods.length > 24 || Buffer.byteLength(JSON.stringify(data)) > 8192) throw Error('Energy presentation bound exceeded')
  const presentationUntil = Math.min(validUntil, view.remainingDayEndMs ?? Infinity)
  return { data, validUntil: new Date(presentationUntil).toISOString(), provenance: { ...forecastLineage(sharedStateEnabled ? input.forecast : null, products), issuedAt: view.issuedAt,
    sourceValidUntil: new Date(validUntil).toISOString(), stateId: sharedStateEnabled ? input.state_id : null,
    bundleId: sharedStateEnabled ? input.forecast.bundle_id : null,
    reportSha256: !sharedStateEnabled ? createHash('sha256').update(input).digest('hex') : null,
    products: products.map(p => ({ productId: p.product_id, computedAt: p.computed_at, availableAt: p.available_at, validUntil: p.valid_until })),
    confidence: 'provisional_uncalibrated', automaticActuation: false } }
}
export function createLegacyEnergyReader({ path = resolve(homedir(), '.local/state/household-intel/energy-observation.json'), now = Date.now, read = readObservation, validate = parseEnergyObservation, maxBytes = 65536 } = {}) {
  if (!Number.isInteger(maxBytes) || maxBytes < 1024 || maxBytes > 131072 || typeof validate !== 'function') throw Error('Invalid report reader bound')
  let pending = null, cached = null, expires = 0, closed = false
  return { read() {
    if (closed) return Promise.reject(Error('Energy reader closed'))
    if (pending) return pending
    if (cached !== null && now() < expires) return Promise.resolve(cached)
    cached = null
    pending = Promise.resolve().then(async () => {
      try { const value = await read(path, now(), validate, maxBytes); if (closed) throw Error('Energy reader closed'); cached = value; expires = now() + 1000; return value }
      finally { pending = null }
    })
    return pending
  }, close() { closed = true; cached = null; expires = 0 } }

}
export function createEnergyForecastProducer({ reader, snapshots, sharedStateEnabled, scope = 'energy-forecast', pollMs = 15000, projectPresentation = prepareEnergyForecast, now = Date.now, schedule = setTimeout, cancel = clearTimeout }) {
  if (!['shared-embeddings', 'shades', 'controls', 'telemetry-alerts', 'energy-analytics', 'energy-forecast', 'storage-forecast', 'thermal-model', 'shade-observations', 'household-inspection', 'energy-monitoring', 'shared-forecast-panels', 'weather-sensitivity', 'profiled-energy'].includes(scope)) throw Error('Invalid energy scope')
  if (!Number.isInteger(pollMs) || pollMs < 5000 || pollMs > 15000) throw Error('Invalid presentation polling bound')
  let running = false, pending = null, poll = null, evaluation = null, held = null, generation
  const later = (fn, delay) => { const timer = schedule(fn, delay); timer?.unref?.(); return timer }
  function withdraw() { held = null; cancel(evaluation); evaluation = null; snapshots.unavailable(scope, 'source-unavailable', generation) }
  function project() {
    cancel(evaluation); evaluation = null
    if (!running || !held) return
    try {
      const at = now(), lease = held.acquiredAt + 30000
      const result = at < lease ? projectPresentation(held.input, { sharedStateEnabled, nowMs: at }) : null
      if (!result) { withdraw(); return }
      const deadline = Math.min(lease, Date.parse(result.validUntil), result.nextEvaluationAt ?? Infinity)
      snapshots.publish(scope, { ...result, validUntil: new Date(deadline).toISOString() }, generation)
      evaluation = later(project, Math.max(1, deadline - now()))
    } catch { withdraw() }
  }
  function refresh() {
    if (!running) return Promise.resolve()
    if (pending) return pending
    cancel(poll); poll = null; generation = snapshots.begin(scope)
    pending = Promise.resolve().then(async () => {
      try { const acquiredAt = now(), input = await reader.read(); if (running) { held = { input, acquiredAt }; project() } }
      catch { if (running) withdraw() }
      finally { pending = null; if (running) poll = later(() => { poll = null; void refresh() }, pollMs) }
    })
    return pending
  }
  return { start() { if (running) return pending ?? Promise.resolve(); running = true; return refresh() }, refresh, reproject: project,
    close() { running = false; cancel(poll); cancel(evaluation); held = null; poll = evaluation = null } }
}
