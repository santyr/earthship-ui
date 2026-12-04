import { createHistoryWindow, isHistoryPeriod } from '../../lib/charts/periods.js'
import { freshCurrentSoc } from '../../lib/battery/currentSoc.js'
import { atomicSocFreshness } from '../../lib/alerts/atomicSoc.js'
import { socBands } from '../../lib/openhab/values.js'
import { colors } from '../../lib/ui/tokens.js'
import { prepareHistoryChart } from './historyChart.js'
import { createHash } from 'node:crypto'
import { prepareBitcoinChart, prepareBitcoinOverviewChart } from './bitcoinChart.js'

export const INLINE_HISTORY_ITEMS = ['BMS_SOC', 'MPPT60_PV_Power', 'BTC_USD_Price']
export const INLINE_BATTERY_ITEMS = ['BMS_SOC_Evidence_JSON', 'BMS_Comms_Status', 'BMS_DevicePresent']
const DEFINITIONS = Object.freeze({
  'energy-solar': { name: 'MPPT60_PV_Power', label: 'PV Power', color: colors.solar },
  'energy-battery': { name: 'BMS_SOC', label: 'SoC' },
  'home-bitcoin': { name: 'BTC_USD_Price', label: 'BTC/USD' },
  'overview-bitcoin': { name: 'BTC_USD_Price', label: 'BTC/USD' },
})
export const INLINE_CHART_IDS = Object.freeze(Object.keys(DEFINITIONS))
export const isInlineBitcoinChart = chart => chart === 'home-bitcoin' || chart === 'overview-bitcoin'
// Historical candles tolerate a missed refresh; the live price receipt has its
// own shorter policy. This deadline is tied to acquisition, never retry time.
export const BITCOIN_HISTORY_MAX_AGE_MS = 600000
const BITCOIN_REFRESH_MS = 15000

