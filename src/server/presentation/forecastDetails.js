import { prepareLegacyPvOutlook } from './pvOutlook.js'
import { fmt } from '../../lib/openhab/values.js'
import { parseForecast10Day, selectForecastWindow, todayPvForecastKwh } from '../../lib/weather/forecastDetail.js'
import { selectSharedWeather, sharedProductionDetails } from '../../lib/household/weather.js'
import { parseWeatherCapabilities } from '../../lib/weather/capabilityForecast.js'
import { parseProductionWeather } from '../../lib/weather/productionForecast.js'
import { parseRainShadow } from '../../lib/weather/rainForecast.js'
import { parseWeatherMarginals } from '../../lib/weather/marginalForecast.js'
import { sharedDailyForecastPresentation } from './sharedDailyForecast.js'
import { legacyDailyForecastPresentation } from './legacyDailyForecast.js'
import { prepareWeatherDetail } from './weatherDetail.js'
import { prepareProductionForecastDetails } from './productionForecastDetails.js'
import { prepareForecastShadowDetails } from './forecastShadowDetails.js'

export const FORECAST_DETAIL_SCOPES = Array.from({ length: 10 }, (_, i) => [`forecast-detail-${i}`, `forecast-verification-${i}`]).flat()

// The caller acquires one core plus four independently confirmed supplements.
// All clients share these bounded projections. Index scopes carry exact dates;
// consumers must reject a scope whose date no longer matches their selection.
export function prepareForecastWithDetails({ core, supplements = {} }, { sharedStateEnabled, nowMs = Date.now() }) {
  const base = sharedStateEnabled ? sharedDailyForecastPresentation(core, { nowMs, includeEmbeddedWeather: true }) : legacyDailyForecastPresentation(core, { nowMs })
  const forecast = sharedStateEnabled ? selectSharedWeather(core, { nowMs }) : parseForecast10Day(core.detailRaw, { nowMs })
  const solarToday = sharedStateEnabled ? null : todayPvForecastKwh(forecast, { nowMs })
  const homeSolarLabel = solarToday === null ? 'PV forecast unavailable' : `of ${fmt(solarToday, '', 1)} predicted`
  const status = {
    status: !base && forecast.status === 'ready' ? 'unavailable' : forecast.status,
    legacyFallbackAllowed: Boolean(base && forecast.legacyFallbackAllowed),
    heading: forecast.provider === 'weathernext3' ? '10-Day Forecast · WeatherNext 3' : '10-Day Forecast',
    showComparison: !sharedStateEnabled && !forecast.productionModel,
  }
  // Publish explicit stale/unavailable labels even when no numerical forecast
  // can be shown. The producer still bounds this response by its acquisition lease.
  if (!base) return {
    data: { days: [], status, homeSolarLabel: 'PV forecast unavailable', energyOutlook: [] }, hourlyData: null,
    scopes: Object.fromEntries(FORECAST_DETAIL_SCOPES.map(scope => [scope, null])),
    validUntil: new Date(nowMs + 30000).toISOString(), nextEvaluationAt: nowMs + 30000,
    provenance: { issuedAt: Number.isFinite(forecast.generatedAtMs) ? new Date(forecast.generatedAtMs).toISOString() : null, stateId: core?.state_id ?? null,
      bundleId: core?.forecast?.bundle_id ?? null, weatherId: core?.forecast?.weather?.weather_id ?? null },
  }
  const capabilities = parseWeatherCapabilities(supplements.capabilities, { nowMs })
  const production = sharedStateEnabled ? sharedProductionDetails(core, { issueSha256: forecast.productionModel?.issueSha256, nowMs }) : parseProductionWeather(supplements.production, { issueSha256: forecast.productionModel?.issueSha256 ?? null, nowMs })
  const rain = parseRainShadow(supplements.rain, { nowMs }), marginal = parseWeatherMarginals(supplements.marginal, { nowMs })
  let shadow = null
  try { shadow = prepareForecastShadowDetails({ rain, marginal, nowMs, timezone: forecast.timezone }) } catch { /* Withdraw only the optional comparison. */ }
  const scopes = { ...base.scopes, ...Object.fromEntries(FORECAST_DETAIL_SCOPES.map(scope => [scope, null])) }
  const days = base.data.days.map((day, index) => {
    if (!day.date) return { ...day, detailScope: null }
    const detailScope = `forecast-detail-${index}`, verificationScope = `forecast-verification-${index}`
    let detail
    try { detail = prepareWeatherDetail({ forecast, date: day.date, label: day.label, capabilities, nowMs, sharedStateEnabled }) }
    catch { return { ...day, detailScope } }
    scopes[detailScope] = { ...detail.data, nativeProvenance: detail.provenance, verificationScope, verificationLabel: forecast.productionModel ? 'Production forecast ranges · experimental' : 'Local forecast comparisons · experimental' }
    const hours = selectForecastWindow(forecast, day.date, { nowMs }).hours
    try {
      const presentation = forecast.productionModel ? prepareProductionForecastDetails({ product: production, hours, timezone: forecast.timezone, sharedStateEnabled }) : shadow
      if (presentation) scopes[verificationScope] = { date: day.date, kind: forecast.productionModel ? 'production' : 'shadow', presentation }
    } catch { /* The main detail and core forecast remain independently usable. */ }
    return { ...day, detailScope }
  })
  let boundary = base.nextEvaluationAt
  const deadline = value => { const at = Date.parse(value); if (Number.isFinite(at) && at > nowMs) boundary = Math.min(boundary, at) }
  for (const view of [capabilities, capabilities.atmosphere, capabilities.atmosphere?.moisture, production, rain, marginal]) deadline(view?.validUntil)
  // Schedule only when displayed source ages can change, rather than running a
  // one-second formatting clock across every hidden modal.
  for (const source of capabilities.atmosphere?.sources ?? []) for (const field of ['initialized_at', 'available_at']) {
    const origin = Date.parse(source[field]), elapsed = nowMs - origin
    const step = elapsed < 3600000 ? 60000 : 3600000
    if (Number.isFinite(origin)) boundary = Math.min(boundary, origin + (Math.floor(Math.max(0, elapsed) / step) + 1) * step)
  }
  for (const row of rain.rows) for (const field of ['initialized_at', 'source_available_at']) {
    const origin = Date.parse(row[field])
    if (Number.isFinite(origin)) boundary = Math.min(boundary, origin + (Math.floor(Math.max(0, nowMs - origin) / 360000 + .5) + .5) * 360000 + 1)
  }
  return { ...base, data: { ...base.data, days, status, homeSolarLabel, energyOutlook: sharedStateEnabled ? [] : prepareLegacyPvOutlook(forecast, { nowMs }) }, scopes, nextEvaluationAt: boundary,
    provenance: { ...base.provenance, supplements: Object.fromEntries(Object.entries({ capabilities, production, rain, marginal }).map(([name, view]) => [name, { status: view.state, reportSha256: view.reportSha256 ?? null, generatedAt: view.generatedAt ?? null, validUntil: view.validUntil ?? null }])) } }
}
