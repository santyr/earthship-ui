import { pvForecastDaysFromToday } from '../../lib/weather/forecastDetail.js'

// Preserve the legacy seven-day bar normalization, including minimum-height
// zero bars when at least one PV value is known and gaps for unknown amounts.
export function prepareLegacyPvOutlook(forecast, { nowMs = Date.now() } = {}) {
  const days = pvForecastDaysFromToday(forecast, { nowMs }).map((day, index) => ({
    label: index === 0 ? 'Today' : index === 1 ? 'Tomorrow' : day.label, pv: day.summary.pvKwh,
  }))
  if (!days.some(day => day.pv !== null)) return []
  const max = Math.max(1, ...days.map(day => day.pv ?? 0))
  return days.map(day => ({ label: day.label, valueLabel: day.pv === null ? '—' : day.pv.toFixed(1),
    pct: day.pv === null ? 0 : Math.max(2, day.pv / max * 100) }))
}
