import { climatePreviewFromResult } from '../../lib/household/recommendations.js'
const formatter = new Intl.DateTimeFormat('en-US', { timeZone: 'America/Denver', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit', second: '2-digit' })
const date = value => value && Number.isFinite(Date.parse(value)) ? formatter.format(Date.parse(value)) : 'Not provided'
export function prepareClimateAdvice(result, raw, nowMs) {
  const views = {}; let nextEvaluationAt = Infinity
  for (const scope of ['ventilation', 'shades']) {
    const model = climatePreviewFromResult(result, raw, scope, nowMs)
    const emptyText = scope === 'shades' ? 'Model shade advice unavailable' : 'Model ventilation advice unavailable'
    const rows = model.rows.map(row => {
      const expiry = Date.parse(row.expiresAt)
      if (expiry > nowMs) nextEvaluationAt = Math.min(nextEvaluationAt, expiry)
      return { id: row.id, action: row.action, status: row.status, confidence: row.confidence, reasons: row.reasons, blockers: row.blockers,
        createdLabel: date(row.createdAt), scheduledLabel: row.scheduledAt ? date(row.scheduledAt) : null,
        expiresLabel: date(row.expiresAt), sourceExpiresLabel: date(row.sourceExpiresAt) }
    })
    views[scope] = { state: model.state, rows, emptyText, summary: rows.length ? rows.map(row => `${row.status} · ${row.action}`).join('; ') : emptyText }
  }
  if (Buffer.byteLength(JSON.stringify(views)) > 65536) throw Error('Climate advice presentation bound exceeded')
  return { views, nextEvaluationAt }
}
