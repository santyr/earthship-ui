import { createHash } from 'node:crypto'
import { temperatureForecastFromResult, OUTDOOR, INDOOR } from '../../lib/charts/temperatureForecast.js'
import { parseForecast10Day, FORECAST_DETAIL_STALE_MS } from '../../lib/weather/forecastDetail.js'
import { parseThermalModelResult } from '../../lib/thermal/modelResult.js'
import { selectSharedWeather } from '../../lib/household/weather.js'
import { sharedThermalForecast } from '../../lib/household/stateViews.js'
import { selectForecastProduct } from '../../lib/household/state.js'

export function prepareModalTemperature(series, { sharedStateEnabled, state, overlay, items = {}, nowMs = Date.now() }) {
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
  if (sharedStateEnabled && !outdoor && !view.points.length && overlay) {
    const historical = overlay.read(state, nowMs)
    if (historical) return historical
  }
  if (view.points.length > 288) throw Error('Temperature overlay exceeds bound')
  return { ...view, validUntil: view.points.length ? new Date(deadline).toISOString() : null,
    provenance: { ...provenance, issuedAt: Number.isFinite(result.generatedAtMs) ? new Date(result.generatedAtMs).toISOString() : null } }
}

// One server-owned curve per presentation owner. Display a previous forecast
// only while the existing thermal card archive agrees on its exact issue.
export function createIndoorOverlay(lastWeather) {
  let saved = null, closed = false
  function restore() {
    const record = lastWeather.readIndoor?.()
    if (!record) return null
    const p = lastWeather.read('thermal-model')?.provenance
    if (!p) return null
    const generatedAtMs = Date.parse(record.issuedAt)
    const trajectory = record.points.map(({ time, state }) => ({ atMs: time, hallwayF: state }))
    const { source } = temperatureForecastFromResult([{ name: INDOOR }], { state: 'ready', generatedAtMs, trajectory }, generatedAtMs,
      { indoorLabel: 'Indoor forecast · selected baseline · conditional' })
    return { source, points: record.points, origin: p.issuedAt, validUntil: p.sourceValidUntil,
      provenance: { source: p.source, stateId: p.stateId, bundleId: p.bundleId,
        productIds: p.productIds, conditional: true, issuedAt: record.issuedAt } }
  }
  return {
    remember(state, model, nowMs) {
      const p = model?.provenance
      if (closed || !p?.bundleId || model.data?.card?.state !== 'ready' || !model.data.card.actionWithheld
        || saved?.provenance.bundleId === p.bundleId || !(Date.parse(p.sourceValidUntil) > nowMs)) return
      if (saved && Date.parse(saved.origin) >= Date.parse(p.issuedAt)) return
      const curve = prepareModalTemperature([{ name: INDOOR }], { sharedStateEnabled: true, state, nowMs })
      if (curve.points.length !== 24 || curve.provenance.bundleId !== p.bundleId
        || curve.validUntil !== p.sourceValidUntil || p.issuedAt !== state.forecast.origin) return
      lastWeather.stageIndoor?.(p, curve)
      saved = { ...curve, origin: p.issuedAt }
    },
    read(state, nowMs) {
      if (closed) return null
      saved ??= restore()
      const forecast = state?.forecast
      const status = forecast?.component_status?.thermal
      if (!saved || status?.available !== false || !['selected_thermal_inputs_unavailable',
        'selected_thermal_numerical_preparation_unavailable'].includes(status.reason)
        || !(Date.parse(forecast.origin) > Date.parse(saved.origin) && Date.parse(forecast.available_at) <= nowMs
          && nowMs < Date.parse(forecast.valid_until))
        || ['air_temperature','mass_temperature'].some(key => state.applicability?.products?.[key]?.available === false)) return null
      const prior = lastWeather.read('thermal-model')
      if (!prior?.historical || prior.provenance.bundleId !== saved.provenance.bundleId
        || prior.provenance.sourceValidUntil !== saved.validUntil || prior.provenance.issuedAt !== saved.origin) return null
      const points = saved.points.filter(point => point.time > nowMs)
      if (!points.length) return null
      const label = 'Indoor · ' + prior.data.lastForecastLabel + ' · conditional'
      return {
        source: { ...saved.source, label, forecastLabel: label }, points,
        description: label + ' · ' + prior.data.lastForecastTitle,
        validUntil: null,
        provenance: { ...saved.provenance, historical: true, origin: saved.origin, sourceValidUntil: saved.validUntil },
      }
    },
    clear() { closed = true; saved = null },
  }
}
