import { createHash } from 'node:crypto'
import { createAlertProjector, selectHeaderAlerts } from '../../lib/alerts/consoleAlerts.js'
import { computeStaleEssentials, ESSENTIAL_STALE_THRESHOLD_MS, TEMPERATURE_ITEMS } from '../../lib/alerts/staleness.js'
import { atomicSocFreshness } from '../../lib/alerts/atomicSoc.js'
import { advanceSourceEvidence } from '../../lib/openhab/sourceEvidence.js'
import { parseSourceTimestamp } from '../../lib/openhab/timestamp.js'
import { createEnergyForecastProducer } from './energyForecast.js'

export const TELEMETRY_ALERT_ITEMS = [...TEMPERATURE_ITEMS.map(item => item.name), 'BMS_SOC_Evidence_JSON', 'BMS_Comms_Status', 'BMS_DevicePresent']
const TEMPERATURE_NAMES = new Set(TEMPERATURE_ITEMS.map(item => item.name))
const LEASE_MS = 30000
const [outdoorTemperature, indoorTemperature] = TEMPERATURE_ITEMS.map(item => item.name)

function temperatureDifference(states, evidence, station, nowMs) {
  const readings = [indoorTemperature, outdoorTemperature].map(name => {
    // The station producer has already checked field identity, bounds and
    // expiry. Never mix its current snapshot with independently read Items.
    if (station) return Number.isFinite(station.current[name]) ? station.current[name] : null
    const source = evidence[name]
    const value = states[name]
    const at = source?.available && source.state === value ? parseSourceTimestamp(source.lastKnown, nowMs) : null
    if (at === null || nowMs - at > ESSENTIAL_STALE_THRESHOLD_MS) return null
    if (typeof value !== 'string' || !/^[+-]?[0-9]+(?:\.[0-9]+)?(?: °F)?$/.test(value)) return null
    const fahrenheit = Number(value.replace(/ °F$/, ''))
    return Number.isFinite(fahrenheit) ? fahrenheit : null
  })
  const [inside, outside] = readings
  const difference = inside === null || outside === null ? null : inside - outside
  return { label: Number.isFinite(difference) ? `${difference.toFixed(1)} °F inside minus outside` : 'Unavailable' }
}

// This reader retains only the two original temperature clock/value pairs.
// Acquisition time is a transport lease, never temperature freshness evidence.
export function createTelemetryAlertReader({ itemReader, now = Date.now }) {
  const evidence = {}
  let closed = false, pending = null
  return {
    read() {
      if (closed) return Promise.reject(Error('Telemetry alert reader closed'))
      if (pending) return pending
      pending = Promise.resolve().then(async () => {
        const states = {}, acquisition = {}
        for (const name of TELEMETRY_ALERT_ITEMS) {
          let result = null
          try { result = await itemReader.read(name, { waitForCapacity: true }) } catch {}
          if (closed) throw Error('Telemetry alert reader closed')
          const at = now(), maxBytes = name === 'BMS_SOC_Evidence_JSON' ? 2048 : 256
          if (!result || !Number.isFinite(result.acquiredAt) || result.acquiredAt > at || result.acquiredAt + LEASE_MS <= at
            || typeof result.state !== 'string' || Buffer.byteLength(result.state) > maxBytes) result = null
          if (result) acquisition[name] = result.acquiredAt
          if (TEMPERATURE_NAMES.has(name)) {
            const next = advanceSourceEvidence(evidence[name], result?.lastStateUpdate, result?.state, at)
            evidence[name] = next.evidence
            // Older pairs cannot replace accepted evidence. Missing acquisition
            // invalidates its availability without manufacturing a new clock.
            states[name] = evidence[name]?.state ?? 'NULL'
          } else states[name] = result?.state ?? 'NULL'
        }
        if (!Object.keys(acquisition).length) throw Error('Telemetry acquisition unavailable')
        return { states, evidence: structuredClone(evidence), acquisition }
      }).finally(() => { pending = null })
      return pending
    },
    close() { closed = true; for (const name of Object.keys(evidence)) delete evidence[name] },
  }
}

