import { controlById, isCorrelatedControl } from '../../lib/controls/catalog.js'
import { outcomePresentation } from '../../lib/controls/controlState.js'
import { normalizeControlOutcome, CONTROL_OUTCOME_TTL_MS } from '../../lib/controls/outcomeProtocol.js'
import { projectConsoleAlerts, selectHeaderAlerts } from '../../lib/alerts/consoleAlerts.js'
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/
const labeled = alerts => {
  const view = selectHeaderAlerts(alerts)
  return { ...view, politeText: view.winner ? `${view.winner.shortText}${view.additionalCount ? ` +${view.additionalCount}` : ''}` : 'No active alerts',
    additionalLabel: `Show ${view.additionalCount} additional alert${view.additionalCount === 1 ? '' : 's'}` }
}
// The ids are opaque references to this browser's explicit interactions. The
// server owns expiry, latest-per-control selection, labels and header ordering.
export function prepareControlPresentation({ ticketIds, owner, telemetry = null, nowMs = Date.now() }) {
  if (!Number.isSafeInteger(nowMs) || nowMs <= 0 || !Array.isArray(ticketIds) || ticketIds.length > 32 || new Set(ticketIds).size !== ticketIds.length
    || ticketIds.some(id => typeof id !== 'string' || !UUID.test(id))) throw Error('Invalid control presentation request')
  const activeTicketIds = [], latest = new Map()
  let deadline = nowMs + 15000
  for (const id of ticketIds) {
    let ticket
    try { ticket = owner.read(id) } catch { continue }
    const until = Date.parse(ticket.expiresAt)
    if (!Number.isFinite(until) || until <= nowMs) continue
    activeTicketIds.push(id); deadline = Math.min(deadline, until)
    const outcome = ticket.outcome, control = controlById(ticket.controlId)
    if (!outcome || !control || !Number.isFinite(outcome.transitionAt) || outcome.transitionAt > nowMs
      || outcome.transitionAt + CONTROL_OUTCOME_TTL_MS <= nowMs) continue
    deadline = Math.min(deadline, outcome.transitionAt + CONTROL_OUTCOME_TTL_MS)
    const previous = latest.get(ticket.controlId)
    if (!previous || outcome.transitionAt > previous.outcome.transitionAt || outcome.transitionAt === previous.outcome.transitionAt && (outcome.transitionSequence ?? 0) >= (previous.outcome.transitionSequence ?? 0)) latest.set(ticket.controlId, { id, control, outcome })
  }
  const controls = {}, alertOutcomes = []
  for (const [controlId, { id, control, outcome }] of latest) {
    controls[controlId] = { ticketId: id, phase: outcome.phase, ...outcomePresentation(outcome.phase), reason: outcome.reason,
      transitionAt: outcome.transitionAt }
    // Preserve the legacy header's scope: direct-command acknowledgments were
    // local tile statuses, not correlated owner outcome alerts.
    if (isCorrelatedControl(control)) alertOutcomes.push(normalizeControlOutcome({ ...outcome, controlId, controlLabel: control.label }, () => nowMs))
  }
  const outcomeAlerts = projectConsoleAlerts({ outcomes: alertOutcomes, now: nowMs }).alerts.map(a => ({ ...a, activeSince: a.transitionAt }))
  const telemetryCurrent = telemetry?.status === 'available' && Date.parse(telemetry.validUntil) > nowMs
  const sourceAlerts = telemetryCurrent ? telemetry.data.full.ordered : [{ id: 'telemetry-presentation-unavailable', severity: 'warning', shortText: 'Telemetry alerts unavailable',
    fullText: 'The server cannot currently evaluate telemetry alerts.', route: null, dedupeKey: 'telemetry:presentation-unavailable', priorityKey: 'telemetry-stale', priorityOffset: 0 }]
  if (telemetryCurrent) deadline = Math.min(deadline, Date.parse(telemetry.validUntil))
  const all = [...sourceAlerts, ...outcomeAlerts]
  const data = { schema: 'earthship-control-outcomes-presentation/v1', activeTicketIds, controls,
    header: { full: labeled(all), withoutFreshness: labeled(all.filter(a => !a.id.startsWith('telemetry-stale:'))) } }
  if (Buffer.byteLength(JSON.stringify(data)) > 32768) throw Error('Control presentation response exceeds bound')
  return { schema: 'earthship-control-view/v1', data, validUntil: new Date(deadline).toISOString(),
    refreshAfterMs: Math.min(5000, deadline - nowMs), leaseMs: deadline - nowMs,
    provenance: { telemetryRevision: telemetry?.revision ?? null, automaticActuation: false } }
}
