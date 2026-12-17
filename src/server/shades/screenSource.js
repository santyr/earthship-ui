import { createOpenhabItemReader } from '../presentation/itemReader.js'
import { SHADE_MAPPING_FIELDS, validateShadeInstallation } from '../../lib/shades/installation.js'
import { createShadeScreenPresentation } from './screenPresentation.js'
const LEASE = 15000
// Registry comes only from the existing runtime's sanitized installation, never
// caller-selected Items or Things. Each fixed batch is shared across clients.
export function createShadeScreenSource({ installation, upstream, authorization, fetchImpl = fetch, now = Date.now, monotonic = () => performance.now() }) {
  let closed = false, pending = null, latest = null
  const initial = validateShadeInstallation(installation())
  const items = [...new Set(['Weather_Temperature_Evidence_JSON', ...(initial?.slots ?? []).flatMap(slot => [...SHADE_MAPPING_FIELDS.filter(key => key !== 'serviceThingUID').map(key => slot[key]), slot.resultItem]).filter(Boolean)])]
  const things = [...new Set((initial?.slots ?? []).map(slot => slot.serviceThingUID).filter(Boolean))]
  const registry = new Set([...items, ...things.map(uid => 'thing:' + uid)])
  const reader = createOpenhabItemReader({ upstream, authorization, fetchImpl, now, items, things, trustedThings: things,
    maxItems: 256, maxConcurrent: 2, maxBytes: 16384, timeoutMs: 5000, cacheMs: 1000 })
  return {
    read() {
      if (closed) return Promise.reject(Error('Shade source closed'))
      if (pending) return pending
      pending = Promise.resolve().then(async () => {
        let installationRaw
        try { installationRaw = installation() } catch { installationRaw = null }
        const validated = validateShadeInstallation(installationRaw)
        const names = ['Weather_Temperature_Evidence_JSON', ...new Set(((validated ?? initial)?.slots ?? []).flatMap(slot => [
          ...SHADE_MAPPING_FIELDS.filter(key => key !== 'serviceThingUID').map(key => slot[key]), slot.resultItem,
          slot.serviceThingUID ? 'thing:' + slot.serviceThingUID : null,
        ]).filter(Boolean))]
        if (names.some(name => !registry.has(name))) throw Error('Shade installation source registry changed')
        const states = {}, providers = {}, acquisition = {}, started = monotonic()
        for (let index = 0; index < names.length && monotonic() - started < 10000; index += 2) {
          const pair = names.slice(index, index + 2), results = await Promise.allSettled(pair.map(name => reader.read(name)))
          if (closed) throw Error('Shade source closed')
          for (let offset = 0; offset < pair.length; offset++) {
            const value = results[offset].status === 'fulfilled' ? results[offset].value : null, name = pair[offset]
            if (!value) continue
            acquisition[name] = value.acquiredAt
            if (name.startsWith('thing:')) providers[name.slice(6)] = { status: value.status }
            else states[name] = value.state
          }
        }
        latest = { installationRaw, knownInstallation: initial, states, providers, acquisition }
        return latest
      }).finally(() => { pending = null })
      return pending
    },
    peek() {
      if (closed || !latest) return {}
      const at = now()
      return Object.fromEntries(Object.entries(latest.states).filter(([name]) => Number.isFinite(latest.acquisition[name])
        && latest.acquisition[name] <= at && latest.acquisition[name] + LEASE > at))
    },
    close() { closed = true; latest = null; reader.close() },
  }
}
export function createAcquiredShadePresentation({ preview }) {
  let prepare
  return (source, { nowMs }) => {
    prepare ??= createShadeScreenPresentation({ initialInstallation: source.knownInstallation })
    const fresh = name => Number.isFinite(source.acquisition[name]) && source.acquisition[name] <= nowMs && source.acquisition[name] + LEASE > nowMs
    const states = Object.fromEntries(Object.entries(source.states).filter(([name]) => fresh(name)))
    // Keep bounded historical report bytes for last-known display, while
    // withholding current availability if any required acquisition has expired.
    for (const slot of validateShadeInstallation(source.installationRaw ?? source.knownInstallation)?.slots ?? []) {
      if (slot.stateItem && typeof source.states[slot.stateItem] === 'string') states[slot.stateItem] = source.states[slot.stateItem]
      if (slot.availabilityItem && SHADE_MAPPING_FIELDS.filter(key => key !== 'serviceThingUID').some(key => slot[key] && !fresh(slot[key]))) states[slot.availabilityItem] = 'NULL'
    }
    const providers = Object.fromEntries(Object.entries(source.providers).filter(([uid]) => fresh('thing:' + uid)))
    const snapshot = preview.read()
    const result = prepare({ installationRaw: source.installationRaw, states, providers, connected: Object.keys(states).length > 0,
      previewPositions: snapshot.positions, previewConnected: true }, { nowMs })
    const deadline = Object.entries(source.acquisition).filter(([name]) => fresh(name)).reduce((at, [, time]) => Math.min(at, time + LEASE), result.nextEvaluationAt)
    return { ...result, nextEvaluationAt: deadline, validUntil: new Date(deadline).toISOString(),
      provenance: { ...result.provenance, acquisition: source.acquisition, previewRevision: snapshot.revision } }
  }
}