// One projector per server owner preserves transition identity across clients and
// unchanged acquisitions. Client-local transport and control outcomes are separate.
export function createTelemetryAlertPresentation({ stationSnapshot = null } = {}) {
  let currentTime = 0
  const projector = createAlertProjector({ now: () => currentTime })
  return (input, { nowMs = Date.now() } = {}) => {
    if (!Number.isSafeInteger(nowMs) || nowMs <= 0) throw Error('Invalid alert clock')
    currentTime = nowMs
    const states = input?.states ?? {}, evidence = input?.evidence ?? {}
    const clocks = Object.values(input?.acquisition ?? {})
    if (!clocks.length || clocks.some(at => !Number.isFinite(at) || at > nowMs)) throw Error('Missing alert acquisition')
    let deadline = Math.min(...clocks) + LEASE_MS
    if (deadline <= nowMs) throw Error('Alert acquisition expired')
    let station = null, stationProvenance = null, stationDeadline = null
    if (stationSnapshot) {
      let view
      try { view = stationSnapshot() } catch { view = null }
      const until = Date.parse(view?.validUntil)
      const available = view?.scope === 'station-status' && view.status === 'available' && until > nowMs
      const legacyAbsent = available && view.provenance?.reportPresent === false && view.data?.station?.mode === 'legacy'
      if (!legacyAbsent) {
        const current = available && view.provenance?.reportPresent === true && view.data?.station?.mode === 'v2'
          && ['fresh', 'partial', 'unavailable'].includes(view.data.status) && view.data.station.current
          && typeof view.data.station.current === 'object' && !Array.isArray(view.data.station.current)
        station = current ? { outdoor: { status: view.data.status }, current: view.data.station.current }
          : { outdoor: { status: 'unavailable' }, current: {} }
      }
      if (available) stationDeadline = until
      stationProvenance = { status: available ? view.data?.status ?? 'unavailable' : 'unavailable',
        reportPresent: legacyAbsent ? false : view?.provenance?.reportPresent ?? null,
        reportSha256: view?.provenance?.reportSha256 ?? null, generatedAt: view?.provenance?.generatedAt ?? null,
        sourceValidUntil: view?.validUntil ?? null }
    }
    const staleEssentials = computeStaleEssentials(evidence, nowMs, { values: states, ready: true, station })
    const projection = projector.update({ items: states, staleEssentials })
    const full = selectHeaderAlerts(projection.alerts)
    const withoutFreshness = selectHeaderAlerts(projection.alerts.filter(alert => !alert.id.startsWith('telemetry-stale:')))
    const receipt = atomicSocFreshness(states.BMS_SOC_Evidence_JSON, nowMs)
    const consider = at => { if (Number.isFinite(at) && at > nowMs) deadline = Math.min(deadline, at) }
    consider(stationDeadline)
    for (const name of TEMPERATURE_NAMES) if (evidence[name]?.available) consider(evidence[name].lastKnown + ESSENTIAL_STALE_THRESHOLD_MS + 1)
    if (receipt) { consider(receipt.validUntil); consider(receipt.recordedAt + 180000 + 1) }
    const label = view => ({ ...view, politeText: view.winner ? `${view.winner.shortText}${view.additionalCount ? ` +${view.additionalCount}` : ''}` : 'No active alerts',
      additionalLabel: `Show ${view.additionalCount} additional alert${view.additionalCount === 1 ? '' : 's'}` })
    const data = { schema: 'earthship-telemetry-alerts-presentation/v1', full: label(full), withoutFreshness: label(withoutFreshness),
      temperatureDifference: temperatureDifference(states, evidence, station, nowMs) }
    if (Buffer.byteLength(JSON.stringify(data)) > 16384 || full.ordered.length > 8) throw Error('Telemetry alert presentation bound exceeded')
    return { data, validUntil: new Date(deadline).toISOString(), nextEvaluationAt: deadline, provenance: {
      acquisition: input.acquisition,
      temperatures: Object.fromEntries([...TEMPERATURE_NAMES].map(name => [name, { sourceAt: evidence[name]?.lastKnown ?? null, available: evidence[name]?.available === true, conflicted: evidence[name]?.conflicted === true }])),
      socReceiptSha256: typeof states.BMS_SOC_Evidence_JSON === 'string' && Buffer.byteLength(states.BMS_SOC_Evidence_JSON) <= 2048 ? createHash('sha256').update(states.BMS_SOC_Evidence_JSON).digest('hex') : null,
      socRecordedAt: receipt?.recordedAt ?? null, socValidUntil: receipt?.validUntil ?? null,
      station: stationProvenance,
      automaticActuation: false,
    } }
  }
}

