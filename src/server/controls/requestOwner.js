import { submitDirectCommand } from '../../lib/controls/directCommandProtocol.js'
import { controlById, isCorrelatedControl, commandTargetFor } from '../../lib/controls/catalog.js'
import { isAllowedProxyRequest } from '../../lib/openhab/proxyPolicy.js'
import { submitControlRequest } from '../../lib/controls/requestProtocol.js'

const ID = /^[A-Za-z0-9][A-Za-z0-9._:-]{7,127}$/
const RETENTION_MS = 15 * 60000
// The ticketed HTTP runtime supplies explicit interactions and the existing
// equipment eligibility decision; direct acknowledgments stay unconfirmed.
// Constructing it never reads telemetry or sends commands; uncertain POSTs are
// never repeated, and accepted still means sent-unconfirmed rather than complete.
export function createControlRequestOwner({ client, items, releaseMode = 'maintenance', admit = () => false, recheck = null, now = Date.now,
  setTimer = setTimeout, clearTimer = clearTimeout, nextSequence, maxRecords = 32, maxActive = 8 } = {}) {
  if (!Number.isInteger(maxRecords) || maxRecords < 1 || maxRecords > 32 || !Number.isInteger(maxActive) || maxActive < 1 || maxActive > 8 || maxActive > maxRecords) throw Error('Invalid request owner capacity')
  if (!client?.sendCommand || !items?.subscribe) throw Error('Explicit request dependencies required')
  let sequence = 0
  const nextTransition = nextSequence ?? (() => ++sequence)
  const records = new Map()
  let active = 0, expiryTimer = null, closed = false
  function sweep() {
    clearTimer(expiryTimer); expiryTimer = null
    const at = now()
    for (const [key, record] of records) if (!record.active && record.expiresAt <= at) records.delete(key)
    let next = Infinity
    for (const record of records.values()) if (!record.active) next = Math.min(next, record.expiresAt)
    if (!closed && Number.isFinite(next)) { expiryTimer = setTimer(sweep, Math.max(1, next - now())); expiryTimer?.unref?.() }
  }
  const publicResult = record => ({ interactionId: record.interactionId, controlId: record.controlId, phase: record.phase, reason: record.reason, transitionAt: record.transitionAt, transitionSequence: record.transitionSequence, expiresAt: record.expiresAt })
  return {
    submit({ sessionId, interactionId, controlId, command } = {}) {
      if (closed) throw Error('Request owner closed')
      if (typeof sessionId !== 'string' || typeof interactionId !== 'string' || !ID.test(sessionId) || !ID.test(interactionId)) throw Error('Invalid interaction identity')
      const control = controlById(controlId)
      const directTarget = commandTargetFor(control)
      if (!isCorrelatedControl(control) && !directTarget) throw Error('Unknown catalog control')
      const target = directTarget ?? control.requestItem
      const extras = {}
      if (directTarget || ['owned-binary', 'policy-status'].includes(control.kind)) {
        if (!['ON', 'OFF'].includes(command)) throw Error('Explicit ON/OFF intent required')
        extras.command = command
        if (control.kind === 'owned-binary') extras.device = control.device
      } else if (command !== undefined) throw Error('Pulse interaction does not accept a command')
      const signature = JSON.stringify([controlId, extras]), key = `${sessionId}/${interactionId}`
      sweep()
      const previous = records.get(key)
      if (previous) { if (previous.signature !== signature) throw Error('Interaction identity conflict'); return previous.promise }
      if (!isAllowedProxyRequest('POST', `/rest/items/${target}`, releaseMode, { ticketed: true }) || admit({ sessionId, interactionId, controlId, control, command }) !== true) throw Error('Equipment request not admitted')
      if (active >= maxActive || records.size >= maxRecords) throw Error('Request capacity unavailable')
      const controller = new AbortController(), at = now()
      const record = { sessionId, interactionId, controlId, signature, controller, active: true, phase: 'pending', reason: '', transitionAt: at, transitionSequence: nextTransition(), expiresAt: at + RETENTION_MS, promise: null }
      records.set(key, record); active++
      const update = result => {
        record.phase = result.phase; record.reason = String(result.reason ?? '').slice(0, 512)
        record.transitionAt = now(); record.transitionSequence = nextTransition(); record.expiresAt = record.transitionAt + RETENTION_MS; sweep()
      }
      if (directTarget) {
        record.promise = Promise.resolve().then(async () => {
          try {
            if (recheck) {
              let allowed = false
              try { allowed = await recheck({ sessionId, interactionId, controlId, control, command }) } catch {}
              if (allowed !== true) throw Error(`sendCommand ${target} 403`)
            }
            const result = await submitDirectCommand(control, command, { client, signal: controller.signal })
            update({ phase: result.status === 'accepted' ? 'accepted' : 'unknown', reason: result.status === 'accepted' ? '' : 'Outcome unknown' })
          } catch (error) {
            const rejected = /sendCommand\s+\S+\s+\d{3}/.test(String(error?.message ?? ''))
            update({ phase: rejected ? 'error' : 'unknown', reason: rejected ? 'request_rejected' : 'Outcome unknown' })
          } finally {
            if (record.active) { record.active = false; active-- }
            controller.abort(); sweep()
          }
          return publicResult(record)
        })
        return record.promise
      }
      record.promise = submitControlRequest(control, extras, { client: { sendCommand: (name, body) => client.sendCommand(name, body, { signal: controller.signal }) }, items, now, setTimer, clearTimer, signal: controller.signal,
        onResult: update, recordOutcome: update,
        beforePost: recheck ? async () => {
          let allowed = false
          try { allowed = await recheck({ sessionId, interactionId, controlId, control, command }) } catch {}
          if (allowed !== true) throw Error(`sendCommand ${control.requestItem} 403`)
        } : undefined,
        onFinished() { if (record.active) { record.active = false; active-- }; controller.abort(); sweep() },
      }).then(() => publicResult(record))
      return record.promise
    },
    read(sessionId, interactionId) { sweep(); const record = records.get(`${sessionId}/${interactionId}`); return record ? publicResult(record) : null },
    close() {
      if (closed) return
      closed = true
      for (const record of records.values()) record.controller.abort()
      records.clear(); clearTimer(expiryTimer); expiryTimer = null
    },
    get statistics() { return { active, retained: records.size, closed } },
  }
}
