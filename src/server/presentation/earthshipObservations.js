import { num, fmt } from '../../lib/openhab/values.js'
import { colors } from '../../lib/ui/tokens.js'
import { parseSourceTimestamp } from '../../lib/openhab/timestamp.js'
import { ESSENTIAL_STALE_THRESHOLD_MS } from '../../lib/alerts/staleness.js'
import { HOUSEHOLD_TIMEZONE } from '../../lib/site.js'
export const THERMAL_EXTREMA_ITEMS = [
  'OutdoorTemp_24h_High', 'OutdoorTemp_24h_Low', 'IndoorTemp_24h_High', 'IndoorTemp_24h_Low',
]
const zones = [
  { label: 'North Wall', temperature: 'AmbientWeatherWS2902A_WH31E_193_Temperature', humidity: 'AmbientWeatherWS2902A_WH31E_193_RelativeHumidity' },
  { label: 'Room Air', temperature: 'AmbientWeatherWS2902A_IndoorSensor_Temperature', humidity: 'AmbientWeatherWS2902A_IndoorSensor_RelativeHumidity' },
  { label: 'South Glazing', temperature: 'Shelly_HT1_Indoor_Temperature', humidity: 'Shelly_HT1_Atmospheric_Humidity' },
]
export const ZONE_OBSERVATION_ITEMS = zones.flatMap(({ temperature, humidity }) => [temperature, humidity])
export const EARTHSHIP_OBSERVATION_ITEMS = [
  ...zones.map(zone => zone.temperature), 'AmbientWeatherWS2902A_WeatherDataWs2902a_Temperature',
  ...THERMAL_EXTREMA_ITEMS, ...zones.map(zone => zone.humidity),
]
const delta = (a, b) => a === null || b === null ? null : a - b
const scalar = /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?\s*(°F|%)?$/i
const reportClock = new Intl.DateTimeFormat('en-US', { timeZone: HOUSEHOLD_TIMEZONE, month: 'short', day: 'numeric',
  hour: 'numeric', minute: '2-digit', second: '2-digit', timeZoneName: 'short' })

function observationReadings(items, itemUpdates, station, nowMs) {
  const stationDeadline = Date.parse(station?.validUntil)
  const stationAvailable = station?.status === 'available' && stationDeadline > nowMs
  const legacy = stationAvailable && station.data?.station?.mode === 'legacy' && station.provenance?.reportPresent === false
  const sources = {}, deadlines = []
  function reading(name, unit, digits) {
    let value = null, sourceAt = null, authority = null
    if (name.startsWith('AmbientWeather') && !legacy) {
      const observed = stationAvailable ? station.source?.readings?.[name] : null
      const receivedAt = parseSourceTimestamp(observed?.receivedAt, nowMs)
      if (observed?.fresh && Number.isFinite(observed.value) && receivedAt !== null && observed.expiresAt > nowMs) {
        value = observed.value; sourceAt = receivedAt; authority = 'station-reception'
        deadlines.push(Math.min(stationDeadline, observed.expiresAt))
      }
    } else {
      const state = String(items[name] ?? '').trim(), found = scalar.exec(state)
      const at = parseSourceTimestamp(itemUpdates[name], nowMs)
      const expiry = name.startsWith('AmbientWeather') && at !== null ? at + ESSENTIAL_STALE_THRESHOLD_MS + 1 : Infinity
      if (found && (!found[1] || found[1].toUpperCase() === unit.toUpperCase()) && at !== null && expiry > nowMs) {
        value = num(state); sourceAt = at; authority = 'openhab-item-update'
        deadlines.push(expiry)
      }
    }
    if (unit === '%' && value !== null && (value < 0 || value > 100)) value = null
    sources[name] = { sourceAt, authority, available: value !== null }
    return { value, label: value === null ? 'Unavailable' : `${value.toFixed(digits)} ${unit}`,
      detail: value === null ? null : `Last reported ${reportClock.format(sourceAt)}` }
  }
  const measurements = zones.map(({ label, temperature, humidity }) => ({ label,
    temperature: reading(temperature, '°F', 1), humidity: reading(humidity, '%', 0) }))
  function comparison(title, reference, sample, warmColor, coolLimit) {
    const difference = delta(sample.value, reference.value)
    if (difference === null) return { title, label: 'Unavailable', detail: 'Waiting for both observations', color: 'gray' }
    return {
      title, label: `${difference >= 0 ? '+' : '−'}${Math.round(Math.abs(difference) * 10) / 10} °F`,
      detail: difference > 1 ? 'Warmer than room air' : difference < -1 ? 'Cooler than room air' : 'Within 1 °F of room air',
      color: difference > 1 ? warmColor : difference < coolLimit ? 'lightblue' : 'gray',
    }
  }
  const [wall, room, glazing] = measurements
  return { data: {
    zones: measurements.map(({label, temperature, humidity}) => ({label,
      temperatureLabel:temperature.label, temperatureTime:temperature.detail, humidityLabel:humidity.label, humidityTime:humidity.detail})),
    mass: comparison('Thermal Mass', room.temperature, wall.temperature, 'orange', -1),
    glazing: comparison('South Glazing Zone', room.temperature, glazing.temperature, 'yellow', -3),
  }, sources, nextEvaluationAt: Math.min(...deadlines) }
}
// Moved from ThermalLoop and Earthship; preserve their existing thresholds,
// sign conventions and distinct text-versus-color rounding behavior.
function arrowInfo(delta, positiveColor = '#f59e0b', negativeColor = '#3b82f6') {
  if (delta === null || Math.abs(delta) < 0.3) return { dir: 0, mag: 0, color: '#374151', marker: null }
  const dir = delta > 0 ? 1 : -1, mag = Math.max(0.15, Math.min(1, Math.abs(delta) / 12))
  const color = dir === 1 ? positiveColor : negativeColor
  return { dir, mag, color, marker: color === '#f59e0b' ? 'url(#tl-head-amber)' : 'url(#tl-head-blue)' }
}
const extremaCadenceMs = 15 * 60000
export function thermalExtremaEvidence(lastUpdates, nowMs) {
  const updates = THERMAL_EXTREMA_ITEMS.map(name => parseSourceTimestamp(lastUpdates[name], nowMs))
  const complete = updates.every(at => at !== null)
  const first = complete ? Math.min(...updates) : null, last = complete ? Math.max(...updates) : null
  // The extents are published as two sequential pairs by the OpenHAB
  // quarter-hour persistence rule. Item reads must not mix adjacent cycles.
  const validUntil = complete && Math.floor(first / extremaCadenceMs) === Math.floor(last / extremaCadenceMs)
    && nowMs < first + 2 * extremaCadenceMs ? first + 2 * extremaCadenceMs : null
  return { validUntil, itemUpdates: Object.fromEntries(THERMAL_EXTREMA_ITEMS.map((name, i) => [name, updates[i]])) }
}

