import { dailyPvForDate } from '../../lib/energy/dailyPvPotential.js'
import { forecastCondition, forecastWind, forecastPrecipitation } from '../../lib/weather/presentation.js'

// Input is validated by existing forecast/PV owners. Only bounded display fields
// and explicit day-selection identifiers leave the server, never hourly reports.
export function prepareDailyForecastDays(days, { dailyPv = null, showPv = true } = {}) {
  if (!Array.isArray(days) || days.length > 16) throw Error('Daily forecast bound exceeded')
  const value = (raw, suffix = '') => (
    typeof raw === 'number' && Number.isFinite(raw) ? `${Math.round(raw)}${suffix}` : '—'
  );

  function pvTitle(pv) {
    if (dailyPv?.schema === 'earthship-daily-pv-potential/v5') return `Selected interval array DC potential before battery acceptance and demand limits; ${pv.scope === 'remaining' ? 'remaining day' : 'full day'}, ${pv.fromAt} through ${pv.throughAt}. Bundle ${dailyPv.bundleId}.`;
    if (dailyPv?.schema === 'earthship-daily-pv-potential/v4') {
      const adjusted = ['native_components_only', 'mixed_native_and_raw_fallback'].includes(pv.calibrationScope);
      return 'Experimental native solar components; ' + (adjusted ? 'electrical adjustment on native segments only; raw fallback segments unchanged. ' : 'raw component or total-only fallback. ')
        + 'Provisional array DC potential before battery acceptance and demand limits; ' + pv.fromAt + ' through ' + pv.throughAt + '.';
    }
    return `${pv.calibrationScope && pv.calibrationScope !== 'none' ? dailyPv?.schema === 'earthship-daily-pv-potential/v3' ? 'Provisional, empirically adjusted in supported solar positions; ' : 'Provisional, empirically adjusted over the next 24 hours; ' : 'Provisional ' }array DC potential before battery acceptance and demand limits; ${pv.fromAt} through ${pv.throughAt}.`;
  }

  return days.map(day => {
    const condition = forecastCondition({ ...day.summary, isDay: true, hours: day.hours ?? [] })
    const wind = forecastWind(day.hours), rain = forecastPrecipitation(day.summary)
    const pv = showPv ? dailyPvForDate(dailyPv, day.date) : null
    const ariaLabel = [day.label,
      ...(pv ? [`PV potential ${pv.potentialKwh.toFixed(1)} kilowatt hours`] : []),
      condition.label, day.summary.temperatureScope === 'remaining' ? 'remaining hours' : 'full day',
      `high ${value(day.summary.highF, ' degrees')}`, `low ${value(day.summary.lowF, ' degrees')}`,
      ...(wind ? [wind.text] : []), ...(rain.visible ? [`precipitation ${rain.text}`] : []),
      ...(rain.visible && day.summary.precipitationScope === 'remaining' ? ['precipitation covers remaining complete hours'] : []),
    ].join(', ')
    return {
      date: day.date ?? null, label: day.label, condition, wind, rain, ariaLabel,
      highLabel: value(day.summary.highF, '°'), lowLabel: value(day.summary.lowF, '°'),
      temperatureLabel: `${value(day.summary.highF, '°')} / ${value(day.summary.lowF, '°')}`,
      temperatureNote: day.summary.temperatureScope === 'remaining' ? 'remaining' : null,
      precipitationNote: rain.visible && day.summary.precipitationScope === 'remaining' ? 'remaining' : null,
      precipitationTitle: rain.visible && day.summary.precipitationScope === 'remaining' ? `Rain forecast from ${day.summary.precipitationFromAt} through ${day.summary.precipitationThroughAt}` : null,
      pvLabel: pv ? `PV ${pv.potentialKwh.toFixed(1)} kWh` : showPv && day.summary.pvKwh !== null ? `PV ${value(day.summary.pvKwh, ' kWh')}` : null,
      pvTitle: pv ? pvTitle(pv) : null,
    }
  })
}

// Local day labels change on hour boundaries in the household timezone. Point
// extrema include a point at exactly now and change one millisecond afterward.
export function nextDailyForecastEvaluation(days, nowMs) {
  const nextHour = (Math.floor(nowMs / 3600000) + 1) * 3600000
  return days.flatMap(day => day.hours ?? []).reduce((next, hour) => {
    const at = hour.atMs ?? Date.parse(hour.at)
    return Number.isFinite(at) && at + 1 > nowMs ? Math.min(next, at + 1) : next
  }, nextHour)
}
