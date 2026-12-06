// Rendering adapter only. Numerical data, dates, extrema labels and tooltip
// text are prepared by the server; ECharts supplies indices and marker markup.
export function preparedHistoryOption(presentation) {
  const option = structuredClone(presentation.option)
  if (presentation.xTicks) option.xAxis.axisLabel.formatter = value => presentation.xTicks[String(value)] ?? ''
  option.tooltip.formatter = params => {
    const entries = (Array.isArray(params) ? params : [params]).map(entry => ({
      entry, prepared: presentation.tooltipRows[entry?.seriesIndex]?.[entry?.dataIndex],
    }))
    const heading = entries.find(row => row.prepared?.headingKey != null)?.prepared.headingKey
    return (presentation.headings[heading] ?? '') + entries.map(({ entry, prepared }) => {
      if (!prepared?.html) return ''
      return prepared.html.replace('<div>', `<div>${entry.marker || ''}`)
    }).join('')
  }
  return option
}
