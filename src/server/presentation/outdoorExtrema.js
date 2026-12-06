import { historyExtrema, localDayHistoryRange } from '../../lib/ui/homeCardState.js'
import { fmt } from '../../lib/openhab/values.js'
export const OUTDOOR_TEMPERATURE_ITEM = 'AmbientWeatherWS2902A_WeatherDataWs2902a_Temperature'

// Find the next boundary using the existing Denver calendar owner, including
// 23/25-hour days. This is evaluated on the server, never by each browser.
export function nextHistoryDay(nowMs) {
  const day = localDayHistoryRange(new Date(nowMs)).starttime
  let low = nowMs, high = nowMs + 36 * 3600000
  while (low + 1 < high) {
    const middle = Math.floor((low + high) / 2)
    if (localDayHistoryRange(new Date(middle)).starttime === day) low = middle
    else high = middle
  }
  return high
}
export function createOutdoorExtremaProducer({ reader, snapshots, now = Date.now, schedule = setTimeout, cancel = clearTimeout }) {
  const scope = 'outdoor-extrema'
  let running = false, pending = null, poll = null, boundary = null, held = null, station = null, unsubscribe = null, generation
  const later = (fn, delay) => { const timer = schedule(fn, delay); timer?.unref?.(); return timer }
  function project() {
    if (!running) return
    cancel(boundary); boundary = null
    const at = now(), day = localDayHistoryRange(new Date(at)).starttime
    if (held && (held.day !== day || held.acquiredAt + 300000 <= at)) held = null
    const current = station?.status === 'available' && Date.parse(station.validUntil) > at ? station.data?.station?.current?.[OUTDOOR_TEMPERATURE_ITEM] ?? null : null
    const deadline = Math.min(nextHistoryDay(at), held ? held.acquiredAt + 300000 : Infinity, current !== null ? Date.parse(station.validUntil) : Infinity)
    if (!held && current === null) snapshots.unavailable(scope, 'source-unavailable', generation)
    else {
      const extrema = historyExtrema(held ? [{ state: held.high }, { state: held.low }] : [], current)
      snapshots.publish(scope, { data: { highLabel: fmt(extrema.high, '°'), lowLabel: fmt(extrema.low, '°') },
        provenance: { item: OUTDOOR_TEMPERATURE_ITEM, dayStart: day, historyEnd: held?.endtime ?? null,
          historyAcquiredAt: held ? new Date(held.acquiredAt).toISOString() : null, station: current !== null ? station.provenance : null,
          ...(held?.reconstruction ? { reconstruction: held.reconstruction } : {}) },
        validUntil: new Date(deadline).toISOString() }, generation)
    }
    boundary = later(() => { boundary = null; project(); if (localDayHistoryRange(new Date(now())).starttime !== day) void refresh() }, Math.max(1, (Number.isFinite(deadline) ? deadline : nextHistoryDay(at)) - now()))
  }
  function refresh() {
    if (!running) return Promise.resolve()
    if (pending) return pending
    cancel(poll); poll = null
    pending = Promise.resolve().then(async () => {
      const range = localDayHistoryRange(new Date(now()))
      try {
        const result = await reader.read(OUTDOOR_TEMPERATURE_ITEM, { ...range, includeStartState: true })
        if (!running) return
        if (range.starttime === localDayHistoryRange(new Date(now())).starttime) held = { ...historyExtrema(result.rows), day: range.starttime,
          endtime: result.endtime, acquiredAt: result.acquiredAt, reconstruction: result.reconstruction }
        else held = null
      } catch { held = null }
      finally {
        pending = null
        if (running) { project(); poll = later(() => { poll = null; void refresh() }, 300000) }
      }
    })
    return pending
  }
  return { start() { if (running) return pending ?? Promise.resolve(); running = true; generation = snapshots.begin(scope)
      unsubscribe = snapshots.subscribe('station-status', wire => { station = wire ? JSON.parse(wire) : null; project() })
      return refresh()
    }, refresh,
    close() { running = false; unsubscribe?.(); unsubscribe = null; cancel(poll); cancel(boundary); poll = boundary = null; held = station = null } }
}
