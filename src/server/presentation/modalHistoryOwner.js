import { createHash } from 'node:crypto'
import { isHistoryPeriod } from '../../lib/charts/periods.js'
import { loadHistorySeries } from '../../lib/charts/historyRequest.js'
import { historyExtrema, localDayHistoryRange } from '../../lib/ui/homeCardState.js'
import { OUTDOOR, INDOOR } from '../../lib/charts/temperatureForecast.js'
import { atomicSocFreshness } from '../../lib/alerts/atomicSoc.js'
import { INLINE_BATTERY_ITEMS } from './inlineHistory.js'
import { MODAL_CHART_IDS, hasModalStationHistory, modalChartDefinition, modalStationGaps, prepareModalHistory, supportedStationRows } from './modalHistory.js'
import { prepareModalTemperature } from './modalTemperature.js'
import { nextHistoryDay } from './outdoorExtrema.js'

export function createModalHistoryOwner({ overlay, historyReader, itemReader, coreReader, snapshots, station, sharedStateEnabled, now = Date.now } = {}) {
  const cache = new Map(), anchors = new Map()
  let active = 0, closed = false
  function read({ chart, hours, width }) {
    if (closed) return Promise.reject(Error('Modal chart owner closed'))
    if (!MODAL_CHART_IDS.includes(chart) || !isHistoryPeriod(hours) || !Number.isInteger(width) || width < 1 || width > 2048) return Promise.reject(Error('Invalid registered modal chart request'))
    const key = JSON.stringify([chart, hours, width]), at = now(), held = cache.get(key)
    if (held?.pending) return held.pending
    if (held?.expires > at) return Promise.resolve(held.wire)
    if (held) cache.delete(key)
    if (active >= 2) return Promise.reject(Error('Modal chart capacity unavailable'))
    for (const [candidate, entry] of cache) { if (cache.size < 8) break; if (!entry.pending) cache.delete(candidate) }
    if (cache.size >= 8) return Promise.reject(Error('Modal chart cache capacity unavailable'))
    // Ten registered chart intents times four periods, never client-created IDs.
    const anchorKey = JSON.stringify([chart, hours])
    let anchor = anchors.get(anchorKey)
    if (!anchor || anchor.expires <= at) { anchor = { at, expires: Math.min(at + 300000, nextHistoryDay(at)) }; anchors.set(anchorKey, anchor) }
    const entry = { controller: new AbortController(), pending: null, wire: null, expires: 0 }
    cache.set(key, entry); active++
    entry.pending = Promise.resolve().then(async () => {
      const controller = entry.controller, acquisition = [], items = {}
      let tail = Promise.resolve(), queued = 0
      const check = () => { if (closed || controller.signal.aborted) throw Error('Modal chart cancelled') }
      const abortable = promise => new Promise((resolve, reject) => {
        const aborted = () => reject(Error('Modal chart cancelled'))
        if (controller.signal.aborted) { reject(Error('Modal chart cancelled')); return }
        controller.signal.addEventListener('abort', aborted, { once: true })
        Promise.resolve(promise).then(resolve, reject).finally(() => controller.signal.removeEventListener('abort', aborted))
      })
      const client = { getHistory(name, options) {
        if (++queued > 5) { queued--; return Promise.reject(Error('Modal history queue bound exceeded')) }
        const task = tail.then(async () => {
          check(); if (options.signal?.aborted) throw options.signal.reason
          const value = await abortable(historyReader.read(name, options))
          check(); if (options.signal?.aborted) throw options.signal.reason
          acquisition.push({ item: name, starttime: value.starttime, endtime: value.endtime, acquiredAt: new Date(value.acquiredAt).toISOString(),
            ...(options.includeStartState ? { startStateRequested: true } : {}),
            ...(value.reconstruction ? { reconstruction: value.reconstruction } : {}) })
          return value.rows
        }).finally(() => { queued-- })
        tail = task.catch(() => {})
        return task
      } }
      const deadline = setTimeout(() => controller.abort(Error('Modal chart deadline exceeded')), 30000)
      deadline.unref?.()
      try {
        let stationModel = null
        if (chart === 'pressure') {
          stationModel = station?.readModel()
          if (!stationModel) { try { stationModel = JSON.parse(snapshots.read('station-status')) } catch { /* unavailable selection */ } }
        }
        const stationDeadline = Date.parse(stationModel?.validUntil)
        const pressure = stationModel?.status === 'available' && stationDeadline > now() ? stationModel.data?.pressure : null
        const definition = modalChartDefinition(chart, { pressure, nowMs: at })
        const temperatureSeries = definition.series.find(source => [OUTDOOR, INDOOR].includes(source.name))
        const outdoor = definition.series.some(source => source.name === OUTDOOR)
        const dayRange = temperatureSeries ? localDayHistoryRange(new Date(anchor.at)) : null
        // All numerical loading/validation and location-boundary handling stays
        // in the existing history owner. At most five reads queue per projection.
        const historySeries = chart === 'rain' ? definition.series.map(source => ({ ...source, includeStartState: true })) : definition.series
        const history = loadHistorySeries({ client, series: historySeries, hours, nowMs: anchor.at, signal: controller.signal,
          invalidRowPolicy: definition.presentation === 'candlestick' ? 'omit' : 'strict' })
        const optional = (async () => {
          if (chart === 'battery') {
            const values = await abortable(Promise.allSettled(INLINE_BATTERY_ITEMS.map(name => itemReader.read(name))))
            values.forEach((result, i) => { if (result.status === 'fulfilled') items[INLINE_BATTERY_ITEMS[i]] = result.value.state })
          }
          let core = null
          if (temperatureSeries) {
            try {
              if (sharedStateEnabled || outdoor) core = await abortable(coreReader.read())
              else items.Thermal_Model_JSON = (await abortable(itemReader.read('Thermal_Model_JSON'))).state
            } catch { /* missing forecast must not erase measured history */ }
            if (!sharedStateEnabled && outdoor) items.Forecast_10Day_JSON = core?.detailRaw
          }
          return core
        })()
        const [result, core] = await Promise.all([history, optional])
        check()
        const historyStation = hasModalStationHistory(definition.series) ? station?.readModel() ?? stationModel : null
        const outages = historyStation?.source?.outages
        let daily = null
        if (temperatureSeries) {
          try {
            const rows = await client.getHistory(temperatureSeries.name, { ...dayRange, includeStartState: true, signal: controller.signal })
            daily = historyExtrema(supportedStationRows(rows, modalStationGaps(temperatureSeries.name, outages)))
          }
          catch { /* independently unavailable daily extrema */ }
        }
        check()
        const preparedAt = now()
        if (preparedAt >= anchor.expires) throw Error('History anchor expired')
        const currentDay = temperatureSeries ? localDayHistoryRange(new Date(preparedAt)).starttime : null
        if (dayRange && currentDay !== dayRange.starttime) daily = null
        const temperature = temperatureSeries ? prepareModalTemperature(definition.series, { sharedStateEnabled, state: core, overlay, items, nowMs: preparedAt }) : null
        const data = prepareModalHistory({ chart, hours, width, nowMs: preparedAt, result, items, pressure, outages, temperature, daily })
        const evidence = atomicSocFreshness(items.BMS_SOC_Evidence_JSON, preparedAt)
        const expires = Math.min(preparedAt + 30000, anchor.expires, evidence?.validUntil ?? Infinity,
          temperature?.validUntil ? Date.parse(temperature.validUntil) : Infinity,
          temperatureSeries ? nextHistoryDay(preparedAt) : Infinity, pressure ? stationDeadline : Infinity)
        if (expires <= preparedAt) throw Error('Modal source expired')
        const wire = JSON.stringify({ schema: 'earthship-modal-history/v1', chart, hours, width,
          generatedAt: new Date(preparedAt).toISOString(), validUntil: new Date(expires).toISOString(),
          displayId: createHash('sha256').update(JSON.stringify(data)).digest('hex'),
          provenance: { histories: acquisition, temperature: temperature?.provenance ?? null, pressure: pressure ? stationModel.provenance : null,
            stationOutageEvidence: definition.series.some(source => modalStationGaps(source.name, outages).length)
              ? { generatedAt: historyStation.provenance?.generatedAt ?? null, reportSha256: historyStation.provenance?.reportSha256 ?? null } : null,
            socRecordedAt: evidence?.recordedAt ?? null, historyErrors: result.errors.map(row => ({ item: row.source.name, code: row.error?.code ?? 'unavailable' })) }, data })
        if (Buffer.byteLength(wire) > 524288) throw Error('Modal chart envelope exceeds byte bound')
        check(); entry.wire = wire; entry.expires = expires
        return wire
      } catch (error) { cache.delete(key); throw error }
      finally { clearTimeout(deadline); controller.abort(); entry.pending = null; active-- }
    })
    return entry.pending
  }
  async function readWithLease(input) {
    const wire = await read(input)
    const entry = cache.get(JSON.stringify([input.chart,input.hours,input.width]))
    const leaseMs = entry ? Math.min(30000,entry.expires-now()) : 0
    if(closed||entry?.wire!==wire||leaseMs<=0)throw Error('Chart presentation expired')
    return {wire,leaseMs}
  }
  return { read, readWithLease, close() { closed = true; overlay?.clear(); for (const entry of cache.values()) entry.controller.abort(); cache.clear(); anchors.clear() },
    get statistics() { return { active, entries: cache.size, anchors: anchors.size, closed } } }
}