export function prepareEarthshipObservations(items, { includeMainUiBuffer = false, mainUi = null } = {}) {
  const mass = num(items.AmbientWeatherWS2902A_WH31E_193_Temperature), room = num(items.AmbientWeatherWS2902A_IndoorSensor_Temperature)
  const wall = num(items.Shelly_HT1_Indoor_Temperature), outdoor = num(items.AmbientWeatherWS2902A_WeatherDataWs2902a_Temperature)
  const massDelta = delta(mass, room)
  let deltaLabel = '—'
  if (massDelta !== null) {
    const rounded = Math.round(massDelta * 10) / 10
    deltaLabel = Math.abs(rounded) < 0.3 ? 'equilibrium' : rounded > 0 ? `+${Math.abs(rounded).toFixed(1)}°F, discharging into room` : `−${Math.abs(rounded).toFixed(1)}°F, absorbing`
  }
  const massColor = massDelta === null ? colors.label : massDelta > 0.3 ? '#f59e0b' : massDelta < -0.3 ? '#3b82f6' : colors.label
  const values = THERMAL_EXTREMA_ITEMS.map(name => num(items[name]))
  const [oHi, oLo, iHi, iLo] = values
  let buffer = { text: '—', color: colors.label }
  let mainUiBuffer = null
  let weatherExtrema = null
  if (values.every(value => value !== null)) {
    const indoorSwing = iHi - iLo, outdoorSwing = oHi - oLo
    const ratio = indoorSwing >= 0.5 ? outdoorSwing / indoorSwing : null
    if (indoorSwing < 0.5) buffer = { text: '≥20×', color: '#22c55e' }
    else buffer = { text: `${ratio.toFixed(1)}×`, color: ratio >= 8 ? '#22c55e' : ratio >= 4 ? '#eab308' : '#f97316' }
    if (includeMainUiBuffer && indoorSwing >= 0 && outdoorSwing >= 0
        && THERMAL_EXTREMA_ITEMS.every(name => /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?(?:\s*°F)?$/i.test(String(items[name]).trim()))) {
      const lowSwing = indoorSwing <= 0.5
      mainUiBuffer = {
        label: lowSwing ? '≥ 20×' : `${Math.round(ratio * 10) / 10}×`,
        detail: `Outside swung ${Math.round(outdoorSwing * 10) / 10}° · inside ${Math.round(indoorSwing * 10) / 10}°`,
        color: lowSwing || ratio >= 8 ? 'green' : ratio >= 4 ? 'yellow' : 'orange',
      }
      const displayExtrema = fahrenheit => `${Number(fahrenheit.toFixed(2))} °F`
      weatherExtrema = {
        outdoor: `Outdoor H ${displayExtrema(oHi)} / L ${displayExtrema(oLo)}`,
        indoor: `Indoor H ${displayExtrema(iHi)} / L ${displayExtrema(iLo)}`,
      }
    }
  }
  return {
    mass: { temperatureLabel: fmt(mass, '°'), deltaLabel, color: massColor }, buffer,
    ...(includeMainUiBuffer ? { mainUiBuffer, weatherExtrema } : {}),
    ...(mainUi ? { mainUiReadings: observationReadings(items, mainUi.itemUpdates, mainUi.station, mainUi.nowMs) } : {}),
    loop: { massLabel: mass === null ? '—' : `${Math.round(mass)}°`, roomLabel: room === null ? '—' : `${Math.round(room)}°`,
      wallLabel: wall === null ? '—' : `${Math.round(wall)}°`, outdoorLabel: outdoor === null ? '—' : `${Math.round(outdoor)}°`,
      arrows: [arrowInfo(massDelta), arrowInfo(delta(wall, room)), arrowInfo(delta(wall, outdoor), '#3b82f6', '#f59e0b')] },
    humidity: [['North Mass', 'AmbientWeatherWS2902A_WH31E_193_RelativeHumidity'], ['Room Air', 'AmbientWeatherWS2902A_IndoorSensor_RelativeHumidity'], ['South Wall', 'Shelly_HT1_Atmospheric_Humidity']]
      .map(([label, item]) => ({ label, valueLabel: fmt(items[item], '%') })),
  }
}
