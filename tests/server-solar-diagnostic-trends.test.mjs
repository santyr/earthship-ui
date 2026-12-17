import { test } from 'node:test'
import assert from 'node:assert/strict'
import { prepareSolarDiagnosticTrend, solarDiagnosticHistoryWindow, SOLAR_DIAGNOSTIC_TREND_ITEMS } from '../src/server/presentation/solarDiagnosticTrends.js'

const end = Date.parse('2026-12-04T10:00:00.321Z')
const window = solarDiagnosticHistoryWindow(end)
const start = Date.parse(window.starttime)
const rows = Array.from({ length: 183 }, (_, index) => ({ time: start + index * index * 2000, state: `${index - 100} A` }))
const history = { ...window, rows, acquiredAt: end + 1 }

test('matches the native newest-anchored stride and equal horizontal spacing', () => {
  assert.equal(SOLAR_DIAGNOSTIC_TREND_ITEMS.length, 8)
  const result = prepareSolarDiagnosticTrend('DCData_Current', history, end + 1)
  const original = []
  for (let index = rows.length - 1; index >= 0; index -= 60) original.unshift(parseFloat(rows[index].state))
  assert.deepEqual(result.data.points, original.map((value, index) => [index, value]))
  assert.deepEqual(result.data.xAxis, { min: 0, max: 3 })
  assert.deepEqual(result.data.yAxis, { min: -98.001, max: 82.001 })
  assert.deepEqual(result.provenance, { item: 'DCData_Current', ...window, acquiredAt: end + 1, validUntil: end + 300001 })
})

test('matches OpenHAB local-calendar defaults at Denver DST transitions', () => {
  for (const [through, from] of [
    ['2026-12-04T10:00:00.321Z', '2026-12-03T10:00:00.321Z'],
    ['2026-03-08T10:00:00.000Z', '2026-03-07T11:00:00.000Z'],
    ['2026-03-09T08:30:00.000Z', '2026-03-08T09:30:00.000Z'],
    ['2026-11-02T08:30:00.000Z', '2026-11-01T07:30:00.000Z'],
  ]) {
    assert.deepEqual(solarDiagnosticHistoryWindow(Date.parse(through)), { starttime: from, endtime: through })
  }
})

test('stays bounded and withdraws expired, unsupported or single-point history', () => {
  assert.equal(prepareSolarDiagnosticTrend('DCData_Current', history, end + 300001), null)
  assert.equal(prepareSolarDiagnosticTrend('DCData_Voltage', history, end + 1), null)
  assert.equal(prepareSolarDiagnosticTrend('DCData_Current', { ...history, rows: rows.slice(0, 60) }, end + 1), null)
  assert.throws(() => prepareSolarDiagnosticTrend('arbitrary-item', history, end + 1), /Invalid Solar/)
  const dense = Array.from({ length: 15000 }, (_, index) => ({ time: start + index * 5000, state: `${50 + index / 10000} V` }))
  const result = prepareSolarDiagnosticTrend('DCData_Voltage', { ...history, rows: dense }, end + 1)
  assert(result.data.points.length <= 96)
  assert.equal(result.data.points.at(-1)[1], 51.4999)
  assert(Buffer.byteLength(JSON.stringify(result)) < 4096)
})
