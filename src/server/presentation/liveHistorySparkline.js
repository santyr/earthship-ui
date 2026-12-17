import { createHash } from 'node:crypto'
import { downsampleSegment, normalizeHistory, prepareHistorySeries, prepareSparklineSeries } from '../../lib/charts/historyPipeline.js'
import { freshReadingSparkline } from '../../lib/charts/liveSparkline.js'
import { crossesHistoryOutage, insideHistoryOutage, visibleHistoryOutages } from '../../lib/charts/historyOutages.js'
export { BRIEF_CHART_INTERRUPTION_MS } from '../../lib/charts/historyOutages.js'

const UNITS = ['', '°F', '°C', '%', 'inHg', 'hPa', 'mbar']
const BUDGET = 640

// The server owns temporal extent; the renderer only maps prepared coordinates
// to pixels. A numeric axis must not anchor epoch timestamps to zero or choose
// coarse numeric tick padding for a date range with no visible axis labels.
export function prepareSparklineExtent(points, tail = []) {
  if (!Array.isArray(points) || !Array.isArray(tail) || points.length > BUDGET || tail.length > 2) throw Error('Sparkline extent bound exceeded')
  let min = null, max = null
  for (const point of [...points, ...tail]) {
    if (!Array.isArray(point) || point.length !== 2 || !Number.isFinite(point[0])) throw Error('Finite prepared sparkline coordinates required')
    min = min === null ? point[0] : Math.min(min, point[0])
    max = max === null ? point[0] : Math.max(max, point[0])
  }
  return { min, max }
}

// Reuse the deployed receipt endpoint, median/EMA and history downsampler.
// Unsupported persistence repeats inside a known outage were isolated invisible
// singletons in the old no-symbol chart. Omit those before allocating a bounded
// total display budget; a separately validated live endpoint is always retained.
export function prepareLiveHistoryBase(rows, reading, nowMs, { alpha = 0.25, gaps = [] } = {}) {
  if (!Array.isArray(rows) || rows.length > 300000 || !Number.isFinite(nowMs)
    || !Array.isArray(gaps) || gaps.length > 13 || gaps.some(gap => !Number.isFinite(gap.from) || gap.through !== null && (!Number.isFinite(gap.through) || gap.through < gap.from))) throw Error('Live history bound exceeded')
  const source = freshReadingSparkline(rows, reading, nowMs)
  // A brief confirmed interruption should not blank the whole interval between
  // surrounding change-only persistence points. This changes visual continuity
  // only: unsupported rows are still omitted and stale receipts cannot hold a
  // live tail. An unresolved outage is never presumed to have ended quickly.
  const displayGaps = visibleHistoryOutages(gaps)
  let segments = []
  try {
    if (gaps.length) {
      const raw = normalizeHistory(source.data, { allowedUnits: UNITS })
      for (const point of raw) {
        const endpoint = source.sourceEndpoint && point.time === source.sourceEndpoint.time && point.value === source.sourceEndpoint.value
        if (!endpoint && insideHistoryOutage(gaps, point.time)) continue
        let segment = segments.at(-1)
        const last = segment?.at(-1)
        const broken = last && crossesHistoryOutage(displayGaps, last.time, point.time)
        if (!segment || broken) { segment = []; segments.push(segment) }
        segment.push(point)
      }
      if (segments.length > 2 * gaps.length + 2) throw Error('Live history fragmentation bound exceeded')
      segments = segments.map(segment => prepareSparklineSeries(segment.map(point => ({ time: point.time, state: point.value })), { widthPx: 320, pointBudget: BUDGET, alpha }))
    } else segments = [prepareSparklineSeries(source.data, { widthPx: 320, pointBudget: BUDGET, alpha })]
    const lastSegment = segments.at(-1), last = lastSegment?.at(-1), endpoint = source.sourceEndpoint
    if (endpoint && endpoint.time === last?.time && endpoint.value === last.rawValue) lastSegment[lastSegment.length - 1] = { ...last, value: endpoint.value }
    const count = segments.reduce((total, segment) => total + segment.length, 0) + Math.max(0, segments.length - 1)
    if (count > BUDGET) {
      const budgets = segments.map(segment => Math.min(2, segment.length))
      let remaining = BUDGET - Math.max(0, segments.length - 1) - budgets.reduce((a, b) => a + b, 0)
      while (remaining > 0) for (let index = 0; index < segments.length && remaining > 0; index++) {
        if (budgets[index] < segments[index].length) { budgets[index]++; remaining-- }
      }
      segments = segments.map((segment, index) => prepareHistorySeries(segment.map(point => ({ time: point.time, state: point.value })),
        { widthPx: 320, pointBudget: budgets[index] }).displaySegments.flat())
    }
  } catch { segments = [] }
  const points = segments.flatMap((segment, index) => [
    ...(index && segment.length ? [[segment[0].time, null]] : []), ...segment.map(point => [point.time, point.value]),
  ])
  if (points.length > BUDGET) throw Error('Live display point bound exceeded')
  return { points, canHold: source.sourceEndpoint != null, curve: false, tailType: 'dashed', connectNulls: displayGaps.length === 0 }
}

export function liveHistoryPresentation(base, nowMs) {
  const last = base.points.at(-1)
  const tail = base.canHold && last && last[1] !== null && last[0] < nowMs ? [last, [nowMs, last[1]]] : []
  const { canHold, ...prepared } = base
  const presentation = { ...prepared, tail, xAxis: prepareSparklineExtent(base.points, tail) }
  return { ...presentation, displayId: createHash('sha256').update(JSON.stringify(presentation)).digest('hex'),
    title: 'Tail is a held historical value, not a fresh sensor reading' }
}

// The Overview cards are smaller than Home's charts. Sample the prepared
// series once per source array, retaining each confirmed outage separator.
const compactPoints = new WeakMap()
const COMPACT_POINTS = 96
export function compactTemperatureSparkline(spark) {
  if (!spark?.points?.length) return null
  let points = compactPoints.get(spark.points)
  if (!points) {
    const fragments = [[]]
    for (const [time, value] of spark.points) {
      if (value === null) fragments.push([])
      else fragments.at(-1).push({ time, value })
    }
    const budget = Math.floor((COMPACT_POINTS - fragments.length + 1) / fragments.length)
    if (budget < 2) return null
    points = fragments.flatMap((fragment, index) => fragment.length ? [
      ...(index ? [[fragment[0].time, null]] : []),
      ...downsampleSegment(fragment, budget).map(({ time, value }) => [time, value]),
    ] : [])
    compactPoints.set(spark.points, points)
  }
  return { ...spark, points }
}
