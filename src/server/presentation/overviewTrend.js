import { createHash } from 'node:crypto'
import { filterValidHistoryRows, normalizeHistory } from '../../lib/charts/historyPipeline.js'
import { prepareSparklineExtent } from './liveHistorySparkline.js'

export function prepareOverviewTrend(rows, { starttime, endtime }, { allowedUnits, title, ordinal = false }) {
  const bounds = { allowedUnits }
  const start = Date.parse(starttime), end = Date.parse(endtime)
  const valid = normalizeHistory(filterValidHistoryRows(rows, bounds), bounds)
    .filter(point => start <= point.time && point.time <= end)
  if (!valid.length) return null
  // MainUI samples every 60th row from the newest. Increase the stride only
  // when necessary to keep the prepared view within 96 points.
  const stride = Math.max(60, Math.ceil(valid.length / 96))
  const points = []
  for (let index = valid.length - 1; index >= 0; index -= stride) points.push([valid[index].time, valid[index].value])
  points.reverse()
  // MainUI spaces native trend samples equally. Keep source times on the
  // server and send the prepared horizontal coordinates for that layout.
  const displayPoints = ordinal ? points.map(([,value], index) => [index, value]) : points
  const chart = { points: displayPoints, xAxis: prepareSparklineExtent(displayPoints), curve: true, connectNulls: true }
  return { ...chart, displayId: createHash('sha256').update(JSON.stringify(chart)).digest('hex'), title }
}
