import { parseTerrainDaylight, terrainDaylightText } from '../../lib/weather/terrainDaylight.js'
import { siteTimeLabel } from '../../lib/weather/astroPresentation.js'
export function prepareTerrainDaylight(raw, { nowMs = Date.now() } = {}) {
  const report = parseTerrainDaylight(raw, { nowMs })
  if (!report) return null
  return { data: { riseLabel: siteTimeLabel(report.firstSunAt, 'en-US'), setLabel: siteTimeLabel(report.lastSunAt, 'en-US'), daylightLabel: terrainDaylightText(report) },
    provenance: { calculatedAt: report.calculatedAt, sourceValidUntil: report.validUntil, geometryAvailableAt: report.geometryAvailableAt, geometrySha256: report.geometrySha256, horizonSha256: report.horizonSha256, sourceRuntimeSha256: report.sourceRuntimeSha256, confidence: report.confidence, physicalCalibrationQualified: false, automaticActuation: false }, validUntil: report.validUntil }
}
export function createTerrainProducer({ reader, snapshots, now = Date.now, schedule = setTimeout, cancel = clearTimeout }) {
  let running = false, pending = null, timer = null, generation
  const scope = 'terrain-daylight'
  function refresh() {
    if (!running) return Promise.resolve()
    if (pending) return pending
    cancel(timer); timer = null; generation = snapshots.begin(scope)
    pending = Promise.resolve().then(async () => {
      let delay = 30000
      try {
        const raw = await reader.read()
        if (!running) return
        const at = now(), result = prepareTerrainDaylight(raw, { nowMs: at })
        if (!result) snapshots.unavailable(scope, 'source-unavailable', generation)
        else {
          const deadline = Math.min(at + 300000, Date.parse(result.validUntil))
          snapshots.publish(scope, { ...result, validUntil: new Date(deadline).toISOString() }, generation)
          delay = Math.max(1, deadline - at)
        }
      } catch { if (running) snapshots.unavailable(scope, 'source-unavailable', generation) }
      finally { pending = null; if (running) { timer = schedule(() => { timer = null; void refresh() }, delay); timer?.unref?.() } }
    })
    return pending
  }
  return { start() { if (running) return pending ?? Promise.resolve(); running = true; return refresh() }, refresh,
    close() { running = false; cancel(timer); timer = null; reader.close() } }
}
