import { aggregateBitcoinCandles, bitcoinCandleInterval, buildBitcoinCandleOption, describeLatestBitcoinCandle } from '../../lib/charts/bitcoinCandles.js'
import { filterValidHistoryRows } from '../../lib/charts/historyPipeline.js'
import { getSeriesPolicy } from '../../lib/charts/seriesPolicy.js'
import { isHistoryPeriod } from '../../lib/charts/periods.js'
import { localDayHistoryRange } from '../../lib/ui/homeCardState.js'
import { HOUSEHOLD_TIMEZONE } from '../../lib/site.js'
import { nextHistoryDay } from './outdoorExtrema.js'
import { prepareOverviewTrend } from './overviewTrend.js'

// When only recent prices exist, keep the Home preview legible within its
// existing 24 candle slots. Count UTC-aligned buckets including partial ends.
function compactInterval(rows, startMs, endMs) {
  let earliest = endMs
  for (const row of rows) {
    const at = typeof row.time === 'number' ? row.time : new Date(row.time).getTime()
    if (at >= startMs && at < earliest) earliest = at
  }
  for (const minutes of [1, 2, 3, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55]) {
    const width = minutes * 60000
    const buckets = Math.floor((endMs - 1) / width) - Math.floor(earliest / width) + 1
    if (buckets <= 24) return { unit: 'minutes', value: minutes }
  }
  return bitcoinCandleInterval(24)
}

export function prepareBitcoinOverviewChart(history) {
  const description = 'Bitcoin price history over the past 24 hours'
  const trend = prepareOverviewTrend(history.rows, history, { allowedUnits: getSeriesPolicy('BTC_USD_Price').allowedUnits, title: description })
  const points = trend?.points ?? []
  const option = { animation: false, grid: { left: 0, right: 0, top: 4, bottom: 0 },
    xAxis: { type: 'value', show: false, scale: true, ...trend?.xAxis },
    yAxis: { type: 'value', show: false, scale: true },
    tooltip: { show: false },
    series: [{ type: 'line', data: points, smooth: true, showSymbol: points.length === 1,
      lineStyle: { width: 2, color: '#2196f3' }, areaStyle: { color: '#5ac8fa', opacity: 0.15 } }] }
  return { option, tooltipRows: [[]], headings: {}, description, pointCount: points.length }
}

// Reuse the candle aggregation/formatting owner with explicit household
// calendar boundaries. Neither process timezone nor browser timezone owns days.
export function prepareBitcoinChart({ rows, hours, nowMs, compact = false }) {
  if (!Array.isArray(rows) || rows.length > 300000 || !isHistoryPeriod(hours) || !Number.isSafeInteger(nowMs) || typeof compact !== 'boolean') throw Error('Invalid Bitcoin chart bounds')
  const startMs = nowMs - hours * 3600000
  const validRows = filterValidHistoryRows(rows, { allowedUnits: getSeriesPolicy('BTC_USD_Price').allowedUnits })
  const interval = compact && hours === 24 ? compactInterval(validRows, startMs, nowMs) : bitcoinCandleInterval(hours)
  let day = null
  const candles = aggregateBitcoinCandles(validRows, {
    interval, startMs, endMs: nowMs,
    dayBounds(at) {
      if (!day || at < day.startMs || at >= day.endMs) day = {
        startMs: Date.parse(localDayHistoryRange(new Date(at)).starttime), endMs: nextHistoryDay(at),
      }
      return day
    },
  })
  if (candles.length > 32) throw Error('Bitcoin candle count exceeds bound')
  const formatter = new Intl.DateTimeFormat('en-US', { timeZone: HOUSEHOLD_TIMEZONE,
    ...(interval.unit === 'day' ? { month: 'short', day: 'numeric' } : { hour: 'numeric', minute: '2-digit', timeZoneName: 'short' }) })
  const option = buildBitcoinCandleOption({ candles, compact, interval, formatTimestamp: at => formatter.format(Number(at)) })
  const xTicks = {}, tooltipRows = [[]]
  for (let i = 0; i < candles.length; i++) {
    const at = candles[i].startMs
    xTicks[at] = formatter.format(at)
    tooltipRows[0].push({ headingKey: null, html: compact ? '' : option.tooltip.formatter([{ axisValue: at, data: option.series[0].data[i] }]) })
  }
  delete option.tooltip.formatter
  delete option.xAxis.axisLabel.formatter
  let candleDescription = describeLatestBitcoinCandle(candles)
  if (candleDescription && compact && hours === 24 && interval.value < 60) {
    candleDescription = `${interval.value}-minute candles. ${candleDescription}`
  }
  const data = { option, xTicks, tooltipRows, headings: {}, extremaDescription: '',
    candleDescription, pointCount: candles.length }
  const wire = JSON.stringify(data, (_key, value) => { if (typeof value === 'function') throw Error('Unprepared candle callback'); return value })
  if (Buffer.byteLength(wire) > 32768) throw Error('Bitcoin chart byte bound exceeded')
  return data
}
