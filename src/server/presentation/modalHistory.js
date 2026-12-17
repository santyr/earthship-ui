import { colors } from '../../lib/ui/tokens.js'
import { socBands } from '../../lib/openhab/values.js'
import { freshCurrentSoc } from '../../lib/battery/currentSoc.js'
import { OUTDOOR, INDOOR } from '../../lib/charts/temperatureForecast.js'
import { HISTORY_PERIOD_PRESETS, isHistoryPeriod } from '../../lib/charts/periods.js'
import { insideHistoryOutage, visibleHistoryOutages } from '../../lib/charts/historyOutages.js'
import { prepareHistoryChart } from './historyChart.js'
import { prepareBitcoinChart } from './bitcoinChart.js'
const ABSOLUTE = 'WeatherStation_PressureAbsoluteV2'
const RELATIVE = 'AmbientWeatherWS2902A_WeatherDataWs2902a_PressureRelative'
const stationRoles = new Map([
  ['AmbientWeatherWS2902A_WH31E_193_Temperature', 'north_wall'],
  [OUTDOOR, 'outdoor'], [INDOOR, 'indoor'], [ABSOLUTE, 'indoor'],
  ['AmbientWeatherWS2902A_WindSpeed', 'outdoor'], ['AmbientWeatherWS2902A_WindGust', 'outdoor'],
  ['AmbientWeatherWS2902A_RainFallDay', 'outdoor'],
])
export function modalStationGaps(item, outages) {
  const role = stationRoles.get(item)
  return role ? outages?.[role] ?? [] : []
}
export function hasModalStationHistory(series) { return series.some(source => stationRoles.has(source.name)) }
export function supportedStationRows(rows, gaps) {
  return gaps.length ? rows.filter(row => !insideHistoryOutage(gaps, typeof row.time === 'number' ? row.time : new Date(row.time).getTime())) : rows
}
const mass = { name: 'AmbientWeatherWS2902A_WH31E_193_Temperature', color: '#c2703d', label: 'North Mass' }
const room = { name: INDOOR, color: '#e6edf3', label: 'Room Air' }
const DEFINITIONS = {
  outdoor: { title: 'Outdoor Temp', series: [{ name: OUTDOOR, color: colors.temperature, label: 'Outdoor', markerUnit: '°' }] },
  indoor: { title: 'Indoor Temp', series: [{ name: INDOOR, color: colors.temperature, label: 'Indoor' }] },
  battery: { title: 'Battery SoC', series: [{ name: 'BMS_SOC', label: 'SoC', markerUnit: '%' }] },
  wind: { title: 'Wind', series: [{ name: 'AmbientWeatherWS2902A_WindSpeed', color: colors.wind, label: 'Speed' }, { name: 'AmbientWeatherWS2902A_WindGust', color: colors.forecast, label: 'Gust' }] },
  rain: { title: 'Rain', series: [{ name: 'AmbientWeatherWS2902A_RainFallDay', color: colors.rain, label: 'Recorded rain/day' }] },
  solar: { title: 'Solar PV', series: [{ name: 'MPPT60_PV_Power', color: colors.solar, label: 'PV Power' }] },
  pressure: { title: 'Station pressure (absolute)', series: [{ name: ABSOLUTE, color: colors.label, label: 'Station pressure (absolute)' }] },
  bitcoin: { title: 'Bitcoin (USD)', presentation: 'candlestick', series: [{ name: 'BTC_USD_Price', color: '#f7931a', label: 'BTC/USD' }] },
  zones: { title: 'Thermal Loop — Zone Temps', periodTitle: true, series: [mass, room, { name: 'Shelly_HT1_Indoor_Temperature', color: '#f59e0b', label: 'South Wall' }, { name: OUTDOOR, color: '#38bdf8', label: 'Outdoor' }] },
  mass: { title: 'Thermal Mass vs Room Air', periodTitle: true, series: [mass, room] },
}
export const MODAL_CHART_IDS = Object.freeze(Object.keys(DEFINITIONS))
export const MODAL_HISTORY_ITEMS = Object.freeze([...new Set([...Object.values(DEFINITIONS).flatMap(value => value.series.map(source => source.name)), RELATIVE])])
// Browser requests select an ID, never source identities or domain policy.
export function modalChartDefinition(id, { items = {}, pressure, nowMs = Date.now() } = {}) {
  if (!Object.hasOwn(DEFINITIONS, id)) throw Error('Unknown registered modal chart')
  const definition = structuredClone(DEFINITIONS[id])
  if (id === 'battery') definition.series[0].color = socBands(freshCurrentSoc(items, nowMs))
  if (id === 'pressure' && pressure?.item === RELATIVE) {
    definition.title = 'Relative pressure (legacy)'
    definition.series[0] = { name: RELATIVE, color: colors.label, label: definition.title }
  }
  definition.series = definition.series.map(source => ({ markers: ['min', 'max'], ...([OUTDOOR, INDOOR].includes(source.name) ? { markerUnit: '°' } : {}), ...source }))
  return definition
}
// Acquisition and selected-forecast custody are supplied by the household owner.
export function prepareModalHistory({ chart, hours, width, nowMs, result, items = {}, pressure, outages, temperature = null, daily = null }) {
  if (!isHistoryPeriod(hours) || !Number.isInteger(width) || width < 1 || width > 2048 || !Number.isSafeInteger(nowMs)) throw Error('Invalid modal chart request')
  const definition = modalChartDefinition(chart, { items, pressure, nowMs })
  if (!result || !Array.isArray(result.pointsPerSeries) || result.pointsPerSeries.length !== definition.series.length || !Array.isArray(result.errors) || result.errors.length > definition.series.length || !['ready', 'empty', 'error', 'partial-error'].includes(result.state)) throw Error('Invalid modal history result')
  let series = definition.series.map(source => {
    const gaps = visibleHistoryOutages(modalStationGaps(source.name, outages))
    return gaps.length ? { ...source, confirmedOutages: gaps } : source
  })
  let points = result.pointsPerSeries.map((rows, index) => supportedStationRows(rows, modalStationGaps(series[index].name, outages)))
  const boundarySample = chart === 'rain' && points[0].length === 1 && points[0][0].time === Date.parse(result.window?.history?.starttime)
  if (boundarySample) series[0] = { ...series[0], showBoundarySample: true }
  let state = result.state === 'ready' && points.every(rows => !rows.length) ? 'empty' : result.state
  const temperatureSeries = series.find(source => [OUTDOOR, INDOOR].includes(source.name))
  if (temperatureSeries && temperature?.points?.length) {
    if (temperature.points.length > 288) throw Error('Temperature overlay point bound exceeded')
    series = [...series, temperature.source]; points = [...points, temperature.points]
    if (state === 'empty') state = 'ready'
  }
  const prepared = definition.presentation === 'candlestick' ? prepareBitcoinChart({ rows: points[0], hours, nowMs })
    : prepareHistoryChart({ series, pointsPerSeries: points, widthPx: width, nowMs, socEvidenceRaw: items.BMS_SOC_Evidence_JSON, grid: { left: 52, right: 24, top: 56, bottom: 40 }, legendTop: 8, legendFontSize: 12 })
  const period = HISTORY_PERIOD_PRESETS.find(value => value.hours === hours).label
  const timedOut = result.errors.filter(row => row.error?.code === 'history-request-timeout').length, unavailable = result.errors.length - timedOut
  const errorsLabel = [timedOut ? `${timedOut} series timed out` : '', unavailable ? `${unavailable} series unavailable` : ''].filter(Boolean).join(', ')
  const statusLabel = { ready: 'History loaded', empty: 'No data', error: 'History unavailable', 'partial-error': errorsLabel }[state]
  let latest = prepared.candleDescription || (definition.presentation === 'candlestick' ? 'Latest candle unavailable' : 'Most recent value unavailable')
  if (definition.presentation !== 'candlestick') for (let i = 0; i < points.length; i++) {
    const point = points[i].at(-1)
    if (!point) continue
    const prefix = boundarySample ? 'State at window start' : 'Most recent'
    latest = `${prefix} ${series[i].label || series[i].name}: ${String(point.state).slice(0, 256)}`; break
  }
  const extrema = prepared.extremaDescription ? `${prepared.extremaDescription} ` : ''
  const data = { ...prepared, state, title: definition.title + (definition.periodTitle ? ` (${period})` : ''),
    dailySummary: temperatureSeries ? Number.isFinite(daily?.high) && Number.isFinite(daily?.low) ? `Today · High ${daily.high.toFixed(1)}° · Low ${daily.low.toFixed(1)}°` : 'Today · High/low unavailable' : '',
    forecastSummary: temperatureSeries ? temperature?.description ?? '' : '', errorsLabel,
    description: `${definition.series.map(source => source.label || source.name).join(', ')}. ${period} selected. ${statusLabel}. ${extrema}${latest}${latest.endsWith('.') ? '' : '.'}` }
  if (Buffer.byteLength(JSON.stringify(data)) > 524288) throw Error('Modal chart byte bound exceeded')
  return data
}