// Reuse one existing station projection for every alert client. Station source
// transitions reproject held alert inputs immediately without another Item read
// or a second station numerical implementation. The generic producer owns the
// original acquisition/evaluation leases and bounded timers.
export function createTelemetryAlertProducer({ reader, snapshots, now = Date.now, schedule = setTimeout, cancel = clearTimeout }) {
  let station = null, lastWire = null, unsubscribe = null, closed = false
  const prepare = createTelemetryAlertPresentation({ stationSnapshot: () => station })
  // One optional receipt from Home's faster acquisition. The alert reader still
  // owns the lease, device health, temperatures and all recovery after loss.
  let forwarded = null, displayed = null
  function projectPresentation(input, options) {
    const readAt = input.acquisition.BMS_SOC_Evidence_JSON
    // A completed independent check wins, including a failed read. While one
    // is in flight its earlier sample cannot roll the new receipt back.
    if (forwarded && (!Number.isSafeInteger(readAt) || readAt >= forwarded.acquiredAt)) forwarded = null
    if (forwarded) {
      input = { ...input, states: { ...input.states, BMS_SOC_Evidence_JSON: forwarded.state },
        acquisition: { ...input.acquisition, BMS_SOC_Evidence_JSON: forwarded.acquiredAt } }
    }
    const result = prepare(input, options)
    displayed = { acquiredAt: input.acquisition.BMS_SOC_Evidence_JSON, recordedAt: result.provenance.socRecordedAt }
    return result
  }
  const producer = createEnergyForecastProducer({ reader, snapshots, scope: 'telemetry-alerts', now, schedule, cancel, projectPresentation })
  return {
    start() {
      if (closed) return Promise.resolve()
      if (!unsubscribe) unsubscribe = snapshots.subscribe('station-status', wire => {
        if (closed || wire === lastWire) return
        lastWire = wire
        try { station = typeof wire === 'string' && Buffer.byteLength(wire) <= 131072 ? JSON.parse(wire) : null }
        catch { station = null }
        producer.reproject()
      })
      return producer.start()
    },
    refresh: producer.refresh,
    acceptBatteryEvidence({ state, acquiredAt }) {
      if (closed || !Number.isSafeInteger(displayed?.recordedAt) || !Number.isSafeInteger(displayed.acquiredAt)
        || !Number.isSafeInteger(acquiredAt) || acquiredAt <= displayed.acquiredAt) return
      const at = now()
      if (acquiredAt > at || acquiredAt + LEASE_MS <= at) return
      const receipt = atomicSocFreshness(state, at)
      if (!receipt || receipt.recordedAt > acquiredAt || receipt.recordedAt <= displayed.recordedAt) return
      forwarded = { state, acquiredAt }
      producer.reproject()
    },
    close() {
      if (closed) return
      closed = true; unsubscribe?.(); unsubscribe = null
      station = lastWire = forwarded = displayed = null
      producer.close()
    },
    get statistics() { return { stationSubscribed: Boolean(unsubscribe), retainedStation: station !== null, closed } },
  }
}
