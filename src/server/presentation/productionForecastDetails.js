import { productionWeatherAt } from '../../lib/weather/productionForecast.js'

// Input belongs to the existing validated production/shared selector. Only the
// selected modal's supported hours are exposed; unavailable selection is not a
// request to send the whole production report.
export function prepareProductionForecastDetails({ product, hours = [], timezone = 'America/Denver', sharedStateEnabled = false }) {
  if (!Array.isArray(hours) || hours.length > 12) throw Error('Production detail window exceeds bound')
  if (product?.state !== 'ready' || !hours.length) return { targets: [], sourceLabel: null }
  const allowed = new Set(hours.map(hour => Date.parse(hour.at)))
  const targets = [...new Set(product.rows.filter(row => allowed.has(Date.parse(row.target_end))).map(row => row.target_end))]
  if (targets.length > 12) throw Error('Production detail targets exceed bound')
  const time = at => new Date(at).toLocaleString('en-US', { timeZone: timezone, month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })
  const quantity = (value, kind) => typeof value === 'number' && Number.isFinite(value) ? kind === 'temperature' ? `${(value * 1.8 + 32).toFixed(1)}°F` : `${(value * 2.2369362921).toFixed(1)} mph` : 'unavailable'
  const data = {
    targets: targets.map(at => ({ at, label: time(at), rows: ['temperature', 'wind'].map(kind => {
      const row = productionWeatherAt(product, at, kind)
      if (!row) return { paragraphs: ['Hourly wind estimate unavailable for this interval; the main forecast retains native instantaneous wind.'], source: null }
      const paragraphs = [`${row.kind === 'temperature' ? 'Native temperature point mean' : 'Native boundary-mean hourly approximation'}: ${quantity(row.raw.mean, row.kind)}.`]
      if (row.kind === 'temperature' && row.raw.p10 !== null && row.raw.p90 !== null) paragraphs.push(`Native p10–p90: ${quantity(row.raw.p10, row.kind)}–${quantity(row.raw.p90, row.kind)}.`)
      let source = null
      if (row.local) {
        const model = product.models[row.local.model_sha256]
        paragraphs.push(`${row.kind === 'temperature' ? `Local temperature ${row.local.point_estimate_kind === 'model_median' ? 'median' : 'mean'}` : 'Local station hourly wind mean'}: ${quantity(row.local.point_estimate, row.kind)}.`)
        paragraphs.push(`Local p10–p90: ${quantity(row.local.quantiles[0], row.kind)}–${quantity(row.local.quantiles[4], row.kind)}.`)
        source = { title: `Model ${row.local.model_sha256}; procedure ${model.procedure_sha256}`, text: `Fitted ${time(model.actual_completed_at)}; training used ${model.support.targets} targets over ${model.support.local_dates} local target dates.` }
      } else paragraphs.push(`Raw fallback: ${row.reason.replaceAll('_', ' ')}.`)
      return { paragraphs, source }
    }) })),
    sourceLabel: sharedStateEnabled ? `Forecast origin ${time(product.generatedAt)}. Values and ranges come from the selected shared forecast.` : `Issued ${time(product.publishedAt)}. These values match the original confirmed production forecast.`,
  }
  if (Buffer.byteLength(JSON.stringify(data)) > 32768) throw Error('Production detail presentation exceeds bound')
  return data
}
