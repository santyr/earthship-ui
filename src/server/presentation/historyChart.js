import { buildHistoryOption, formatHistoryTooltip } from '../../lib/charts/options.js'
import { describeExtremaMarkers } from '../../lib/charts/extremaMarkers.js'
import { HOUSEHOLD_TIMEZONE } from '../../lib/site.js'

const dayMs = 86400000
const historyTickSteps = [60000, 300000, 900000, 1800000, 3600000, 10800000, 21600000, 43200000,
  ...[1, 2, 7, 14, 28, 56, 91, 182, 365, 730, 1461, 2192].map(days => days * dayMs)]

// Numerical preparation reuses the existing history owner. A future chart
// endpoint supplies registered series and bounded histories; this function does
// not authorize arbitrary Item names or expose a browser acquisition route.
export function prepareHistoryChart(input) {
  if (!input || !Array.isArray(input.series) || input.series.length > 8 || !Array.isArray(input.pointsPerSeries) || input.pointsPerSeries.length !== input.series.length) throw Error('Invalid chart series bound')
  if (!Number.isFinite(input.nowMs) || !Number.isFinite(input.widthPx) || input.widthPx < 1 || input.widthPx > 2048) throw Error('Invalid chart viewport/time')
  for (const rows of input.pointsPerSeries) if (!Array.isArray(rows) || rows.length > 300000) throw Error('History row bound exceeded')
  // Bound prepared tooltip text as well as numerical points. Existing extrema
  // still use every normalized source row, independently of display sampling.
  const option = buildHistoryOption({ ...input, totalPointBudget: 2048 })
  const tooltipRows = [], headings = {}
  let count = 0
  for (const series of option.series) {
    const rows = []
    for (const point of series.data) {
      if (++count > 16384) throw Error('Rendered chart point bound exceeded')
      const time = point[0]
      if (Number.isFinite(time) && !Object.hasOwn(headings, time)) headings[time] = formatHistoryTooltip([{ data: [time, null, null] }], { locale: 'en-US', timeZone: HOUSEHOLD_TIMEZONE })
      rows.push({ headingKey: Number.isFinite(time) ? String(time) : null,
        html: formatHistoryTooltip([{ data: [NaN, point[1], point[2]], seriesName: series.name }]) })
    }
    tooltipRows.push(rows)
    if (series.markPoint?.label?.formatter) {
      const formatter = series.markPoint.label.formatter
      for (const marker of series.markPoint.data) marker.label = { formatter: formatter({ data: marker, name: marker.name, value: marker.value }) }
      delete series.markPoint.label.formatter
    }
  }
  delete option.tooltip.formatter
  // ECharts positions these numeric ticks, but never chooses household dates
  // or performs a browser-local timezone conversion. Keep original point times.
  let first = Infinity, last = -Infinity
  for (const series of option.series) for (const point of series.data) {
    if (Number.isFinite(point[0])) { first = Math.min(first, point[0]); last = Math.max(last, point[0]) }
  }
  const xTicks = {}
  if (Number.isFinite(first)) {
    const span = Math.max(60000, last - first)
    const slots = Math.max(2, Math.min(8, Math.floor(input.widthPx / 100)))
    const step = historyTickSteps.find(value => value >= span / slots)
    if (!step) throw Error('Chart axis window exceeds bound')
    const min = Math.floor(first / step) * step, max = Math.max(min + step, Math.ceil(last / step) * step)
    const format = span >= 365 * dayMs ? { month: 'short', year: 'numeric' } : {
      ...(span >= 2 * dayMs ? { month: 'short', day: 'numeric' } : {}), hour: 'numeric', minute: '2-digit', timeZoneName: 'short',
    }
    const formatter = new Intl.DateTimeFormat('en-US', { timeZone: HOUSEHOLD_TIMEZONE, ...format })
    for (let at = min; at <= max; at += step) xTicks[at] = formatter.format(at)
    Object.assign(option.xAxis, { type: 'value', min, max, interval: step })
  }
  const result = { option, tooltipRows, headings, xTicks, extremaDescription: describeExtremaMarkers(option.series), pointCount: count }
  // Catch any newly introduced numerical callback instead of silently omitting
  // it during serialization and producing a different chart in the browser.
  const wire = JSON.stringify(result, (_key, value) => { if (typeof value === 'function') throw Error('Unprepared chart callback'); return value })
  if (Buffer.byteLength(wire) > 524288) throw Error('Prepared history chart exceeds byte bound')
  return result
}
