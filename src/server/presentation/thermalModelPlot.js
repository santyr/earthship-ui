import { HOUSEHOLD_TIMEZONE } from '../../lib/site.js'
const WIDTH = 720, HEIGHT = 220, LEFT = 34, RIGHT = 12, TOP = 20, BOTTOM = 28
const ACTIONS = new Set(['vent_open', 'vent_close', 'indoor_shade_open', 'indoor_shade_close', 'outdoor_shade_installed', 'outdoor_shade_removed'])
function splitGaps(rows, gapMs) {
  const segments = []
  for (const row of rows) {
    const current = segments.at(-1)
    if (!current || row.atMs - current.at(-1).atMs >= gapMs) segments.push([row])
    else current.push(row)
  }
  return segments
}
// Fixed geometry and the original gap/uncertainty policies are evaluated once
// on the household server. Consumers receive no raw trajectory or callbacks.
export function prepareThermalModelPlot({ trajectory = [], observed = [], uncertaintyMode = 'continuous' } = {}) {
  if (!Array.isArray(trajectory) || trajectory.length > 288 || !Array.isArray(observed) || observed.length > 25) throw Error('Thermal plot row bound exceeded')
  if (!['continuous', 'calibrated_targets', 'none'].includes(uncertaintyMode)) throw Error('Invalid thermal uncertainty mode')
  for (const rows of [trajectory, observed]) {
    for (let index = 0; index < rows.length; index++) {
      const row = rows[index]
      if (!row || ![row.atMs, row.hallwayF, row.massF].every(Number.isFinite) || index > 0 && row.atMs < rows[index - 1].atMs) throw Error('Invalid thermal plot row')
    }
  }
  for (const row of trajectory) {
    if (!Array.isArray(row.actions) || row.actions.length > 6 || row.actions.some(action => typeof action !== 'string' || action.length > 64)
      || [row.lowF, row.highF].some(value => value !== null && value !== undefined && !Number.isFinite(value))) throw Error('Invalid thermal plot interval/action')
    if (uncertaintyMode === 'continuous' && ![row.lowF, row.highF].every(Number.isFinite)) throw Error('Missing continuous interval')
  }
  const allRows = [...observed, ...trajectory]
  if (!allRows.length) return null
  const times = allRows.map(row => row.atMs)
  const temperatures = [...observed.flatMap(row => [row.hallwayF, row.massF]), ...trajectory.flatMap(row => [row.hallwayF, row.massF, row.lowF, row.highF])].filter(Number.isFinite)
  const minTime = Math.min(...times), maxTime = Math.max(...times), minTemp = Math.min(...temperatures) - 1, maxTemp = Math.max(...temperatures) + 1
  const timeSpan = Math.max(1, maxTime - minTime), tempSpan = Math.max(1, maxTemp - minTemp)
  const x = at => LEFT + ((at - minTime) / timeSpan) * (WIDTH - LEFT - RIGHT)
  const y = value => TOP + ((maxTemp - value) / tempSpan) * (HEIGHT - TOP - BOTTOM)
  const forecastSegments = splitGaps(trajectory, 2 * 60 * 60000), observedSegments = splitGaps(observed, 10 * 60000)
  const points = (rows, field) => rows.map(row => `${x(row.atMs)},${y(row[field])}`).join(' ')
  const line = rows => ({ hallway: points(rows, 'hallwayF'), mass: points(rows, 'massF') })
  const clock = new Intl.DateTimeFormat('en-US', { timeZone: HOUSEHOLD_TIMEZONE, hour: 'numeric', timeZoneName: 'short' })
  const result = {
    schema: 'earthship-thermal-plot/v1', uncertaintyMode,
    startLabel: clock.format(minTime), endLabel: clock.format(maxTime), highLabel: `${Math.ceil(maxTemp)}°`, lowLabel: `${Math.floor(minTemp)}°`,
    forecastSegments: forecastSegments.map(line), observedSegments: observedSegments.map(line),
    intervals: uncertaintyMode === 'continuous' ? forecastSegments.map(rows => [...rows.map(row => `${x(row.atMs)},${y(row.highF)}`), ...[...rows].reverse().map(row => `${x(row.atMs)},${y(row.lowF)}`)].join(' ')) : [],
    calibratedTargets: uncertaintyMode === 'calibrated_targets' ? trajectory.filter(row => Number.isFinite(row.lowF) && Number.isFinite(row.highF)).map(row => ({ x: x(row.atMs), left: x(row.atMs) - 3, right: x(row.atMs) + 3, low: y(row.lowF), high: y(row.highF) })) : [],
    observedPoints: observed.map(row => ({ x: x(row.atMs), y: y(row.hallwayF) })), forecastPoints: trajectory.map(row => ({ x: x(row.atMs), y: y(row.hallwayF) })),
    actions: trajectory.flatMap(row => row.actions.filter(action => ACTIONS.has(action)).map(action => ({ action, label: action.replaceAll('_', ' '), x: x(row.atMs) }))),
  }
  if (Buffer.byteLength(JSON.stringify(result)) > 98304) throw Error('Thermal plot payload bound exceeded')
  return result
}
