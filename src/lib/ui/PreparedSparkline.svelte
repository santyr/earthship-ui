<script>
  import { onMount, onDestroy } from 'svelte';
  import { getEcharts } from '../charts/loadEcharts.js';
  import { observeElementSize } from './observeElementSize.js';
  import { echartsTheme } from './tokens.js';
  let { presentation = null, color = '#6b7280' } = $props();
  let el, chart, stopObserving = () => {};
  let appliedId, appliedColor, appliedPoints, appliedCurve, appliedConnectNulls;
  let mounted = false, loading = false, request, retryAt = 0;
  function loadChart() {
    if (!mounted || chart || loading || performance.now() < retryAt) return;
    loading = true;
    getEcharts({ signal: request.signal }).then(echarts => {
      if (!mounted || !el) return;
      chart = echarts.init(el, null, { renderer: 'svg' }); update();
      stopObserving = observeElementSize(el, ({ width, height }) => { if (width > 0 && height > 0) chart?.resize({ width, height }); });
    }).catch(() => {
      // Retry rendering-asset transport on a later prepared publication. One
      // pending wait and a five-second backoff avoid per-update requests; no
      // retry timer or domain work runs while the presentation is withdrawn.
      retryAt = performance.now() + 5000;
    }).finally(() => { loading = false; });
  }
  function update() {
    if (!chart) return;
    const id = presentation?.displayId ?? null;
    if (appliedId === id && appliedColor === color) return;
    const points = presentation?.points;
    const curve = presentation?.curve ?? 0.25;
    const connectNulls = presentation?.connectNulls ?? true;
    const sameSeries = points && points === appliedPoints && color === appliedColor
      && curve === appliedCurve && connectNulls === appliedConnectNulls;
    appliedId = id; appliedColor = color; appliedPoints = points;
    appliedCurve = curve; appliedConnectNulls = connectNulls;

    // Domain coordinates and their temporal extent are prepared server-side.
    const xAxis = { type: 'value', show: false, scale: true, min: presentation?.xAxis?.min ?? null,
      max: presentation?.xAxis?.max ?? null, boundaryGap: [0, 0] };
    const yAxis = { type: 'value', show: false, scale: true, min: presentation?.yAxis?.min ?? null, max: presentation?.yAxis?.max ?? null };
    const tail = { id: 'held-tail', type: 'line', data: structuredClone(presentation?.tail ?? []), showSymbol: false,
      smooth: false, silent: true, lineStyle: { width: 2, color, type: presentation?.tailType ?? 'solid', opacity: 0.65 } };
    if (sameSeries) {
      chart.setOption({ xAxis, yAxis, series: [tail] });
      return;
    }
    const history = { id: 'history', type: 'line', data: structuredClone(points ?? []), showSymbol: false,
      smooth: curve, smoothMonotone: 'x', connectNulls, lineStyle: { width: 2, color }, areaStyle: { color, opacity: 0.12 } };
    chart.setOption({ ...echartsTheme, grid: { left: 0, right: 0, top: 4, bottom: 0 },
      xAxis, yAxis, series: [history, tail], tooltip: { show: false }, animation: false }, true);
  }
  onMount(() => {
    mounted = true; request = new AbortController(); loadChart();
    return () => { mounted = false; request.abort(); };
  });
  $effect(() => { void presentation; void color; if (presentation) loadChart(); update(); });
  onDestroy(() => { stopObserving(); chart?.dispose(); chart = null; appliedPoints = null; });
</script>
<div bind:this={el} class="sparkline" aria-hidden="true" title={presentation?.title ?? undefined}></div>
<style>.sparkline { width:100%; height:100%; min-width:0; min-height:0; overflow:hidden; }</style>
