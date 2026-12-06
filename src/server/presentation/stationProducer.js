import { stationStatusPresentation } from './stationStatus.js'
import { SKY_PRESENTATION_ITEMS } from './mainUiStationConditions.js'
import { FRONT_HOUSE_TEMPERATURE_ITEMS, FRONT_HOUSE_TEMPERATURE_SCOPE, frontHouseTemperaturePresentation } from './frontHouseTemperature.js'

// One producer per household process, independent of browser subscriber count.
// A short acquisition lease bounds transport uncertainty; original station
// freshness is still evaluated by the selected station model and source clocks.
export function createStationProducer({ reader, snapshots, now = Date.now, schedule = setTimeout, cancel = clearTimeout }) {
  const scope = 'station-status'
  let running = false, poll = null, evaluation = null, pending = null, latest = null, generation, zonesGeneration, v2ItemObserved = false
  let skyPending = null, sky = {}
  const modelListeners = new Set()
  let modelWire = null, closed = false
  function publishModel(value) {
    const wire = JSON.stringify(value)
    if (Buffer.byteLength(wire) > 65536) throw Error('Station model context exceeds bound')
    if (wire === modelWire) return
    modelWire = wire
    for (const listener of [...modelListeners]) { try { listener(JSON.parse(wire)) } catch { modelListeners.delete(listener) } }
  }
  function withdrawModel() {
    const previous = modelWire ? JSON.parse(modelWire) : null
    publishModel({ status: 'unavailable', data: null, validUntil: previous?.validUntil ?? null,
      provenance: previous?.provenance ?? null, source: { readings: {}, outages: previous?.source?.outages ?? { outdoor: [], indoor: [] } } })
  }
  function later(fn, delay) { const timer = schedule(fn, delay); timer?.unref?.(); return timer }
  function project() {
    cancel(evaluation); evaluation = null
    if (!running || !latest) return
    const lease = latest.acquiredAt + 30000
    if (now() >= lease) { latest = null; snapshots.unavailable(scope); snapshots.unavailable('zones'); withdrawModel(); return }
    const result = stationStatusPresentation(latest.state, { nowMs: now(), auxiliary: { ...latest.auxiliary, ...sky }, reportPresent: latest.reportPresent })
    const boundary = result.nextEvaluationAt ? Date.parse(result.nextEvaluationAt) : Infinity
    const deadline = Math.min(boundary, lease)
    if (latest.state === null && latest.reportPresent) snapshots.unavailable(scope, 'source-unavailable', generation)
    else snapshots.publish(scope, { data: result.data, provenance: result.provenance, validUntil: new Date(deadline).toISOString() }, generation)
    snapshots.publish('zones', { data: { rows: result.zones.rows }, provenance: { ...result.zones.provenance, station: result.provenance }, validUntil: new Date(deadline).toISOString() }, zonesGeneration)
    if (latest.state === null && latest.reportPresent) withdrawModel()
    else publishModel({ status: 'available', data: result.data, provenance: result.provenance, source: result.source, validUntil: new Date(deadline).toISOString() })
    evaluation = later(() => { evaluation = null; project() }, Math.max(1, deadline - now()))
  }
  function refreshSky() {
    if (skyPending) return
    skyPending = Promise.allSettled(SKY_PRESENTATION_ITEMS.map(name => Promise.resolve().then(() => reader.read(name))))
      .then(results => {
        if (!running) return
        sky = Object.fromEntries(SKY_PRESENTATION_ITEMS.map((name, index) => {
          const result = results[index].status === 'fulfilled' ? results[index].value : null
          const usable = typeof result?.state === 'string' && result.state.length <= 128 && Number.isFinite(result.acquiredAt)
            && result.acquiredAt <= now() && now() - result.acquiredAt < 30000
          return [name, usable ? result.state : null]
        }))
        project()
      }).finally(() => { skyPending = null })
  }
  function refresh() {
    if (!running) return Promise.resolve()
    if (pending) return pending
    cancel(poll); poll = null
    generation = snapshots.begin(scope); zonesGeneration = snapshots.begin('zones')
    pending = (async () => {
      try {
        const names = ['WeatherStation_Quality_JSON', 'Shelly_HT1_Indoor_Temperature', 'Weather_Temperature_Evidence_JSON']
        const frontHouseGeneration = snapshots.begin(FRONT_HOUSE_TEMPERATURE_SCOPE)
        const allOutcomes = await Promise.allSettled([...names, ...FRONT_HOUSE_TEMPERATURE_ITEMS].map(name => reader.read(name)))
        if (!running) return
        const [reading, receipt] = allOutcomes.slice(names.length).map(outcome => outcome.status === 'fulfilled' ? outcome.value : null)
        const frontHouse = frontHouseTemperaturePresentation(reading, receipt, now())
        if (frontHouse) snapshots.publish(FRONT_HOUSE_TEMPERATURE_SCOPE, frontHouse, frontHouseGeneration)
        else snapshots.unavailable(FRONT_HOUSE_TEMPERATURE_SCOPE, 'source-unavailable', frontHouseGeneration)
        const outcomes = allOutcomes.slice(0, names.length)
        const accepted = outcomes.map((outcome, index) => {
          const value = outcome.status === 'fulfilled' ? outcome.value : null
          const limit = index === 0 ? 32768 : index === 2 ? 8192 : 128
          return value && typeof value.state === 'string' && value.state.length <= limit && Number.isFinite(value.acquiredAt) && value.acquiredAt <= now() && now() - value.acquiredAt < 30000 ? value : null
        })
        const available = accepted.filter(Boolean)
        const reportResponse = outcomes[0].status === 'fulfilled' ? outcomes[0].value : null
        if (reportResponse && typeof reportResponse.state === 'string' && Number.isFinite(reportResponse.acquiredAt)
          && reportResponse.acquiredAt <= now() && now() - reportResponse.acquiredAt < 30000) v2ItemObserved = true
        const refusal = outcomes[0].status === 'rejected' ? outcomes[0].reason : null
        // An explicit Item 404 proves absence, never a current sensor reading.
        // Do not downgrade an observed v2 installation after later failures.
        const absent = !v2ItemObserved && refusal?.code === 'openhab-item-not-found' && Number.isFinite(refusal.acquiredAt)
          && refusal.acquiredAt <= now() && now() - refusal.acquiredAt < 30000
        if (!available.length && !absent) throw Error('Sources unavailable')
        const auxiliary = Object.fromEntries(names.slice(1).map((name, index) => [name, accepted[index + 1]?.state ?? null]))
        latest = { state: accepted[0]?.state ?? null, reportPresent: !absent,
          acquiredAt: Math.min(...available.map(value => value.acquiredAt), absent ? refusal.acquiredAt : Infinity), auxiliary }; project()
      } catch {
        if (running) { latest = null; cancel(evaluation); evaluation = null; snapshots.unavailable(scope, 'source-unavailable', generation); snapshots.unavailable('zones', 'source-unavailable', zonesGeneration); withdrawModel() }
      } finally {
        pending = null
        if (running) {
          poll = later(() => { poll = null; void refresh() }, 15000)
          refreshSky()
        }
      }
    })()
    return pending
  }
  return {
    start() { if (closed) return Promise.resolve(); if (running) return pending ?? Promise.resolve(); running = true; return refresh() },
    refresh,
    readModel() { return modelWire ? JSON.parse(modelWire) : null },
    subscribeModel(listener) {
      if (closed || typeof listener !== 'function' || modelListeners.has(listener) || modelListeners.size >= 4) throw Error('Station model subscriber bound exceeded')
      modelListeners.add(listener)
      try { listener(modelWire ? JSON.parse(modelWire) : null) } catch (error) { modelListeners.delete(listener); throw error }
      return () => modelListeners.delete(listener)
    },
    close() { closed = true; running = false; cancel(poll); cancel(evaluation); poll = evaluation = null; latest = modelWire = null; sky = {}; modelListeners.clear() },
  }
}
