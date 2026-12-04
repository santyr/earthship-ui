import { escapeHtml } from '../../lib/charts/options.js'
import { echartsTheme, colors } from '../../lib/ui/tokens.js'
import { num } from '../../lib/openhab/values.js'
import { forecastCondition, forecastWind, forecastAmountText, precipitationMetric } from '../../lib/weather/presentation.js'
const RADIATION_COLOR = '#fbbf24'

  function buildOption(rows) {
    const labels = rows.map((r) => r.h ?? '');
    const temps = rows.map((r) => num(r.t));
    const precipitation = precipitationMetric(rows.map(r => ({ precipPct: num(r.p), precipIn: num(r.a) })));
    const precip = precipitation.displayValues;
    const radiation = rows.map((r) => num(r.r));
    const maxRad = Math.max(1, ...radiation.map((v) => v ?? 0));

    return {
      ...echartsTheme,
      grid: { left: 36, right: 36, top: 12, bottom: 24 },
      xAxis: {
        type: 'category',
        data: labels,
        axisLine: echartsTheme.categoryAxis.axisLine,
        axisTick: { show: false },
        axisLabel: { color: colors.label, fontSize: 10 },
      },
      yAxis: [
        {
          type: 'value',
          scale: true,
          axisLine: { show: false },
          axisTick: { show: false },
          axisLabel: { color: colors.temperature, fontSize: 10, formatter: '{value}°' },
          splitLine: { show: false },
        },
        {
          type: 'value',
          min: 0,
          max: precipitation.max,
          show: precipitation.hasValues,
          axisLine: { show: false },
          axisTick: { show: false },
          axisLabel: { color: colors.rain, fontSize: 10, formatter: value => precipitation.probability ? `${value}%` : `${Number(value.toPrecision(2))}″` },
          splitLine: { show: false },
        },
        {
          type: 'value',
          min: 0,
          max: maxRad,
          show: false,
        },
      ],
      tooltip: {
        trigger: 'axis',
        formatter: (params) => {
          const i = params[0]?.dataIndex ?? 0;
          const row = rows[i] || {};
          const t = num(row.t);
          const p = num(row.p);
          const r = num(row.r);
          // row.h comes un-validated from JSON.parse of an item state and
          // ECharts renders this string as HTML — escape it so a malformed
          // or compromised item can never script the display origin.
          return [
            `<b>${escapeHtml(row.h ?? '')}</b>`,
            `temp: ${t === null ? '—' : Math.round(t) + '°'}`,
            ...(precip[i] > 0 ? [`precip: ${precipitation.format(precip[i])}`] : []),
            ...(forecastWind([row]) ? [forecastWind([row]).text] : []),
            `radiation: ${r === null ? '—' : Math.round(r) + ' W/m²'}`,
          ].join('<br/>');
        },
      },
      series: [
        {
          name: 'Radiation',
          type: 'bar',
          yAxisIndex: 2,
          data: radiation,
          barWidth: '100%',
          itemStyle: { color: RADIATION_COLOR, opacity: 0.14 },
          z: 0,
          silent: true,
        },
        {
          name: precipitation.probability ? 'Precip %' : 'Rainfall',
          type: 'bar',
          yAxisIndex: 1,
          data: precip,
          barWidth: '45%',
          itemStyle: { color: colors.rain, opacity: 0.55 },
          z: 1,
        },
        {
          name: 'Temp',
          type: 'line',
          yAxisIndex: 0,
          data: temps,
          smooth: false,
          showSymbol: false,
          lineStyle: { width: 2, color: colors.temperature },
          z: 2,
        },
      ],
      animation: false,
    };
  }


// Keep chart numerics and text preparation on the server. The client only binds
// ECharts callback indices to prepared strings, which JSON cannot encode as functions.
export function prepareHourlyForecast(rows) {
  if (!Array.isArray(rows) || rows.length > 14 || Buffer.byteLength(JSON.stringify(rows)) > 32768) throw Error('Hourly forecast bound exceeded')
  if (rows.some(row => !row || typeof row !== 'object' || typeof row.h === 'string' && row.h.length > 128)) throw Error('Invalid hourly forecast row')
  const option = buildOption(rows)
  const tooltipHtml = rows.map((_, dataIndex) => option.tooltip.formatter([{ dataIndex }]))
  const axis = option.yAxis[1], interval = axis.max / 5
  const precipitationAxisLabels = Array.from({ length: 6 }, (_, index) => axis.axisLabel.formatter(index * interval))
  axis.interval = interval
  delete axis.axisLabel.formatter
  delete option.tooltip.formatter
  const icons = rows.map(row => {
    const condition = forecastCondition({ weatherCode: row.w, cloudPct: row.c, precipIn: row.a, isDay: row.isDay, at: row.at, windMph: row.windMph, windStatistic: row.windStatistic })
    const wind = forecastWind([row])
    return { condition, windLabel: wind?.text.replace('Wind ', '') ?? null, windTitle: wind?.title ?? null, rainLabel: forecastAmountText(row.a) }
  })
  const result = { option, tooltipHtml, precipitationAxisLabels, icons }
  if (Buffer.byteLength(JSON.stringify(result)) > 32768) throw Error('Hourly presentation bound exceeded')
  return result
}
