import { test } from 'node:test'
import assert from 'node:assert/strict'
import { stationPresentation } from '../src/server/presentation/stationModel.js'
import { prepareModalHistory } from '../src/server/presentation/modalHistory.js'

const nowMs = Date.parse('2026-12-12T17:00:00Z')
const start = nowMs - 3600000
const iso = time => new Date(time).toISOString()

for (const chart of ['mass', 'zones']) {
  for (const duration of [120000, 120001, 368286]) {
    test(`${chart} applies the north wall interruption of ${duration} ms only to its own series`, () => {
      const gap = { from: iso(start), through: iso(start + duration), detectedAt: iso(start + duration) }
      const identity = { generatedAt: iso(nowMs), streamEpoch: 'test' }
      const health = { ...identity, schema: 'earthship-station-health/v1', authority: 'station_ingestion',
        historyStatus: 'durable', sensors: { north_wall: { outages: [gap] } } }
      const raw = JSON.stringify({ ...identity, schema: 'earthship-station-ingestion/v2', health })
      const { outages } = stationPresentation({ WeatherStation_Quality_JSON: raw }, { nowMs })
      const points = [start - 30000, start + duration + 30000].map(time => ({ time, state: '70 °F' }))
      const pointsPerSeries = Array(chart === 'mass' ? 2 : 4).fill(points)
      const result = { state: 'ready', errors: [], pointsPerSeries }
      const view = prepareModalHistory({ chart, hours: 24, width: 900, nowMs, outages, result })
      for (const [index, series] of view.option.series.entries()) {
        assert.equal(series.data.filter(row => row[1] != null).length, 2)
        assert.equal(series.data.some(row => row[1] === null), index === 0 && duration > 120000)
      }
    })
  }
}
