import { compassPresentation } from '../../lib/ui/compassPresentation.js'
import { zonePresentation } from './zones.js'
import { pressureProduct } from '../../lib/weather/pressureProduct.js'
import { pressurePresentation, harvestedGallons, rainStateColor, rainRateChip, uvIndexColor, indoorTemperatureIconColor, outdoorTemperatureIconColor, windSpeedColor } from '../../lib/ui/homeCardState.js'
import { fmt } from '../../lib/openhab/values.js'
import { createHash } from 'node:crypto'
import { stationPresentation, rainPeriodText } from './stationModel.js'
import { HOUSEHOLD_TIMEZONE } from '../../lib/site.js'
import { mainUiStationConditions } from './mainUiStationConditions.js'
const receptionClock = new Intl.DateTimeFormat('en-US', { timeZone: HOUSEHOLD_TIMEZONE,
  month:'short', day:'numeric',hour:'numeric',minute:'2-digit',second:'2-digit',timeZoneName:'short' })

// Server route producers use this projection, never send the ingestion report
// or internal station history to browsers. Forecast availability belongs to its own source.
export function stationStatusPresentation(raw, { nowMs = Date.now(), forecastAvailable = false, auxiliary = {}, reportPresent = true } = {}) {
  if (typeof reportPresent !== 'boolean' || !reportPresent && raw !== null) throw Error('Invalid station report presence')
  const station = stationPresentation(reportPresent ? { WeatherStation_Quality_JSON: raw } : {}, { nowMs })
  const current = station.current, prefix = 'AmbientWeatherWS2902A_'
  const display = {
    outdoorTemperature: fmt(current[prefix+'WeatherDataWs2902a_Temperature'], '°'),
    apparentTemperature: fmt(current[prefix+'ApparentTemperature'], '°'),
    outdoorHumidity: fmt(current[prefix+'WeatherDataWs2902a_RelativeHumidity'], '%'),
    indoorTemperature: fmt(current[prefix+'IndoorSensor_Temperature'], '°'),
    indoorHumidity: fmt(current[prefix+'IndoorSensor_RelativeHumidity'], '%'),
    uv: fmt(current[prefix+'UVIndex']),
    windSpeed: fmt(current[prefix+'WindSpeed'], '', 0),
    windGust: fmt(current[prefix+'WindGust'], ' mph', 0),
    uvColor: uvIndexColor(current[prefix+'UVIndex']),
    indoorColor: indoorTemperatureIconColor(current[prefix+'IndoorSensor_Temperature']),
    outdoorColor: outdoorTemperatureIconColor(current[prefix+'WeatherDataWs2902a_Temperature']),
  }
  const speed = current[prefix+'WindSpeed'] === null ? null : Math.round(current[prefix+'WindSpeed'])
  const gust = current[prefix+'WindGust'] === null ? null : Math.round(current[prefix+'WindGust'])
  const wind = { compass: compassPresentation(current[prefix+'WindDirection'], speed), accent: windSpeedColor(speed), gustColor: windSpeedColor(gust), gustLabel: gust === null ? '—' : String(gust) }
  const pressure = pressureProduct(station, {})
  const pressureStatus = { ...pressurePresentation(station.pressure.trend), label: station.pressure.trendLabel }
  const mainUi = mainUiStationConditions(station,{ auxiliary, nowMs, pressure, pressureStatus: { direction: station.pressure.trend, label: pressureStatus.label }, compass: wind.compass })
  const day = station.rain.day ?? station.rain.recordedDay, week = station.rain.week ?? station.rain.recordedWeek
  const dayGallons = harvestedGallons(day), weekGallons = harvestedGallons(week)
  const rainDisplay = {
    homeValue: day === null || dayGallons === null ? '—' : `${day.toFixed(2)}″ / ${dayGallons.toLocaleString('en-US')} gal`,
    homeFooter: week === null || weekGallons === null ? 'Week —' : `Week ${week.toFixed(2)}″ / ${weekGallons.toLocaleString('en-US')} gal`,
    color: rainStateColor(day ?? station.rain.partialDay), rateLabel: rainRateChip(station.rain.rate),
    weatherFooter: `event ${station.rain.event === null ? '—' : station.rain.event.toFixed(2)+'″'} · wk ${rainPeriodText(station.rain, 'week')} · mo ${rainPeriodText(station.rain, 'month')}`,
  }
  const reception = station.outdoor.lastReceivedAt
  const lastReceivedLabel = reception ? new Date(reception).toLocaleString('en-US', {
    timeZone: HOUSEHOLD_TIMEZONE, month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit', timeZoneName: 'short',
  }) : null
  const roles = [station.outdoor, station.indoor]
  const feedHealth = {
    label: roles.every(role=>role.status==='fresh') ? 'Fresh'
      : roles.some(role=>role.status!=='unavailable') ? 'Partial' : 'Unavailable',
    outdoor: reception ? `Outdoor · Last received ${receptionClock.format(Date.parse(reception))}` : 'Outdoor · No reception recorded',
    indoor: station.indoor.lastReceivedAt ? `Indoor · Last received ${receptionClock.format(Date.parse(station.indoor.lastReceivedAt))}` : 'Indoor · No reception recorded',
  }
  let generatedAt = null, nextEvaluationAt = null
  if (typeof raw === 'string' && raw.length <= 32768) {
    try {
      const report = JSON.parse(raw)
      const generated = Date.parse(report.generatedAt)
      if (report.schema === 'earthship-station-ingestion/v2' && /(?:Z|[+-]\d{2}:\d{2})$/.test(report.generatedAt) && Number.isFinite(generated) && generated <= nowMs + 5000) {
        generatedAt = report.generatedAt
        const candidates = [generated + 90000, ...Object.values(station.readings).map(reading => reading.expiresAt),
          ...Object.values(report.dailyExtrema ?? {}).map(value => Date.parse(value?.periodValidUntil)),
          ...Object.values(report.rain?.products ?? {}).flatMap(value => [Date.parse(value?.periodValidUntil), Date.parse(value?.end) + 120000])]
        const deadlines = candidates.filter(value => Number.isFinite(value) && value > nowMs)
        if (deadlines.length) nextEvaluationAt = new Date(Math.min(...deadlines)).toISOString()
      }
    } catch { /* model already supplies unavailable presentation */ }
  }
  const zones = zonePresentation(current, auxiliary, nowMs)
  if (zones.nextEvaluationAt && (!nextEvaluationAt || Date.parse(zones.nextEvaluationAt) < Date.parse(nextEvaluationAt))) nextEvaluationAt = zones.nextEvaluationAt
  if (mainUi.skyUntil !== null && (!nextEvaluationAt || mainUi.skyUntil < Date.parse(nextEvaluationAt))) nextEvaluationAt = new Date(mainUi.skyUntil).toISOString()
  const presentation = {
    data: {
      display, wind, mainUiConditions: mainUi.data, feedHealth,
      pressure: { ...pressure, valueLabel: fmt(pressure.value, '', 2), status: pressureStatus },
      rainDisplay,
      station: { mode: station.mode, current: station.current, pressure: station.pressure, rain: station.rain },
      rainLabels: Object.fromEntries(['day', 'week', 'month'].map(period => [period, rainPeriodText(station.rain, period)])),
      status: station.outdoor.status,
      visible: station.outdoor.status !== 'fresh',
      detailsVisible: station.outdoor.status === 'unavailable',
      forecastMessage: forecastAvailable ? 'Forecasts remain available.' : null,
      heading: station.outdoor.status === 'partial' ? 'Some outdoor readings unavailable' : 'Local weather station unavailable',
      reception, lastReceivedLabel,
      message: lastReceivedLabel ? `Last received ${lastReceivedLabel}.` : 'Waiting for a fresh station reading.',
    },
    provenance: { item: 'WeatherStation_Quality_JSON', reportPresent, reportSha256: typeof raw === 'string' && raw.length <= 32768 ? createHash('sha256').update(raw).digest('hex') : null, generatedAt, lastReceivedAt: reception,
      skyEvaluatedAt: mainUi.skyAt, skySourceValidUntil: mainUi.skyUntil, lastIndoorReceivedAt: station.indoor.lastReceivedAt },
    zones, nextEvaluationAt,
  }
  // Private owner context is intentionally omitted by JSON/spread serialization.
  Object.defineProperty(presentation, 'source', { value: { readings: station.readings, outages: station.outages } })
  return presentation
}
