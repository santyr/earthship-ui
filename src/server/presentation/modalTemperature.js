import { createHash } from 'node:crypto'
import { temperatureForecastFromResult, OUTDOOR, INDOOR } from '../../lib/charts/temperatureForecast.js'
import { parseForecast10Day, FORECAST_DETAIL_STALE_MS } from '../../lib/weather/forecastDetail.js'
import { parseThermalModelResult } from '../../lib/thermal/modelResult.js'
import { selectSharedWeather } from '../../lib/household/weather.js'
import { sharedThermalForecast } from '../../lib/household/stateViews.js'
import { selectForecastProduct } from '../../lib/household/state.js'

export function prepareModalTemperature(series, { sharedStateEnabled, state, items = {}, nowMs = Date.now() }) {
  const outdoor = series.some(source => source.name === OUTDOOR)
  if (!outdoor && !series.some(source => source.name === INDOOR)) return null
  let result, deadline, provenance
  if (sharedStateEnabled) {
    result = outdoor ? selectSharedWeather(state, { nowMs }) : sharedThermalForecast(state, nowMs)
    const products = outdoor ? [state?.forecast?.weather]
      : ['air_temperature', 'mass_temperature'].map(product => selectForecastProduct(state, { product, nowMs }))
    deadline = Math.min(Date.parse(state?.forecast?.valid_until), ...products.map(product => Date.parse(product?.valid_until)))
    provenance = { source: 'shared_selected_baseline', stateId: state?.state_id ?? null, bundleId: state?.forecast?.bundle_id ?? null,
      productIds: products.map(product => product?.weather_id ?? product?.product_id ?? null), conditional: !outdoor }
  } else {
    const raw = outdoor ? items.Forecast_10Day_JSON : items.Thermal_Model_JSON
    result = outdoor ? parseForecast10Day(raw, { nowMs }) : parseThermalModelResult(raw, nowMs)
    deadline = outdoor ? result.generatedAtMs + FORECAST_DETAIL_STALE_MS + 1 : result.freshUntilMs
    provenance = { source: outdoor ? 'Forecast_10Day_JSON' : 'Thermal_Model_JSON',
      sha256: typeof raw === 'string' && raw.length <= 65536 ? createHash('sha256').update(raw).digest('hex') : null }
  }
  if ((!Number.isFinite(deadline) || deadline <= nowMs) && (outdoor ? result.status : result.state) === 'ready') {
    result = { ...result, ...(outdoor ? { status: 'unavailable' } : { state: 'unavailable' }) }
  }
  const view = temperatureForecastFromResult(series, result, nowMs,
    sharedStateEnabled ? { indoorLabel: 'Indoor forecast · selected baseline · conditional' } : {})
  if (!Number.isFinite(deadline) || deadline <= nowMs) view.points = []
  if (view.points.length > 288) throw Error('Temperature overlay exceeds bound')
  return { ...view, validUntil: view.points.length ? new Date(deadline).toISOString() : null,
    provenance: { ...provenance, issuedAt: Number.isFinite(result.generatedAtMs) ? new Date(result.generatedAtMs).toISOString() : null } }
}
