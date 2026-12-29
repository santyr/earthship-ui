import { forecastLineage } from './forecastLineage.js'
import { prepareHourlyForecast } from './hourlyForecast.js'
import { selectSharedWeather } from '../../lib/household/weather.js'
import { hourlyForecastFromDetail } from '../../lib/weather/forecastDetail.js'
import { sharedWeatherSummary } from '../../lib/household/sharedWeatherSummary.js'
import { prepareDailyForecastDays, nextDailyForecastEvaluation } from './dailyForecast.js'
import { prepareEmbeddedWeather } from './sharedEmbeddings.js'

// Reuse the validated shared-weather owner: raw JSON and expired selections can
// never become a fallback forecast. Daily cards deliberately omit PV in shared
// mode, matching the existing Home and Weather contract.
export function sharedDailyForecastPresentation(state, { nowMs = Date.now(), includeEmbeddedWeather = false } = {}) {
  const view = sharedWeatherSummary(state, nowMs)
  const deadline = Math.min(Date.parse(view.validUntil), Date.parse(state?.forecast?.valid_until))
  if (view.reason || !Number.isFinite(deadline) || deadline <= nowMs) return null
  const result = {
    hourlyData: prepareHourlyForecast(hourlyForecastFromDetail(selectSharedWeather(state, { nowMs }), { nowMs })),
    data: { days: prepareDailyForecastDays(view.days, { showPv: false }) },
    provenance: { ...forecastLineage(state.forecast, [], { includeWeather: true }), stateId: view.stateId, bundleId: view.bundleId, weatherId: view.weatherId, issuedAt: view.issuedAt, sourceValidUntil: view.validUntil },
    validUntil: new Date(deadline).toISOString(),
    nextEvaluationAt: Math.min(nextDailyForecastEvaluation(view.days, nowMs), deadline),
  }
  if (includeEmbeddedWeather) {
    try {
      result.scopes = { 'shared-weather': { weather: prepareEmbeddedWeather(view) } }
    } catch { /* An oversized embed leaves ordinary weather available. */ }
  }
  return result
}
