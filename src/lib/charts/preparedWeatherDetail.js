// Rendering only: bind server-prepared text by ECharts index, choose viewport
// geometry, and draw the supplied interval bounds in chart pixel coordinates.
export function weatherDetailRenderOption(prepared, widthPx) {
  const option = structuredClone(prepared.option)
  const layout = Number(widthPx) >= 760 ? prepared.layout.wide : prepared.layout.compact
  option.grid = { ...layout.grid }
  option.xAxis.axisLabel.fontSize = layout.fontSize
  option.tooltip.formatter = params => prepared.tooltipHtml[params?.[0]?.dataIndex ?? 0] ?? ''
  option.yAxis[1].axisLabel.formatter = (_value, index) => prepared.precipitationAxisLabels[index] ?? ''
  for (const renderer of prepared.customRenderers) {
    if (renderer.kind !== 'interval-band') continue
    option.series[renderer.index].renderItem = (_params, api) => {
      const low = api.coord([api.value(0), api.value(1)]), high = api.coord([api.value(0), api.value(2)])
      const width = Math.abs(api.size([1, 0])[0])
      return { type: 'rect', shape: { x: low[0] - width / 2, y: Math.min(low[1], high[1]), width, height: Math.abs(low[1] - high[1]) }, style: { fill: '#a78bfa', opacity: .18 } }
    }
  }
  return option
}
