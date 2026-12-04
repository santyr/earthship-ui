import { createHash } from 'node:crypto'
import { filterValidHistoryRows, normalizeHistory } from '../../lib/charts/historyPipeline.js'
import { fmt } from '../../lib/openhab/values.js'
import { localDayHistoryRange, solarPvColor } from '../../lib/ui/homeCardState.js'
import { readPowerTerminal } from './powerEvidence.js'
import { parseSourceTimestamp } from '../../lib/openhab/timestamp.js'
import { nextHistoryDay } from './outdoorExtrema.js'
import { prepareSparklineExtent } from './liveHistorySparkline.js'

const PV_INPUT = 'pv.input_power_w'
const IRRADIANCE_ITEM = 'AmbientWeatherWS2902A_SolarRadiation'
export const OVERVIEW_PV_HISTORY = 'MPPT60_PV_Power'
const TREND_POINT_LIMIT = 96

export function prepareOverviewPvTrend(rows, { starttime, endtime }) {
  const bounds = { allowedUnits: ['', 'W'] }
  const start = Date.parse(starttime), end = Date.parse(endtime)
  const valid = normalizeHistory(filterValidHistoryRows(rows, bounds), bounds)
    .filter(point => start <= point.time && point.time <= end)
  if (!valid.length) return null
  // MainUI takes every 60th row starting at the newest. Widen the stride only
  // when needed to fit the display budget without dropping the newest sample.
  const stride = Math.max(60, Math.ceil(valid.length / TREND_POINT_LIMIT))
  const points = []
  for (let index = valid.length - 1; index >= 0; index -= stride) points.push([valid[index].time, valid[index].value])
  points.reverse()
  const chart = { points, xAxis: prepareSparklineExtent(points), curve: true, connectNulls: true }
  return { ...chart, displayId: createHash('sha256').update(JSON.stringify(chart)).digest('hex'),
    title: 'PV input power history from OpenHAB' }
}

export function prepareOverviewSolar(powerEvidence, station, history, nowMs, todayUpdatedAt = null, trendSource = null) {
  const power = readPowerTerminal(powerEvidence, PV_INPUT, nowMs)
  const stationDeadline = Date.parse(station?.validUntil)
  const reading = station?.source?.readings?.[IRRADIANCE_ITEM]
  const radiation = station?.status === 'available' && nowMs < stationDeadline &&
    reading?.fresh === true && reading.receivedAt <= nowMs && nowMs < reading.expiresAt &&
    Number.isFinite(reading.value) ? reading : null
  const radiationDeadline = radiation ? Math.min(radiation.expiresAt, stationDeadline) : null
  const dayUpdate = parseSourceTimestamp(todayUpdatedAt, nowMs)
  const dayStart = Date.parse(localDayHistoryRange(new Date(nowMs)).starttime)
  const dayDeadline = dayUpdate !== null && dayUpdate >= dayStart ? nextHistoryDay(nowMs) : null

  return {
    data: {
      powerLabel: power ? fmt(power.watts, ' W', 0) : 'PV input unavailable',
      powerColor: solarPvColor(power?.watts),
      todayLabel: dayDeadline ? history?.energy?.pvLabel ?? '—' : '—',
      irradianceLabel: radiation ? fmt(radiation.value, ' W/m²', 1) : '—',
      trend: trendSource ? history?.pvTrend ?? null : null,
    },
    provenance: {
      power: power ? { item: 'Power_Evidence_JSON', field: PV_INPUT,
        observedAt: power.observedAt, validUntil: power.validUntil } : null,
      irradiance: radiation ? { item: IRRADIANCE_ITEM, source: 'WeatherStation_Quality_JSON',
        observedAt: radiation.receivedAt, validUntil: radiationDeadline } : null,
      today: dayDeadline ? { item: 'MPPT60_EnergyFromPV_Today', observedAt: dayUpdate, validUntil: dayDeadline } : null,
      trend: trendSource,
    },
    nextEvaluationAt: Math.min(power?.validUntil ?? Infinity, radiationDeadline ?? Infinity, dayDeadline ?? Infinity),
  }
}
