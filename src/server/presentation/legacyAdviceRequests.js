import { createHash, randomUUID } from 'node:crypto'
import { parseAdvice } from '../../lib/household/advice.js'
export const adviceInteractionContract = (...values) => createHash('sha256').update(JSON.stringify(values)).digest('hex')
const failure = () => { throw Object.assign(Error('Advice interaction unavailable'), { status: 409 }) }
const actions = new Set(['acknowledge', 'report_action_taken', 'snooze', 'dismiss'])
// Server-only construction adapter. The existing private-file commit owner still
// independently validates durable identity, current advice and policy targets.
export function buildAdviceInteraction(input, source, { nowMs = Date.now(), eventId = randomUUID() } = {}) {
  if (!input || Array.isArray(input) || !Number.isSafeInteger(nowMs) || typeof eventId !== 'string' || !/^[0-9a-f-]{36}$/.test(eventId)) return failure()
  const expected = input.kind === 'declare' ? 'contract,kind,targetId,value' : input.kind === 'undo' ? 'contract,eventId,kind' : 'contract,kind,recommendationId'
  if (Object.keys(input).sort().join(',') !== expected) return failure()
  if (input.kind === 'declare') {
    const target = source.targets?.find(row => row.target === input.targetId)
    if (!target || input.contract !== adviceInteractionContract('declaration', target)) return failure()
    if (target.kind === 'shade' ? typeof input.value !== 'number' || !Number.isFinite(input.value) || input.value < 0 || input.value > 100 : !['open','closed'].includes(input.value)) return failure()
    return { path: '/api/household-advice-state', value: { event_id: eventId, target: target.target, kind: target.kind, value: input.value, valid_minutes: 30 },
      notice: 'Operator observation saved for 30 minutes. Advice will be reassessed on the household cycle.' }
  }
  if (input.kind === 'undo') {
    const event = source.events?.find(row => row.event_id === input.eventId && row.origin === 'operator' && row.kind !== 'undo')
    if (!event || input.contract !== adviceInteractionContract('undo', event)) return failure()
    return { path: '/api/household-advice-feedback', value: { event_id: eventId, report_id: event.report_id, recommendation_id: event.recommendation_id, kind: 'undo', snooze_until: null, corrects: event.event_id }, notice: 'Feedback saved.' }
  }
  if (!actions.has(input.kind)) return failure()
  const model = parseAdvice(source.raw, { nowMs }), rec = model?.current.find(row => row.recommendation_id === input.recommendationId)
  if (!rec || input.contract !== adviceInteractionContract('recommendation', model.report.report_id, rec)) return failure()
  return { path: '/api/household-advice-feedback', value: { event_id: eventId, report_id: model.report.report_id, recommendation_id: rec.recommendation_id, kind: input.kind,
    snooze_until: input.kind === 'snooze' ? new Date(nowMs + 1800000).toISOString() : null, corrects: null },
    notice: input.kind === 'report_action_taken' ? 'Action recorded as self-reported. Position and benefit remain separate evidence.' : 'Feedback saved.' }
}
