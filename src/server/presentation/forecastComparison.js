import { createHash } from 'node:crypto'
import { parseProviderForecast } from '../../lib/weather/providerForecast.js'

export const COMPARISON_ITEMS = ['Forecast_Comparison_JSON', 'Forecast_Provider_Status_JSON', 'Forecast_Local_Shadow_JSON']

// Reuse the strict publication parser; never send its full 360-hour source to UI.
export function prepareForecastComparison(states, { nowMs = Date.now(), connected = true } = {}) {
  const raws = COMPARISON_ITEMS.map(name => states[name] ?? null)
  const forecast = parseProviderForecast(...raws, { nowMs, connected })
  const time = at => Number.isFinite(at) ? new Intl.DateTimeFormat('en-US', {
    timeZone: forecast.source?.timezone || 'America/Denver', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit',
  }).format(at) : 'Unavailable'
  const temperature = value => value === null ? '—' : `${value.toFixed(1)}°F`
  const rows = forecast.hours.slice(0, 24).map(hour => ({ at: hour.at, timeLabel: time(hour.atMs), rawLabel: temperature(hour.rawF), localLabel: temperature(hour.localF) }))
  const model = forecast.model
  const data = {
    visible: COMPARISON_ITEMS.some(name => typeof states[name] === 'string'),
    status: forecast.status, reason: forecast.reason,
    entryLabel: `Local correction · ${forecast.status === 'ready' ? 'shadow' : forecast.status}`,
    sourceLabel: forecast.source ? `${time(forecast.source.initializedAtMs)} · ${forecast.sourceAgeHours.toFixed(1)} hours old` : null,
    decisionLabel: forecast.source ? time(forecast.decisionAtMs) : null,
    modelLabel: model?.status === 'SHADOW_ONLY' ? `${model.sampleCount} training ${model.sampleCount === 1 ? 'pair' : 'pairs'} across ${model.targetDates} observed ${model.targetDates === 1 ? 'date' : 'dates'}.` : 'No trained local candidate available.',
    horizonLabel: forecast.status === 'ready' ? `Forecast horizon: ${forecast.horizonHours.toFixed(1)} hours. Showing the first ${rows.length} hours.` : null,
    rows,
  }
  let nextEvaluationAt = Infinity
  if (forecast.source) {
    const origin = forecast.source.initializedAtMs
    // Match one-decimal source age and strict greater-than freshness boundaries.
    nextEvaluationAt = origin + (Math.floor(Math.max(0, nowMs - origin) / 360000 + .5) + .5) * 360000 + 1
    for (const deadline of [forecast.generatedAtMs + 7200000 + 1, origin + 86400000 + 1]) if (deadline > nowMs) nextEvaluationAt = Math.min(nextEvaluationAt, deadline)
  }
  if (Buffer.byteLength(JSON.stringify(data)) > 16384) throw Error('Comparison presentation exceeds bound')
  return { data, nextEvaluationAt, provenance: {
    sourceInitializedAt: forecast.source?.initializedAt ?? null,
    generatedAt: Number.isFinite(forecast.generatedAtMs) ? new Date(forecast.generatedAtMs).toISOString() : null,
    items: Object.fromEntries(COMPARISON_ITEMS.map((name, index) => [name, typeof raws[index] === 'string' && Buffer.byteLength(raws[index]) < 65536 ? createHash('sha256').update(raws[index]).digest('hex') : null])),
  } }
}

export function createForecastComparisonProducer({ reader, snapshots, now = Date.now, schedule = setTimeout, cancel = clearTimeout }) {
  const scope = 'forecast-comparison'
  let running = false, pending = null, poll = null, evaluation = null, latest = null, generation
  const later = (fn, delay) => { const timer = schedule(fn, delay); timer?.unref?.(); return timer }
  function withdraw() { latest = null; cancel(evaluation); evaluation = null; snapshots.unavailable(scope, 'source-unavailable', generation) }
  function project() {
    cancel(evaluation); evaluation = null
    if (!running || !latest) return
    try {
      const at = now(), lease = latest.acquiredAt + 30000
      if (at >= lease) { withdraw(); return }
      const result = prepareForecastComparison(latest.states, { nowMs: at })
      const deadline = Math.min(lease, result.nextEvaluationAt)
      snapshots.publish(scope, { data: result.data, provenance: result.provenance, validUntil: new Date(deadline).toISOString() }, generation)
      evaluation = later(project, Math.max(1, deadline - now()))
    } catch { withdraw() }
  }
  function refresh() {
    if (!running) return Promise.resolve()
    if (pending) return pending
    cancel(poll); poll = null; generation = snapshots.begin(scope)
    pending = Promise.resolve().then(async () => {
      try {
        const states = {}, clocks = []
        // At most one extra concurrent acquisition alongside station/core work.
        for (const name of COMPARISON_ITEMS) {
          if (!running) return
          try {
            const result = await reader.read(name)
            if (typeof result.state === 'string' && Buffer.byteLength(result.state) < 65536 && Number.isFinite(result.acquiredAt) && result.acquiredAt <= now()) {
              states[name] = result.state; clocks.push(result.acquiredAt)
            }
          } catch { /* Incomplete publications stay explicitly unavailable. */ }
        }
        if (!running) return
        if (!clocks.length) { withdraw(); return }
        latest = { states, acquiredAt: Math.min(...clocks) }; project()
      } finally {
        pending = null
        if (running) poll = later(() => { poll = null; void refresh() }, 15000)
      }
    })
    return pending
  }
  return { start() { if (running) return pending ?? Promise.resolve(); running = true; return refresh() }, refresh,
    close() { running = false; cancel(poll); cancel(evaluation); poll = evaluation = null; latest = null } }
}
