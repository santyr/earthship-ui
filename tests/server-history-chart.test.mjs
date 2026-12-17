import { test } from 'node:test'
import assert from 'node:assert/strict'
import { prepareHistoryChart } from '../src/server/presentation/historyChart.js'
import { buildHistoryOption } from '../src/lib/charts/options.js'
const nowMs = Date.parse('2026-11-01T09:30:00Z')
const input = () => ({ nowMs, widthPx: 640, series: [{ name: 'AmbientWeatherWS2902A_WeatherDataWs2902a_Temperature', label: 'Outdoor <&>', color: '#abc', markers: ['min', 'max'], markerUnit: '°' }], pointsPerSeries: [[{ time: nowMs - 7200000, state: '50 °F' }, { time: nowMs - 3600000, state: '60 °F' }, { time: nowMs, state: '55 °F' }]] })
test('server chart retains numerical series, extrema and gap policies with serializable display text', () => {
  const value = input(), before = buildHistoryOption(value), after = prepareHistoryChart(value)
  assert.deepEqual(after.option.series.map(s => s.data), before.series.map(s => s.data))
  assert.equal(after.option.series[0].markPoint.data[0].label.formatter, 'High\n60°')
  assert.match(after.tooltipRows[0][0].html, /Outdoor &lt;&amp;&gt;: 50/)
  assert.match(after.extremaDescription, /High 60°/)
  assert.equal(typeof after.option.tooltip.formatter, 'undefined')
  assert.deepEqual(JSON.parse(JSON.stringify(after)), after)
})
test('server tooltip times use Denver across repeated fall-back hour regardless of process timezone', () => {
  const value = input(), result = prepareHistoryChart(value)
  assert.match(result.headings[Date.parse('2026-11-01T07:30:00Z')], /1:30:00 AM/)
  assert.match(result.headings[Date.parse('2026-11-01T08:30:00Z')], /1:30:00 AM/)
  assert.match(result.headings[nowMs], /2:30:00 AM/)
})
test('server chart downsampling matches the existing owner and rejects oversized contracts', () => {
  const value = input(); value.widthPx = 128
  value.pointsPerSeries = [Array.from({ length: 5000 }, (_, i) => ({ time: nowMs - (5000-i)*1000, state: 50 + Math.sin(i/20) }))]
  const result = prepareHistoryChart(value), expected = buildHistoryOption(value)
  assert.deepEqual(result.option.series[0].data, expected.series[0].data)
  assert.ok(result.pointCount < 5000); assert.ok(Buffer.byteLength(JSON.stringify(result)) < 524288)
  assert.throws(() => prepareHistoryChart({ ...value, widthPx: 2049 }), /viewport/)
  assert.throws(() => prepareHistoryChart({ ...value, pointsPerSeries: [new Array(300001)] }), /row bound/)
})
test('rendering adapter uses prepared indices and does not reinterpret chart values', async () => {
  const { preparedHistoryOption } = await import('../src/lib/charts/preparedHistory.js')
  const presentation = prepareHistoryChart(input()), option = preparedHistoryOption(presentation)
  const params = { seriesIndex: 0, dataIndex: 1, marker: '<span>marker</span>' }
  Object.defineProperty(params, 'data', { get() { throw Error('Browser must not process raw values') } })
  const html = option.tooltip.formatter([params])
  assert.match(html, /marker/); assert.match(html, /Outdoor &lt;&amp;&gt;: 60/)
  assert.equal(option.tooltip.formatter([{ seriesIndex: 9, dataIndex: 999 }]), '')
  assert.equal(presentation.option.tooltip.formatter, undefined)
  const tick = Object.keys(presentation.xTicks)[0]
  assert.equal(option.xAxis.axisLabel.formatter(Number(tick)), presentation.xTicks[tick])
  assert.equal(option.xAxis.axisLabel.formatter(-1), '')
})
test('server axis labels distinguish DST offsets and bound long-window tick counts', () => {
  const result = prepareHistoryChart(input())
  assert.equal(result.option.xAxis.type, 'value')
  assert.ok(Object.values(result.xTicks).some(label => label.includes('MDT')))
  assert.ok(Object.values(result.xTicks).some(label => label.includes('MST')))
  const value = input()
  value.pointsPerSeries[0][0].time = nowMs - 30 * 86400000
  const month = prepareHistoryChart(value)
  assert.ok(Object.keys(month.xTicks).length <= 10)
  assert.ok(month.option.xAxis.min <= value.pointsPerSeries[0][0].time)
  assert.ok(month.option.xAxis.max >= nowMs)
})
test('narrow views and long bounded input retain endpoints and extrema with prepared axis labels', () => {
  const value = input()
  value.widthPx = 160
  const dayMs = 86400000
  value.pointsPerSeries[0][0] = { time: nowMs - 30 * dayMs, state: '35 °F' }
  const month = prepareHistoryChart(value)
  assert.equal(month.option.series[0].data[0][0], nowMs - 30 * dayMs)
  assert.ok(Object.keys(month.xTicks).length <= 5)

  const first = Date.parse('2016-11-01T09:30:00Z')
  value.pointsPerSeries[0][0].time = first
  const decade = prepareHistoryChart(value)
  assert.equal(decade.option.series[0].data[0][0], first)
  assert.equal(decade.option.series[0].data.at(-1)[0], nowMs)
  assert.deepEqual(decade.option.series[0].markPoint.data.map(marker => marker.value).sort((a, b) => a - b), [35, 60])
  assert.ok(Object.keys(decade.xTicks).length <= 5)
  assert.ok(Object.values(decade.xTicks).every(label => /\b\d{4}\b/.test(label)))
})
