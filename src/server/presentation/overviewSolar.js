import { fmt } from '../../lib/openhab/values.js'
import { localDayHistoryRange, solarPvColor } from '../../lib/ui/homeCardState.js'
import { parseSourceTimestamp } from '../../lib/openhab/timestamp.js'
import { nextHistoryDay } from './outdoorExtrema.js'
import { prepareOverviewTrend } from './overviewTrend.js'

export const PV_INPUT = 'pv.input_power_w'
const IRRADIANCE_ITEM = 'AmbientWeatherWS2902A_SolarRadiation'
export const OVERVIEW_PV_HISTORY = 'MPPT60_PV_Power'
export function prepareOverviewPvTrend(rows, window) {
  return prepareOverviewTrend(rows, window, { allowedUnits: ['', 'W'], title: 'PV input power history from OpenHAB' })
}

// Share Home's validated point for this one evaluation. Reject reuse after expiry.
export function prepareOverviewSolar(pvInput, station, history, nowMs, todayUpdatedAt = null, trendSource = null) {
  const power = pvInput?.observedAt <= nowMs && nowMs < pvInput.validUntil ? pvInput : null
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
      irradianceLabel: radiation ? fmt(radiation.value, ' W/m² (proxy)', 1) : '—',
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
