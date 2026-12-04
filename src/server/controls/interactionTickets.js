import { randomUUID } from 'node:crypto'
import { controlById, isCorrelatedControl, commandTargetFor } from '../../lib/controls/catalog.js'
import { prepareControls } from '../presentation/controls.js'
import { createControlRequestOwner } from './requestOwner.js'

const UNUSED_MS = 30000, RETENTION_MS = 15 * 60000
// Server-issued, single-use interaction identity. No caller can recreate an
// expired/evicted ticket by replaying its former id. All equipment decisions are
// refreshed at submission; these tickets never grant independent actuation rights.
// Construction alone performs no acquisition or command submission.
export function createControlInteractionTickets({ reader, client, items, releaseMode = 'maintenance', capabilities,
  now = Date.now, schedule = setTimeout, cancel = clearTimeout, maxTickets = 32 } = {}) {
  if (!reader?.read || !Number.isInteger(maxTickets) || maxTickets < 1 || maxTickets > 32) throw Error('Invalid ticket dependencies or bound')
  const tickets = new Map(), approvals = new Set(), sessionId = randomUUID()
  let closed = false, timer = null, admissions = 0, transitionSequence = 0
  const owner = createControlRequestOwner({ client, items, releaseMode, now, setTimer: schedule, clearTimer: cancel,
    nextSequence: () => ++transitionSequence, maxRecords: maxTickets, maxActive: Math.min(8, maxTickets),
    admit: ({ sessionId: submittedSession, interactionId }) => submittedSession === sessionId && approvals.has(interactionId),
    recheck: async ({ interactionId }) => {
      const ticket = tickets.get(interactionId)
      if (!ticket || closed || now() >= ticket.admitUntil) return false
      const row = await eligible(ticket.controlId)
      return !closed && now() < ticket.admitUntil && row.commandContract === ticket.prepared.commandContract && row.nextCommand === ticket.prepared.nextCommand
    },
  })
  function current(ticket) {
    const outcome = owner.read(sessionId, ticket.id)
    if (outcome) { ticket.outcome = outcome; ticket.expiresAt = outcome.expiresAt }
    return structuredClone({ ticketId: ticket.id, controlId: ticket.controlId, status: ticket.status,
      prepared: ticket.prepared ?? null, outcome: ticket.outcome ?? null,
      expiresAt: new Date(ticket.expiresAt).toISOString() })
  }
  function sweep() {
    cancel(timer); timer = null
    const at = now()
    let next = Infinity
    for (const [id, ticket] of tickets) {
      if (ticket.status === 'submitted') current(ticket)
      if (ticket.expiresAt <= at && !ticket.submitting) tickets.delete(id)
      else next = Math.min(next, ticket.expiresAt > at ? ticket.expiresAt : at + 1000)
    }
    if (!closed && Number.isFinite(next)) { timer = schedule(sweep, Math.max(1, next - now())); timer?.unref?.() }
  }
  function requireTicket(id) {
    sweep()
    const ticket = tickets.get(id)
    if (closed || !ticket) throw Error('Interaction ticket unavailable')
    return ticket
  }
  async function eligible(controlId) {
    if (admissions >= 8) throw Error('Control admission capacity unavailable')
    admissions++
    let input
    try { input = await reader.read() } finally { admissions-- }
    if (closed) throw Error('Interaction owner closed')
    const at = now(), projection = prepareControls(input, { nowMs: at, releaseMode, ...(capabilities ? { capabilities } : {}) })
    const row = projection.data.controls.find(c => c.id === controlId)
    if (!row?.view.enabled) throw Error('Control no longer eligible')
    // The display lease is 15 seconds. Submission demands a newly acquired
    // control snapshot, bounded to five seconds at the admission point.
    const control = controlById(controlId)
    const required = [control.stateItem, ...(control.providerThingUid ? ['thing:' + control.providerThingUid] : []),
      ...(['owned-binary', 'policy-status'].includes(control.kind) ? ['NightLoadOverride_Result'] : []),
      ...(control.kind === 'owned-binary' && !control.overrideIndependent ? ['OverrideSwitch'] : [])]
    if (required.some(name => !Number.isFinite(input.acquisition[name]) || at - input.acquisition[name] > 5000)) throw Error('Control admission acquisition expired')
    return row
  }
  return {
    async prepare(controlId, commandContract) {
      if (closed || !isCorrelatedControl(controlById(controlId)) && !commandTargetFor(controlById(controlId))) throw Error('Catalog interaction required')
      if (commandContract !== undefined && (typeof commandContract !== 'string' || !/^[a-f0-9]{64}$/.test(commandContract))) throw Error('Invalid displayed control contract')
      sweep()
      if (tickets.size >= maxTickets) throw Error('Interaction ticket capacity unavailable')
      const id = randomUUID(), ticket = { id, controlId, status: 'preparing', expiresAt: now() + UNUSED_MS, admitUntil: now() + UNUSED_MS, submitting: false, promise: null }
      tickets.set(id, ticket); sweep()
      try {
        const prepared = await eligible(controlId)
        if (commandContract !== undefined && commandContract !== prepared.commandContract) throw Error('Displayed control state changed')
        if (!tickets.has(id) || now() >= ticket.admitUntil) throw Error('Interaction preparation expired')
        ticket.prepared = prepared; ticket.status = 'ready'
        return current(ticket)
      } catch (error) { tickets.delete(id); throw error }
      finally { sweep() }
    },
    submit(id) {
      const ticket = requireTicket(id)
      if (ticket.promise) return ticket.promise
      if (ticket.status !== 'ready') throw Error('Interaction ticket not ready')
      ticket.status = 'submitted'; ticket.submitting = true
      // Install the single promise before acquisition so concurrent duplicate
      // submissions cannot each admit/forward a request.
      ticket.promise = Promise.resolve().then(async () => {
        try {
          const row = await eligible(ticket.controlId)
          if (now() >= ticket.admitUntil) throw Error('Interaction ticket expired before admission')
          if (row.commandContract !== ticket.prepared.commandContract || row.nextCommand !== ticket.prepared.nextCommand) throw Error('Displayed control state changed')
          approvals.add(id)
          let pending
          try { pending = owner.submit({ sessionId, interactionId: id, controlId: ticket.controlId,
            ...(row.nextCommand === null ? {} : { command: row.nextCommand }) }) }
          finally { approvals.delete(id) }
          ticket.forwarded = true
          ticket.outcome = await pending
          ticket.expiresAt = ticket.outcome.expiresAt
          return current(ticket)
        } catch (error) {
          // Canonical transport outcomes normally resolve. Any unexpected failure
          // after forwarding must still remain unknown, never a claimed refusal.
          ticket.status = ticket.forwarded ? 'submitted' : 'refused'
          ticket.expiresAt = now() + RETENTION_MS
          ticket.outcome = { phase: ticket.forwarded ? 'unknown' : 'error', reason: ticket.forwarded ? 'Outcome unknown' : String(error.message).slice(0, 256), transitionAt: now(), transitionSequence: ++transitionSequence }
          return current(ticket)
        } finally { ticket.submitting = false; sweep() }
      })
      return ticket.promise
    },
    read(id) { return current(requireTicket(id)) },
    close() { if (closed) return; closed = true; owner.close(); tickets.clear(); approvals.clear(); cancel(timer); timer = null },
    get statistics() { return { tickets: tickets.size, active: owner.statistics.active, admissions, closed } },
  }
}
