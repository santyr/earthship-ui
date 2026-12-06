import { randomUUID, createHash } from 'node:crypto'
import { validateShadeInstallation, manualShadeTargets, manualShadeRequest } from '../../lib/shades/installation.js'
import { manualOutcomePresentation } from '../../lib/shades/manualResult.js'
import { manualTargetContract } from './manualTargets.js'
const failure = (code, status = 409) => Object.assign(Error(code), { code, status })
const uuid = value => typeof value === 'string' && /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/.test(value)
// Presentation/request adapter only: existing authenticated execution owner
// remains the sole publisher and preserves commissioning, durable deduplication,
// manual authorization and independent priority STOP admission.
export function createManualShadeInteractions({ owner, installation, currentStates = () => ({}), readStates = async () => ({}), now = Date.now, idFactory = randomUUID }) {
  const records = new Map()
  let closed = false, ordinary = 0, stops = 0
  function prune() { const at = now(); for (const [id, record] of records) if (!record.pending && record.until <= at) records.delete(id) }
  function requireOpen(authority) { if (closed) throw failure('manual_unavailable', 503); if (!authority) throw failure('manual_authentication_required', 401); prune() }
  function targetFor(input) {
    const value = validateShadeInstallation(installation())
    const target = value && manualShadeTargets(value).find(target => target.id === input.targetId)
    if (!target || manualTargetContract(value, target) !== input.contract) throw failure('manual_target_changed')
    return target
  }
  function find(id, authority) {
    requireOpen(authority)
    if (!uuid(id) || !records.has(id)) throw failure('manual_interaction_unavailable', 404)
    return records.get(id)
  }
  const describe = record => ({ schema: 'earthship-manual-shade-ticket/v1', ticketId: record.id, targetId: record.input.targetId,
    status: record.status, expiresAt: new Date(record.until).toISOString() })
  function contextsFor(target, states) {
    states ??= {}
    return Object.fromEntries(target.slots.map(slot => {
      let health
      try { if (typeof states[slot.serviceStateItem] === 'string' && states[slot.serviceStateItem].length <= 8192) health = JSON.parse(states[slot.serviceStateItem]) } catch {}
      return [slot.number, health?.schema_version === 2 && typeof health.adapter_session_id === 'string'
        && Number.isSafeInteger(health.source_generation) && health.source_generation >= 0
        ? { adapterSession: health.adapter_session_id, sourceGeneration: health.source_generation } : {}]
    }))
  }
  async function project(record) {
    let states = {}
    if (record.request) try { states = await readStates() } catch {}
    if (closed) throw failure('manual_unavailable', 503)
    if (record.until <= now()) throw failure('manual_interaction_unavailable', 404)
    const selected = Object.fromEntries(record.slots.filter(slot => slot.resultItem).map(slot => [slot.resultItem, typeof states?.[slot.resultItem] === 'string' && states[slot.resultItem].length <= 32768 ? states[slot.resultItem] : 'NULL']))
    const key = createHash('sha256').update(JSON.stringify({ status: record.status, response: record.response, selected })).digest('hex')
    if (record.viewKey !== key) {
      const result = record.response ? manualOutcomePresentation(record.response, record.request, record.slots, selected, record.contexts, { includeEvidence: true })
        : { summary: record.status === 'ready' ? 'Awaiting explicit submission' : record.status === 'submitted' ? 'Sending manual request…' : 'Publication uncertain · outcome unknown. No retry was sent.', rows: [] }
      const { evidence = [], ...data } = result
      if (Buffer.byteLength(JSON.stringify(result)) > 16384) throw failure('manual_presentation_unavailable', 503)
      record.view = data; record.evidence = evidence; record.viewKey = key
    }
    return { schema: 'earthship-manual-shade-view/v1', ticketId: record.id, data: structuredClone(record.view),
      expiresAt: new Date(record.until).toISOString(), leaseMs: Math.min(5000, record.until - now()), refreshAfterMs: Math.min(3000, record.until - now()), provenance: { requestId: record.request?.request_id ?? null,
        requestedAtMs: record.request?.requested_at_ms ?? null, resultDigest: key, outcomes: structuredClone(record.evidence ?? []), automaticActuation: false, movementConfirmed: false } }
  }
  return {
    prepare(input, authority) {
      requireOpen(authority)
      if (!input || Array.isArray(input) || Object.keys(input).sort().join(',') !== 'command,contract,targetId'
        || typeof input.targetId !== 'string' || input.targetId.length > 48 || !/^[0-9a-f]{64}$/.test(input.contract ?? '')
        || !(typeof input.command === 'string' && ['UP','DOWN','STOP'].includes(input.command)
          || input.command && typeof input.command === 'object' && !Array.isArray(input.command)
          && Object.keys(input.command).join(',') === 'openPercent' && Number.isInteger(input.command.openPercent)
          && input.command.openPercent >= 0 && input.command.openPercent <= 100)) throw failure('invalid_manual_interaction', 400)
      if (records.size >= 64 || input.command !== 'STOP' && [...records.values()].filter(record => record.input.command !== 'STOP').length >= 32) throw failure('manual_capacity_unavailable', 503)
      const target = targetFor(input), id = idFactory()
      if (!uuid(id) || records.has(id)) throw failure('manual_identity_unavailable', 503)
      // Reuse the canonical capability validation and display/native conversion.
      manualShadeRequest(target, input.command, { requestId: id, requestedAtMs: now() })
      const record = { id, input: structuredClone(input), status: 'ready', until: now() + 30000, pending: null,
        slots: target.slots.map(slot => ({ number: slot.number, resultItem: slot.resultItem, commissionedEpoch: slot.commissionedEpoch, adapterShadeId: slot.adapterShadeId })),
        response: null, request: null, contexts: {}, viewKey: null, view: null, reading: null }
      records.set(id, record); return describe(record)
    },
    submit(id, authority, { stopOnly = false } = {}) {
      const record = find(id, authority)
      if (stopOnly && record.input.command !== 'STOP') throw failure('manual_stop_required', 400)
      if (record.pending) return record.pending
      if (record.status !== 'ready') return Promise.resolve(describe(record))
      const stop = record.input.command === 'STOP'
      if (stop ? stops >= 26 : ordinary >= 4) return Promise.reject(failure('manual_capacity_unavailable', 503))
      const target = targetFor(record.input)
      record.request = manualShadeRequest(target, record.input.command, { requestId: record.id, requestedAtMs: now() })
      record.contexts = contextsFor(target, currentStates())
      record.status = 'submitted'; record.until = now() + 900000
      if (stop) stops++; else ordinary++
      record.pending = Promise.resolve().then(async () => {
        try {
          if (closed) throw failure('manual_unavailable', 503)
          const response = await (target.individual ? owner.requestManual(record.request, authority) : owner.requestManualBatch(record.request, authority))
          if (Buffer.byteLength(JSON.stringify(response)) > 16384) throw failure('manual_result_unavailable', 503)
          record.response = structuredClone(response); record.status = 'settled'
        } catch { record.status = 'unknown' }
        finally { if (stop) stops--; else ordinary--; record.pending = null; record.viewKey = null }
        return describe(record)
      })
      return record.pending
    },
    async read(id, authority) {
      const record = find(id, authority)
      if (!record.reading) record.reading = project(record).finally(() => { record.reading = null })
      return record.reading
    },
    close() { closed = true; records.clear() },
    get statistics() { prune(); return { retained: records.size, ordinary, stops, closed } },
  }
}
