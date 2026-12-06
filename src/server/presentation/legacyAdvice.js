import { adviceInteractionContract } from './legacyAdviceRequests.js'
import { percentageInput, observedStateInput } from './inputConstraints.js'
import { parseAdvice, feedbackStatus } from '../../lib/household/advice.js'
import { adviceAge } from '../../lib/household/advicePresentationValues.js'
const words = value => value.replaceAll('_', ' ')
const families = { shades: 'SHADE_POSITION', ventilation: 'VENTILATION_WINDOW', energy: 'FLEXIBLE_LOAD_TIMING' }
// Prepared rendering only: canonical validation/feedback policy owns semantics.
// Journals and reports remain server inputs; no raw numerical report is returned.
export function prepareLegacyAdvice({ raw, events = [], declarations = [], targets = [], refreshFailed = false }, { nowMs = Date.now() } = {}) {
  if (!Number.isSafeInteger(nowMs) || !Array.isArray(events) || events.length > 160 || !Array.isArray(declarations) || declarations.length > 64 || !Array.isArray(targets) || targets.length > 2
    || Buffer.byteLength(JSON.stringify([events, declarations, targets])) > 262144) throw Error('Legacy advice input exceeds bound')
  events = [...new Map(events.map(event => [event.event_id, event])).values()]
  const model = parseAdvice(raw, { nowMs }), report = model?.report
  const time = value => new Intl.DateTimeFormat('en-US', { timeZone: report?.timezone ?? 'America/Denver', hour: 'numeric', minute: '2-digit' }).format(Date.parse(value))
  const transitions = [nowMs + 60000]
  const consider = value => { const at = Date.parse(value); if (Number.isFinite(at) && at > nowMs) transitions.push(at) }
  if (report) {
    consider(report.valid_until)
    const evaluated = Date.parse(report.evaluated_at)
    transitions.push(evaluated + (Math.floor((nowMs - evaluated) / 60000) + 1) * 60000)
    for (const domain of Object.values(report.domains)) { consider(domain.valid_until); for (const row of domain.comparison) consider(row.horizon_end) }
    for (const rec of report.recommendations) for (const field of ['start_at', 'end_at', 'review_at', 'valid_until', 'source_valid_until']) consider(rec[field])
  }
  for (const event of events) { consider(event.at); consider(event.snooze_until) }
  const current = (refreshFailed ? [] : model?.current ?? []).filter(rec => !declarations.some(d => d.target === rec.target && Date.parse(d.reported_at) > Date.parse(rec.decision_at)))
  const visible = current.filter(rec => !['dismissed','snoozed'].includes(feedbackStatus(rec, events, nowMs)))
  const cards = Object.fromEntries(visible.map(rec => [rec.recommendation_id, {
    id: rec.recommendation_id, interactionContract: adviceInteractionContract('recommendation', report.report_id, rec), action: rec.action, reason: rec.reason,
    whenLabel: `${Date.parse(rec.start_at) > nowMs ? 'Later today' : 'Recommended now'} · ${time(rec.start_at)}–${time(rec.end_at)} · review ${time(rec.review_at)}`,
    basisLabel: `${words(rec.evidence_basis)} · ${rec.conditions.length ? 'Check conditions first' : 'Evidence-limited comparison'}`,
    requiredTargetsLabel: rec.kind === 'SHADE_POSITION' ? `Required targets: ${rec.action_spec.shade_ids.join(', ')}.` : null,
    baselineLabel: `Baseline: ${JSON.stringify(rec.baseline.state)} · ${words(rec.baseline.basis)}`,
    comparison: rec.comparison.map(row => ({ alternative: row.alternative, outcomeLabel: `${row.outcome}${row.value === null ? '' : ` · ${row.value.toFixed(1)} ${row.unit}`}` })),
    details: [...rec.conditions, ...rec.limitations], validityLabel: `Source validity: ${time(rec.source_valid_until)}. Advice validity: ${time(rec.valid_until)}.`,
    reassessLabel: `Reassess on: ${rec.invalidation_triggers.join('; ')}.`, feedbackLabel: words(feedbackStatus(rec, events, nowMs)),
  }]))
  const views = {}
  for (const scope of ['all', ...Object.keys(families)]) {
    const scopedCurrent = current.filter(rec => scope === 'all' || rec.kind === families[scope])
    const scopedVisible = visible.filter(rec => scope === 'all' || rec.kind === families[scope])
    const provisional = Object.entries(report?.domains ?? {}).filter(([domain, result]) => (scope === 'all' || domain === scope) && result.reason.startsWith('provisional_') && result.comparison.length > 1)
      .map(([domain, result]) => ({ domain, alternative: result.comparison[1].alternative, outcome: result.comparison[1].outcome,
        expired: nowMs >= Math.min(Date.parse(result.valid_until), Date.parse(result.comparison[1].horizon_end)) }))
      .sort((a,b) => Number(a.expired)-Number(b.expired) || (a.domain === 'ventilation' ? -1 : b.domain === 'ventilation' ? 1 : 0))
    const summaryExpired = refreshFailed || (!scopedVisible.length && (provisional.length ? provisional.every(row => row.expired) : Boolean(model?.expired)))
    const currentProvisional = refreshFailed || model?.expired ? [] : provisional.filter(row => !row.expired)
    const domains = Object.entries(model?.domains ?? {}).filter(([name]) => scope === 'all' || name === scope)
    views[scope] = {
      heading: scope === 'all' ? 'Recommended now / Later today / Review needed' : `${words(scope)} advice`,
      visibleIds: scopedVisible.map(rec => rec.recommendation_id), provisional, summaryExpired,
      summaryText: [...scopedVisible.map(rec => rec.action), ...currentProvisional.map(row => row.alternative)].slice(0,2).join(' · ') || (!model || summaryExpired || refreshFailed ? 'Awaiting fresh evidence' : 'No current suggestion'),
      compactText: scopedVisible[0]?.action ?? (model?.expired ? 'Last advice expired' : domains[0] ? words(domains[0][1].reason) : 'Awaiting a verified household issue'),
      compactTitle: scopedVisible[0]?.reason ?? '',
      emptyLabel: !scopedVisible.length && !provisional.length ? scopedCurrent.length ? 'Advice dismissed or snoozed.' : 'No current actionable suggestion.' : null,
      domains: domains.map(([name,result]) => ({ label: `${words(name)}:`, detail: `${words(result.status)} · ${words(result.reason)}${result.missing.length ? ` · needed: ${result.missing.map(words).join(', ')}` : ''}` })),
    }
  }
  const data = { schema: 'earthship-legacy-advice-presentation/v1', views, cards,
    available: Boolean(model), expired: Boolean(model?.expired), refreshFailed,
    basisLabel: report ? `Evaluated ${adviceAge(report.evaluated_at,nowMs)} · ${time(report.evaluated_at)} · updates every 5 minutes` : null,
    provisionalIssueLabel: report ? `Provisional · issued ${time(report.evaluated_at)}` : null,
    failureLabel: refreshFailed ? `Update failed · ${model ? 'showing the last evaluation; awaiting fresh evidence.' : 'awaiting a verified household issue.'}` : null,
    statusLabel: !model ? 'Current advice unavailable · awaiting a verified household issue.' : model.expired ? 'Last advice expired · awaiting fresh evidence.' : refreshFailed ? 'Last advice is stale until a successful update.' : null,
    history: events.filter(event => event.kind !== 'undo' && !events.some(undo => undo.kind === 'undo' && undo.corrects === event.event_id)).map(event => ({ id: event.event_id,
      label: event.kind === 'target_observed' ? `Target observed: ${event.target} · ${time(event.at)}. Motivation and thermal benefit remain unverified.` : `${words(event.kind)} · ${time(event.at)}`, canUndo: event.kind !== 'target_observed', interactionContract: event.kind !== 'target_observed' ? adviceInteractionContract('undo', event) : null })),
    targets: targets.map(target => ({ id: target.target, interactionContract: adviceInteractionContract('declaration', target), label: target.target, inputKind: target.kind === 'shade' ? 'percentage' : 'state', input: target.kind === 'shade' ? percentageInput({ fractional: true }) : observedStateInput() })),
  }
  if (Buffer.byteLength(JSON.stringify(data)) > 65536) throw Error('Legacy advice presentation exceeds bound')
  return { data, nextEvaluationAt: Math.min(...transitions), provenance: { reportId: report?.report_id ?? null, evaluatedAt: report?.evaluated_at ?? null, validUntil: report?.valid_until ?? null, automaticActuation: false, humanActionOnly: true } }
}
