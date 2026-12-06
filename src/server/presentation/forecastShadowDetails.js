import { forecastAmountText } from '../../lib/weather/presentation.js'

const kinds = { local_calendar_day: 'Calendar day', rolling_24_hours: 'Rolling 24 hours', remaining_day: 'Remaining day' }
const heads = { total_precipitation_1hr: 'Total', imerg_tp_1hr: 'IMERG', experimental_tp_1hr: 'Experimental' }
const families = { empirical: 'Local median', temperature_normal: 'Local mean', nonnegative: 'Local mean' }
const inches = value => typeof value === 'number' && Number.isFinite(value) ? forecastAmountText(value / 25.4) : 'unavailable'
function quantity(value, kind) {
  if (typeof value !== 'number' || !Number.isFinite(value)) return 'unavailable'
  return kind === 'temperature' ? `${(value * 1.8 + 32).toFixed(1)}°F` : kind === 'wind' ? `${(value * 2.2369362921).toFixed(1)} mph` : `${value.toFixed(0)} W/m² proxy`
}

// Validated shadow products stay distinct from issued production forecasts.
export function prepareForecastShadowDetails({ rain, marginal, nowMs = Date.now(), timezone = 'America/Denver' }) {
  if (!Number.isFinite(nowMs) || (rain?.rows?.length ?? 0) > 32 || (marginal?.rows?.length ?? 0) > 96) throw Error('Invalid shadow presentation input')
  const time = at => new Date(at).toLocaleString('en-US', { timeZone: timezone, month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })
  const age = at => `${Math.max(0, (nowMs - Date.parse(at)) / 3600000).toFixed(1)}h`
  const result = {
    intervals: (rain?.state === 'ready' ? rain.rows : []).map(row => {
      const localAmount = row.local.status === 'experimental_prediction' ? inches(row.local.mean_depth_mm) : null
      return {
        id: row.issue_sha256, label: `${kinds[row.interval_kind]} · ${time(row.start)}–${time(row.end)}`,
        target: `${kinds[row.interval_kind]}: ${time(row.start)}–${time(row.end)} (${row.hours} hours)`,
        means: Object.entries(row.raw_means_mm).map(([head, value]) => ({ label: heads[head], value: inches(value) })).filter(row => row.value !== null),
        local: localAmount === null ? null : `Local experimental interval mean: ${localAmount}`,
        source: `Original source initialized ${age(row.initialized_at)} ago; acquired ${age(row.source_available_at)} ago. Original interval means retain their own source and duration.`,
      }
    }),
    marginalReady: marginal?.state === 'ready',
    marginals: (marginal?.state === 'ready' ? ['temperature', 'wind', 'solar_proxy'].map(kind => marginal.rows.find(row => row.kind === kind)).filter(Boolean) : []).map(row => ({
      id: `${row.kind}:${row.target_end}`,
      raw: `${({ temperature: 'Temperature', wind: 'Hourly wind', solar_proxy: 'Hourly solar proxy' })[row.kind]} · ${time(row.target_end)}: raw mean ${quantity(row.raw.mean, row.kind)}.`,
      local: Object.entries(row.local).filter(([, model]) => model).map(([family, model]) => `${families[family]} ${quantity(model.point_estimate, row.kind)}; local p10–p90 ${quantity(model.quantiles[0], row.kind)}–${quantity(model.quantiles[4], row.kind)}.`),
    })),
  }
  if (Buffer.byteLength(JSON.stringify(result)) > 32768) throw Error('Shadow presentation exceeds bound')
  return result
}
