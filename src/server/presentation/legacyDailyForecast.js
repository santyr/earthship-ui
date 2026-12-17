import { prepareHourlyForecast } from './hourlyForecast.js'
import { createHash } from 'node:crypto'
import { resolve } from 'node:path'
import { homedir } from 'node:os'
import { readObservation } from '../../lib/household/observationServer.js'
import { parseDailyPvPotential } from '../../lib/energy/dailyPvPotential.js'
import { parseForecast10Day, parseLegacyDailyForecast, forecastDaysFromToday, hourlyForecastFromDetail, FORECAST_DETAIL_STALE_MS } from '../../lib/weather/forecastDetail.js'
import { prepareDailyForecastDays, nextDailyForecastEvaluation } from './dailyForecast.js'

export function createLegacyForecastReader({ itemReader, now = Date.now, dailyPvPath = resolve(homedir(), '.local/state/household-intel/daily-pv-potential.json'), read = readObservation }) {
  let pending = null, closed = false
  return {
    read() {
      if (closed) return Promise.reject(Error('Legacy forecast reader closed'))
      if (pending) return pending
      pending = Promise.resolve().then(async () => {
        try {
          const results = await Promise.allSettled([
            itemReader.read('Forecast_10Day_JSON'), itemReader.read('Forecast_Daily_JSON'),
            itemReader.read('Forecast_Hourly_JSON'),
            read(dailyPvPath, now(), parseDailyPvPotential, 32768),
          ])
          if (closed || results[0].status !== 'fulfilled') throw Error('Forecast acquisition unavailable')
          const detail = results[0].value, legacy = results[1].status === 'fulfilled' ? results[1].value : null
          if (typeof detail.state !== 'string' || detail.state.length > 65536 || !Number.isFinite(detail.acquiredAt)) throw Error('Invalid forecast acquisition')
          return { detailRaw: detail.state, legacyRaw: typeof legacy?.state === 'string' && legacy.state.length <= 65536 ? legacy.state : null,
            hourlyRaw: results[2].status === 'fulfilled' && typeof results[2].value?.state === 'string' && results[2].value.state.length <= 65536 ? results[2].value.state : null,
            dailyPvRaw: results[3].status === 'fulfilled' ? results[3].value : null, acquiredAt: detail.acquiredAt }
        } finally { pending = null }
      })
      return pending
    },
    close() { closed = true },
  }
}

export function legacyDailyForecastPresentation(input, { nowMs = Date.now() } = {}) {
  if (!input || input.acquiredAt > nowMs || input.acquiredAt + 30000 <= nowMs) return null
  const detail = parseForecast10Day(input.detailRaw, { nowMs })
  if (detail.status === 'stale' || (detail.status !== 'ready' && !detail.legacyFallbackAllowed)) return null
  const days = detail.days.length ? forecastDaysFromToday(detail, { nowMs }) : parseLegacyDailyForecast(input.legacyRaw)
  const dailyPv = parseDailyPvPotential(input.dailyPvRaw, { nowMs })
  const sourceDeadline = detail.status === 'ready' ? detail.generatedAtMs + FORECAST_DETAIL_STALE_MS + 1 : Infinity
  const deadline = Math.min(input.acquiredAt + 30000, sourceDeadline)
  const hash = raw => typeof raw === 'string' ? createHash('sha256').update(raw).digest('hex') : null
  const hours = detail.status === 'ready' ? hourlyForecastFromDetail(detail, { nowMs }) : legacyHourlyRows(input.hourlyRaw, nowMs)
  let hourlyData
  try { hourlyData = prepareHourlyForecast(hours) } catch { hourlyData = prepareHourlyForecast([]) }
  return {
    hourlyData,
    data: { days: prepareDailyForecastDays(days, { dailyPv }) },
    provenance: { hourlySha256: detail.status === 'ready' ? null : hash(input.hourlyRaw), source: detail.days.length ? 'Forecast_10Day_JSON' : 'Forecast_Daily_JSON', detailSha256: hash(input.detailRaw), legacySha256: detail.days.length ? null : hash(input.legacyRaw),
      issuedAt: Number.isFinite(detail.generatedAtMs) ? new Date(detail.generatedAtMs).toISOString() : null,
      sourceValidUntil: Number.isFinite(sourceDeadline) ? new Date(sourceDeadline).toISOString() : null,
      dailyPvSha256: dailyPv ? hash(input.dailyPvRaw) : null, dailyPvGeneratedAt: dailyPv?.generatedAt ?? null, dailyPvValidUntil: dailyPv?.validUntil ?? null },
    validUntil: new Date(deadline).toISOString(),
    nextEvaluationAt: Math.min(nextDailyForecastEvaluation(days, nowMs), dailyPv ? Date.parse(dailyPv.validUntil) : Infinity, deadline),
  }
}

function legacyHourlyRows(raw, nowMs) {
  try {
    if (typeof raw !== 'string' || raw.length > 65536) return []
    const rows = JSON.parse(raw), currentHour = Math.floor(nowMs / 3600000) * 3600000
    if (!Array.isArray(rows)) return []
    return rows.filter(hour => {
      if (!hour?.at) return true
      const at = Date.parse(hour.at)
      return Number.isFinite(at) && at >= currentHour
    }).slice(0, 14)
  } catch { return [] }
}
