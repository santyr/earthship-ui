import { getSeriesPolicy } from '../../lib/charts/seriesPolicy.js'
import { HOUSEHOLD_TIMEZONE } from '../../lib/site.js'
import { prepareOverviewTrend } from './overviewTrend.js'

const sources = Object.freeze({
  BMS_SOC: { title: 'State of Charge' },
  DCData_Voltage: { title: 'Bank Voltage', units: ['', 'V'] },
  DCData_Current: { title: 'Battery Current', units: ['', 'A'] },
  BMS_Temperature: { title: 'Battery Temperature', units: ['', '°F', '°C'] },
  BMS_Capacity_Remaining_Ah: { title: 'Remaining Capacity', units: ['', 'Ah'] },
  MPPT60_PV_Power: { title: 'PV Power' },
  MPPT60_DC_OutputPower: { title: 'MPPT Output', units: ['', 'W', 'kW'] },
  ConextGateway_ACPowerValue: { title: 'AC Load', units: ['', 'W', 'kW'] },
})

export const SOLAR_DIAGNOSTIC_TREND_ITEMS = Object.freeze(Object.keys(sources))
export const SOLAR_DIAGNOSTIC_TREND_TITLES = Object.freeze(Object.fromEntries(
  SOLAR_DIAGNOSTIC_TREND_ITEMS.map(item => [item, sources[item].title])))
const historyLeaseMs = 300000
const dayMs = 86400000
const wallClock = new Intl.DateTimeFormat('en-US', { timeZone: HOUSEHOLD_TIMEZONE,
  year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit',
  fractionalSecondDigits: 3, hourCycle: 'h23' })

function wallClockAt(time) {
  const { year, month, day, hour, minute, second, fractionalSecond } = Object.fromEntries(
    wallClock.formatToParts(time).map(({ type, value }) => [type, value]))
  return Date.parse(`${year}-${month}-${day}T${hour}:${minute}:${second}.${fractionalSecond}Z`)
}

export function solarDiagnosticHistoryWindow(end) {
  if (!Number.isSafeInteger(end)) throw Error('Invalid Solar diagnostics history deadline')
  const wanted = wallClockAt(end) - dayMs
  const earlier = end - 2 * dayMs
  const candidates = [wallClockAt(earlier) - earlier, wallClockAt(end) - end].map(offset => wanted - offset)
  // ZonedDateTime.of chooses the earlier occurrence of an overlapping clock
  // time and moves a skipped clock time forward by the gap.
  const start = Math.min(...candidates.filter(candidate => wallClockAt(candidate) >= wanted))
  return { starttime: new Date(start).toISOString(), endtime: new Date(end).toISOString() }
}

export function prepareSolarDiagnosticTrend(item, history, nowMs) {
  const input = Object.hasOwn(sources, item) ? sources[item] : null
  if (!input || !Number.isSafeInteger(nowMs)) throw Error('Invalid Solar diagnostics history request')
  const start = Date.parse(history?.starttime), end = Date.parse(history?.endtime)
  const acquiredAt = history?.acquiredAt
  if (!Array.isArray(history?.rows) || history.rows.length > 300000 ||
    !Number.isSafeInteger(acquiredAt) || acquiredAt > nowMs || nowMs >= acquiredAt + historyLeaseMs ||
    !Number.isSafeInteger(end) || end > acquiredAt || Date.parse(solarDiagnosticHistoryWindow(end).starttime) !== start) return null

  const allowedUnits = input.units ?? getSeriesPolicy(item).allowedUnits
  const trend = prepareOverviewTrend(history.rows, history, { allowedUnits,
    title: input.title + ' history over the previous day', ordinal: true })
  // The original trend path is empty until at least two samples are present.
  if (!trend || trend.points.length < 2) return null
  const values = trend.points.map(([, value]) => value)
  const yAxis = { min: Math.min(...values) - 0.001, max: Math.max(...values) + 0.001 }
  return { data: { ...trend, yAxis }, provenance: { item, starttime: history.starttime, endtime: history.endtime,
    acquiredAt, validUntil: acquiredAt + historyLeaseMs } }
}
