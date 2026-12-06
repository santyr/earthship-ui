const labels = { actual_critical: 'Critical measured battery reserve', cutoff_risk: 'Cutoff risk', conserve: 'Conserve', plan_ahead: 'Plan ahead', on_track: 'On track', unavailable: 'Outlook unavailable' }
const formatter = new Intl.DateTimeFormat('en-US', { timeZone: 'America/Denver', weekday: 'short', hour: 'numeric', minute: '2-digit', timeZoneName: 'short' })
const at = value => value ? formatter.format(Date.parse(value)) : 'Unknown'
// Input is the canonical selected advisory, never an unvalidated raw report.
export function prepareEnergyOutlook(report) {
  const value = report?.outlook, status = value?.status ?? 'unavailable'
  return { status, label: labels[status] ?? labels.unavailable,
    glyph: status === 'cutoff_risk' || status === 'actual_critical' ? '⚠' : status === 'unavailable' ? '○' : '●',
    minimumLabel: value?.minimum_soc_pct != null ? `Minimum ${value.minimum_soc_pct.toFixed(1)}% · ${at(value.minimum_at)}` : null,
    cutoffLabel: value?.first_cutoff_at ? `First at or below 10% · ${at(value.first_cutoff_at)}` : null }
}