// Two four-period charts plus one shared Bitcoin window bound anchors to nine.
// Viewport choices can never create an unbounded history or projection cache.
// Reader ownership remains with the parent middleware and is shared by clients.
export function createInlineHistoryOwner({ historyReader, itemReader, snapshots, now = Date.now } = {}) {
  const anchors = new Map(), cache = new Map()
  let active = 0, closed = false
  function read({ chart, hours, width }) {
    if (closed) return Promise.reject(Error('Chart owner closed'))
    const bitcoin = isInlineBitcoinChart(chart)
    if (!Object.hasOwn(DEFINITIONS, chart) || !isHistoryPeriod(hours) || (bitcoin && hours !== 24) || !Number.isInteger(width) || width < 1 || width > 2048) return Promise.reject(Error('Invalid registered chart request'))
    const key = JSON.stringify([chart, hours, width]), clock = now()
    const held = cache.get(key)
    const retained = bitcoin && held?.wire && held.expires > clock ? held : null
    if (held?.pending) return retained ? Promise.resolve(held.wire) : held.pending
    if (held?.expires > clock && (!bitcoin || held.refreshAfter > clock)) return Promise.resolve(held.wire)
    if (held) cache.delete(key)
    if (active >= 2) {
      if (retained) { cache.set(key, held); return Promise.resolve(held.wire) }
      return Promise.reject(Error('Chart capacity unavailable'))
    }
    for (const [candidate, entry] of cache) {
      if (cache.size < 8) break
      if (!entry.pending) cache.delete(candidate)
    }
    if (cache.size >= 8) return Promise.reject(Error('Chart cache capacity unavailable'))
    const anchorKey = JSON.stringify([bitcoin ? 'bitcoin' : chart, hours])
    let anchor = anchors.get(anchorKey)
    if (!anchor || anchor.expires <= clock) {
      anchor = { at: clock, expires: clock + 300000 }
      anchors.set(anchorKey, anchor)
    }
    const entry = { pending: null, wire: retained?.wire ?? null, expires: retained?.expires ?? 0, refreshAfter: 0 }
    cache.set(key, entry); active++
    entry.pending = Promise.resolve().then(async () => {
      try {
        const definition = DEFINITIONS[chart]
        const window = createHistoryWindow(hours, { nowMs: anchor.at }).history
        const history = await historyReader.read(definition.name, { ...window, includeStartState: chart === 'energy-battery' })
        const items = {}
        if (chart === 'energy-battery') {
          // Optional current evidence must not erase measured history on failure.
          const results = await Promise.allSettled(INLINE_BATTERY_ITEMS.map(name => itemReader.read(name)))
          results.forEach((result, i) => { if (result.status === 'fulfilled') items[INLINE_BATTERY_ITEMS[i]] = result.value.state })
        }
        if (closed) throw Error('Chart owner closed')
        const preparedAt = now()
        if (preparedAt >= anchor.expires) throw Error('History acquisition expired')
        let storage = null
        if (chart === 'energy-battery') {
          try { storage = JSON.parse(snapshots.read('storage-forecast')) } catch { /* optional forecast */ }
        }
        const storageDeadline = Date.parse(storage?.validUntil)
        const forecast = storage?.status === 'available' && storageDeadline > preparedAt ? storage.data?.forecast : null
        const evidence = atomicSocFreshness(items.BMS_SOC_Evidence_JSON, preparedAt)
        const series = [{ ...definition, ...(chart === 'energy-battery' ? { color: socBands(freshCurrentSoc(items, preparedAt)) } : {}) }]
        let data, historyStart = history.starttime
        if (chart === 'home-bitcoin') {
          // Both screens share acquisition. Home still renders only the
          // current partial hour and the previous 23 complete hours.
          const homeStart = Math.floor(anchor.at / 3600000) * 3600000 - 23 * 3600000
          historyStart = new Date(homeStart).toISOString()
          const rows = history.rows.filter(row => (typeof row.time === 'number' ? row.time : new Date(row.time).getTime()) >= homeStart)
          data = prepareBitcoinChart({ rows, hours: 24, nowMs: anchor.at, compact: true })
        } else if (chart === 'overview-bitcoin') {
          data = prepareBitcoinOverviewChart(history)
        } else {
          data = prepareHistoryChart({ series, pointsPerSeries: [history.rows], widthPx: width, nowMs: preparedAt,
            socForecast: forecast, socEvidenceRaw: items.BMS_SOC_Evidence_JSON,
            grid: { left: 40, right: 12, top: 6, bottom: 22 } })
          data.option.legend.show = false
          data.option.yAxis.splitNumber = 3
          data.option.yAxis.axisLabel = { ...data.option.yAxis.axisLabel, hideOverlap: true }
        }
        data.state = data.pointCount ? 'ready' : 'empty'
        if (bitcoin && (!Number.isSafeInteger(history.acquiredAt) || history.acquiredAt > preparedAt
            || history.acquiredAt + BITCOIN_HISTORY_MAX_AGE_MS <= preparedAt)) throw Error('Bitcoin history acquisition expired')
        const expires = bitcoin ? history.acquiredAt + BITCOIN_HISTORY_MAX_AGE_MS : Math.min(preparedAt + 30000, anchor.expires,
          evidence?.validUntil ?? Infinity, forecast ? storageDeadline : Infinity)
        const envelope = { schema: 'earthship-inline-history/v1', chart, hours, width,
          displayId: createHash('sha256').update(JSON.stringify(data)).digest('hex'),
          generatedAt: new Date(preparedAt).toISOString(), validUntil: new Date(expires).toISOString(),
          provenance: { item: definition.name, historyStart, historyEnd: history.endtime,
            historyAcquiredAt: new Date(history.acquiredAt).toISOString(),
            socRecordedAt: evidence?.recordedAt ?? null, storage: forecast ? storage.provenance : null }, data }
        const wire = JSON.stringify(envelope)
        if (Buffer.byteLength(wire) > 524288) throw Error('Chart envelope exceeds byte bound')
        entry.wire = wire; entry.expires = expires; entry.refreshAfter = bitcoin ? preparedAt + BITCOIN_REFRESH_MS : expires
        return wire
      } catch (error) {
        if (!closed && retained?.expires > now()) {
          entry.wire = retained.wire; entry.expires = retained.expires; entry.refreshAfter = now() + 5000
          return entry.wire
        }
        cache.delete(key); throw error
      }
      finally { entry.pending = null; active-- }
    })
    if (retained) {
      // Share bounded background acquisition while immediately serving the
      // unchanged prepared history. Failure cannot renew its source deadline.
      void entry.pending.catch(() => {})
      return Promise.resolve(retained.wire)
    }
    return entry.pending
  }
  async function readWithLease(input) {
    const wire = await read(input)
    const entry = cache.get(JSON.stringify([input.chart,input.hours,input.width]))
    // Background refresh may have replaced the cache since this immutable
    // Bitcoin view was selected. Its own original server deadline still holds.
    const bitcoin = isInlineBitcoinChart(input.chart)
    const expires = bitcoin ? Date.parse(JSON.parse(wire).validUntil) : entry?.expires
    const leaseMs = Number.isFinite(expires) ? Math.min(30000,expires-now()) : 0
    if(closed||(!bitcoin && entry?.wire!==wire)||leaseMs<=0)throw Error('Chart presentation expired')
    return {wire,leaseMs}
  }
  return { read, readWithLease, close() { closed = true; cache.clear(); anchors.clear() },
    get statistics() { return { active, entries: cache.size, anchors: anchors.size, closed } } }
}
