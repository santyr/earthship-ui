import { createHash } from 'node:crypto'
import { prepareAtmosphericContext } from './atmosphericContext.js'
import { FORECAST_DETAIL_HOURS, selectForecastWindow, forecastHourLabels } from '../../lib/weather/forecastDetail.js'
import { forecastCondition, forecastDisplayDay, forecastWind, forecastPrecipitation, forecastAmountText } from '../../lib/weather/presentation.js'
import { temperatureCapabilityAt } from '../../lib/weather/capabilityForecast.js'
import { prepareWeatherDetailChart } from './weatherDetailChart.js'

const metric = (value, suffix = '') => typeof value === 'number' && Number.isFinite(value) ? `${Math.round(value)}${suffix}` : 'unavailable'

// One selected day, no raw reports or unbounded history. Diagnostic subpanels
// will be separate prepared projections; this owns the modal summary/hour/chart.
export function prepareWeatherDetail({ forecast, date, label = 'Selected day', capabilities = null, nowMs = Date.now(), sharedStateEnabled = false }) {
  if (typeof label !== 'string' || label.length > 64 || typeof sharedStateEnabled !== 'boolean' || !Number.isFinite(nowMs)) throw Error('Invalid weather detail selection')
  const rawDay = forecast?.days?.find(day => day.date === date)
  const day = rawDay ? forecastDisplayDay(rawDay, { nowMs, timezone: forecast.timezone }) : null
  const condition = forecastCondition({ ...day?.summary, isDay: true, hours: day?.hours ?? [] })
  const wind = forecastWind(day?.hours ?? []), rain = forecastPrecipitation(day?.summary ?? {})
  const window = day ? selectForecastWindow(forecast, day.date, { nowMs }) : { hours: [], slots: [], missingHours: FORECAST_DETAIL_HOURS }
  const labels = forecastHourLabels(window.slots)
  const native = window.slots.map(hour => hour.missing ? null : temperatureCapabilityAt(capabilities, hour.at))
  const sources = [...new Map(native.filter(Boolean).map(value => [value.source.snapshot_sha256, value.source])).values()]
  const summaryText = day ? [condition.label,
    `high ${metric(day.summary.highF, ' degrees')}`, `low ${metric(day.summary.lowF, ' degrees')}`,
    ...(wind ? [wind.text] : []), ...(rain.visible ? [`precipitation ${rain.text}`] : []),
    ...(rain.visible && day.summary.precipitationScope === 'remaining' ? ['precipitation covers remaining complete hours'] : []),
    ...(day.summary.temperatureScope === 'remaining' ? ['temperature range covers remaining hours'] : []),
    ...(sharedStateEnabled || day.summary.pvKwh === null ? [] : [`modeled PV ${metric(day.summary.pvKwh, ' kilowatt-hours')}`]),
  ].join(', ') : 'Hourly detail unavailable'
  const data = {
    date: day?.date ?? null, title: `${label || 'Selected day'} Forecast`,
    description: `${label || 'Selected day'} forecast. ${summaryText}. ` + (day ? `${window.hours.length} of ${FORECAST_DETAIL_HOURS} hourly periods shown.` : 'No hourly forecast periods are available.'),
    summary: day ? { condition, wind, rain,
      temperatureLabel: `${metric(day.summary.highF, '°')} / ${metric(day.summary.lowF, '°')}${day.summary.temperatureScope === 'remaining' ? ' · remaining hours' : ''}`,
      precipitationNote: day.summary.precipitationScope === 'remaining' ? ' · remaining full hours' : null,
      precipitationTitle: day.summary.precipitationScope === 'remaining' ? `From ${day.summary.precipitationFromAt} through ${day.summary.precipitationThroughAt}` : null,
      pvLabel: !sharedStateEnabled && day.summary.pvKwh !== null ? `PV ${metric(day.summary.pvKwh, ' kWh')}` : null,
    } : null,
    warnings: [forecast?.status === 'stale' ? 'Forecast data may be stale' : '', day && window.missingHours > 0 ? `${window.hours.length} of ${FORECAST_DETAIL_HOURS} hours available` : ''].filter(Boolean),
    rawFallbackLabel: forecast?.productionModel?.status === 'RAW_FALLBACK' ? 'Production forecast · raw fallback' : null,
    nativeRangeLabel: sources.length && !native.some(value => value?.rangeStatus === 'available') ? 'WeatherNext raw mean; percentile range unavailable' : null,
    hours: window.slots.map((hour, index) => {
      const condition = forecastCondition(hour), range = native[index]
      return { at: hour.at, missing: hour.missing === true, label: labels[index], ariaLabel: `${labels[index]}, ${hour.missing ? 'Forecast unavailable' : condition.label}`, condition,
        temperatureLabel: metric(hour.tempF, '°'),
        rangeLabel: range ? range.rangeStatus === 'available' ? `${metric(range.p10F, '°')}–${metric(range.p90F, '°')}` : 'Raw range unavailable' : null,
        medianLabel: range && range.p50F !== null ? `Raw median: ${metric(range.p50F, '°')}` : null,
        precipitationLabel: hour.precipPct > 0 ? metric(hour.precipPct, '%') : null,
        cloudLabel: hour.cloudPct !== null ? metric(hour.cloudPct, '% cloud') : null,
        rainLabel: forecastAmountText(hour.precipIn), radiationLabel: metric(hour.radiationWm2, ' W/m²'), windLabel: metric(hour.windMph, ' mph'),
        windTitle: hour.windStatistic === 'local_hour_mean' ? `Local station hourly mean; native instantaneous wind ${metric(hour.nativeWindMph, ' mph')}` : hour.windStatistic === 'native_instantaneous' ? 'Native instantaneous wind; local hourly mean unavailable' : null,
      }
    }),
    atmosphere: prepareAtmosphericContext({ product: capabilities, hours: window.hours, nowMs, timezone: forecast?.timezone ?? 'America/Denver' }),
    chart: window.hours.length ? prepareWeatherDetailChart({ hours: window.slots, capabilities }) : null,
  }
  data.chartId = data.chart ? createHash('sha256').update(JSON.stringify(data.chart)).digest('hex') : null
  if (Buffer.byteLength(JSON.stringify(data)) > 122880) throw Error('Weather detail presentation exceeds bound')
  return { data, provenance: { nativeSources: sources, capabilityReportSha256: capabilities?.reportSha256 ?? null, capabilityGeneratedAt: capabilities?.generatedAt ?? null, capabilityValidUntil: capabilities?.validUntil ?? null } }
}
