import { prepareLiveHistoryBase, liveHistoryPresentation } from './liveHistorySparkline.js'
import { estimateDailyLoadKWh } from '../../lib/ui/dailyLoad.js'
import { historyExtrema, localDayHistoryRange, maxHistoryValue, netStateColor, windSpeedColor } from '../../lib/ui/homeCardState.js'
import { fmt, num } from '../../lib/openhab/values.js'
import { nextHistoryDay } from './outdoorExtrema.js'
import { historyRetryDelay } from './historyReader.js'
import { OVERVIEW_PV_HISTORY, prepareOverviewPvTrend } from './overviewSolar.js'
const OUTDOOR = 'AmbientWeatherWS2902A_WeatherDataWs2902a_Temperature'
const INDOOR = 'AmbientWeatherWS2902A_IndoorSensor_Temperature'
const ABSOLUTE = 'WeatherStation_PressureAbsoluteV2'
const RELATIVE = 'AmbientWeatherWS2902A_WeatherDataWs2902a_PressureRelative'
export const HOME_HISTORY_ITEMS = [OUTDOOR, INDOOR, ABSOLUTE, RELATIVE, 'ConextGateway_ACPowerValue', 'AmbientWeatherWS2902A_WindGust', OVERVIEW_PV_HISTORY]
function selectedPressure(station) { return station?.data?.pressure?.item === RELATIVE ? RELATIVE : ABSOLUTE }
const validStation = (station, at) => station?.status === 'available' && Date.parse(station.validUntil) > at ? station : null
function spark(_key, entry, reading, gaps, alpha, nowMs) {
  return liveHistoryPresentation(prepareLiveHistoryBase(entry?.sourceRows ?? [], reading, nowMs, { alpha, gaps }), nowMs)
}
export function prepareHomeHistory(record, station, nowMs, pvRaw, projectSpark = spark) {
  const currentStation = validStation(station, nowMs), current = currentStation?.data?.station?.current ?? {}
  const day = localDayHistoryRange(new Date(nowMs)).starttime
  const entries = record?.entries ?? {}, deadlines = [nextHistoryDay(nowMs)]
  const eligibleEntry = (key, daily = false) => {
    const entry = entries[key]
    if (!entry || entry.acquiredAt + 300000 <= nowMs || daily && record.day !== day) return null
    deadlines.push(entry.acquiredAt + 300000)
    return entry
  }
  const eligible = (key, daily = false) => eligibleEntry(key, daily)?.value ?? null
  const extrema = (key, item) => {
    const value = eligible(key, true)
    const result = historyExtrema(value ? [{ state: value.high }, { state: value.low }] : [], current[item])
    return { highLabel: fmt(result.high, '°'), lowLabel: fmt(result.low, '°') }
  }
  const load = eligible('load', true), pv = num(pvRaw), net = pv === null || load === null ? null : pv - load
  const pvLabel = fmt(pv, ' kWh', 1), loadLabel = load === null ? '—' : `~${load.toFixed(1)} kWh`
  const netLabel = net === null ? '—' : `~${net >= 0 ? '+' : '−'}${Math.abs(net).toFixed(1)} kWh`
  const gust = eligible('gust', true)
  const pressure = record?.pressureItem === selectedPressure(currentStation) ? eligibleEntry('pressure') : null
  const source = currentStation?.source, outages = station?.source?.outages ?? {}
  if (currentStation) deadlines.push(Date.parse(currentStation.validUntil))
  return { data: {
    outdoor: extrema('outdoorDay', OUTDOOR), indoor: extrema('indoorDay', INDOOR),
    outdoorSpark: projectSpark('outdoor', eligibleEntry('outdoor'), source?.readings?.[OUTDOOR], outages.outdoor ?? [], 0.25, nowMs),
    indoorSpark: projectSpark('indoor', eligibleEntry('indoor'), source?.readings?.[INDOOR], outages.indoor ?? [], 0.25, nowMs),
    pressureSpark: projectSpark('pressure', pressure, source?.readings?.[selectedPressure(currentStation)], outages.indoor ?? [], 0.12, nowMs),
    pvTrend: eligible('pvTrend'),
    gustLabel: gust === null ? '—' : String(Math.round(gust)), gustColor: windSpeedColor(gust),
    energy: { pvValueLabel: fmt(pv, '', 1), pvLabel, loadLabel, netLabel, netColor: netStateColor(net),
      accessibleLabel: `Today: ${pvLabel} in · ${loadLabel} used · ${netLabel} net. Load and daily net are estimates from held power-history states, refreshed every five minutes; not a source-health measurement.` },
  }, nextEvaluationAt: Math.min(...deadlines), provenance: { dayStart: record?.day ?? null, pressureItem: record?.pressureItem ?? null,
    histories: Object.fromEntries(Object.entries(entries).map(([key, entry]) => [key, { item: entry.item, acquiredAt: entry.acquiredAt,
      starttime: entry.starttime, endtime: entry.endtime, ...(entry.reconstruction ? { reconstruction: entry.reconstruction } : {}) }])),
    station: station?.provenance ?? null, stationAvailable: Boolean(currentStation) } }
}
export function createHomeHistoryOwner({ reader, now = Date.now, onChange = () => {} }) {
  const pending = new Map()
  const prepared = new Map()
  let record = null, closed = false, generation = 0, attemptedKey = null, retryAt = -Infinity
  const changed = () => { if (!closed) onChange() }
  return {
    refresh(station) {
      if (closed) return null
      const at = now(), range = localDayHistoryRange(new Date(at)), pressureItem = selectedPressure(validStation(station, at)), key = range.starttime + pressureItem
      if (pending.has(key)) return pending.get(key)
      if (key === attemptedKey && at < retryAt) return null
      // A new day/pressure selection must not wait for an obsolete read. At most
      // two serial batches can own work; further windows are retried by the
      // existing producer poll after a slot settles, never queued here.
      if (pending.size >= 2) return null
      const selected = ++generation
      attemptedKey = key; retryAt = at + 300000
      const sameDay = record?.day === range.starttime
      const entries = Object.fromEntries(Object.entries(record?.entries ?? {}).filter(([name]) =>
        ['outdoor', 'indoor', 'pvTrend'].includes(name) || name === 'pressure' && record.pressureItem === pressureItem || sameDay && name !== 'pressure'))
      record = { day: range.starttime, pressureItem, entries }
      const sixHours = { starttime: new Date(at - 21600000).toISOString(), endtime: range.endtime }
      const oneDay = { starttime: new Date(at - 86400000).toISOString(), endtime: range.endtime }
      const jobs = [
        ['outdoor', OUTDOOR, sixHours, null], ['indoor', INDOOR, sixHours, null],
        ['pressure', pressureItem, sixHours, null],
        ['outdoorDay', OUTDOOR, range, historyExtrema], ['indoorDay', INDOOR, range, historyExtrema],
        ['load', 'ConextGateway_ACPowerValue', range, rows => estimateDailyLoadKWh(rows, Date.parse(range.starttime), at)],
        ['gust', 'AmbientWeatherWS2902A_WindGust', range, maxHistoryValue],
        ['pvTrend', OVERVIEW_PV_HISTORY, oneDay, rows => prepareOverviewPvTrend(rows, oneDay), false],
      ]
      const task = Promise.resolve().then(async () => {
        for (const [name, item, window, project, includeStartState = true] of jobs) {
          if (closed || selected !== generation) return
          try {
            const result = await reader.read(item, { ...window, includeStartState })
            if (closed || selected !== generation) return
            if (!Array.isArray(result.rows) || result.rows.length > 300000 || !Number.isFinite(result.acquiredAt) || result.acquiredAt > now()) throw Error('Invalid Home history')
            const entry = { item, starttime: window.starttime, endtime: window.endtime, acquiredAt: result.acquiredAt,
              ...(result.reconstruction ? { reconstruction: result.reconstruction } : {}) }
            if (project) entry.value = project(result.rows)
            else {
              // Borrow the existing shared reader's immutable rows, never copy
              // another raw dataset per client. At most three selected source
              // arrays (and two bounded acquisition batches) can remain here.
              entry.sourceRows = result.rows; entry.sourceMaxTime = -Infinity
              for (const row of result.rows) {
                const at = typeof row?.time === 'number' ? row.time : new Date(row?.time).getTime()
                if (Number.isFinite(at)) entry.sourceMaxTime = Math.max(entry.sourceMaxTime, at)
              }
            }
            entries[name] = entry
          } catch (error) {
            if (closed || selected !== generation) return
            delete entries[name]
            // Reconnect on the existing poll after temporary transport/capacity
            // failure. Original acquisition timestamps and expiry stay intact.
            retryAt = Math.min(retryAt, now() + historyRetryDelay(error))
          }
          changed()
        }
      }).finally(() => { pending.delete(key) })
      pending.set(key, task)
      changed()
      return task
    },
    prepare(station, nowMs, pvRaw) {
      return prepareHomeHistory(record, station, nowMs, pvRaw, (key, entry, reading, gaps, alpha, at) => {
        const signature = JSON.stringify({ reading: reading ?? null, gaps, pastHistory: !entry || entry.sourceMaxTime <= at,
          receiptUsable: reading?.fresh === true && reading.receivedAt <= at && at < reading.expiresAt })
        let cached = prepared.get(key)
        if (!cached || cached.entry !== entry || cached.signature !== signature) {
          cached = { entry, signature, base: prepareLiveHistoryBase(entry?.sourceRows ?? [], reading, at, { alpha, gaps }) }
          prepared.set(key, cached)
        }
        return liveHistoryPresentation(cached.base, at)
      })
    },
    get record() { return record },
    close() { closed = true; record = null; prepared.clear() },
    get statistics() { return { pending: pending.size > 0, activeBatches: pending.size, retainedEntries: Object.keys(record?.entries ?? {}).length,
      retainedSourceRows: Object.values(record?.entries ?? {}).reduce((total, entry) => total + (entry.sourceRows?.length ?? 0), 0), preparedCacheEntries: prepared.size, closed } },
  }
}
