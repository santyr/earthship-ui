import { buildWeatherDetailOption } from '../../lib/weather/detailChart.js'
import { escapeHtml } from '../../lib/charts/options.js'

// Preserve the existing numerical chart owner. Functions cannot cross the wire:
// evaluate domain formatters here and name the one essential SVG drawing callback.
export function prepareWeatherDetailChart({ hours = [], capabilities = null } = {}) {
  if (!Array.isArray(hours) || hours.length > 12 || Buffer.byteLength(JSON.stringify(hours)) > 32768) throw Error('Weather detail window exceeds bound')
  const option = buildWeatherDetailOption({ hours, capabilities, widthPx: 900 })
  const tooltipHtml = hours.map((_, dataIndex) => option.tooltip.formatter(
    option.series.filter(series => series.type !== 'custom').map(series => ({
      seriesName: series.name, value: series.data[dataIndex], dataIndex,
      axisValue: escapeHtml(option.xAxis.data[dataIndex] ?? 'Forecast'),
    })),
  ))
  delete option.tooltip.formatter
  const axis = option.yAxis[1], interval = axis.max / 5
  const precipitationAxisLabels = Array.from({ length: 6 }, (_, index) => axis.axisLabel.formatter(index * interval))
  axis.interval = interval
  delete axis.axisLabel.formatter
  const customRenderers = []
  for (const [index, series] of option.series.entries()) {
    if (series.renderItem) {
      if (series.name !== 'WeatherNext p10–p90' || series.type !== 'custom') throw Error('Unregistered detail renderer')
      customRenderers.push({ index, kind: 'interval-band' })
      delete series.renderItem
    }
  }
  const compact = buildWeatherDetailOption({ hours: [], widthPx: 520 })
  const result = { option, tooltipHtml, precipitationAxisLabels, customRenderers,
    layout: { compact: { grid: compact.grid, fontSize: compact.xAxis.axisLabel.fontSize }, wide: { grid: option.grid, fontSize: option.xAxis.axisLabel.fontSize } } }
  if (Buffer.byteLength(JSON.stringify(result)) > 32768) throw Error('Weather detail presentation exceeds bound')
  return result
}
