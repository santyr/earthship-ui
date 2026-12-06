<script>
  import { onMount, onDestroy } from 'svelte';
  import { getEcharts } from '../charts/loadEcharts.js';
  import { colors } from './tokens.js';
  import ForecastConditionIcon from './ForecastConditionIcon.svelte';

  let { presentation = null, height = 180 } = $props();
  const icons = $derived(presentation?.icons ?? []);
  let el = $state();
  let chart, renderRequest, renderGeneration = 0, destroyed = false;
  let renderError = $state(false);

  function renderOption(prepared) {
    const option = structuredClone(prepared.option);
    option.tooltip.formatter = params => prepared.tooltipHtml[params[0]?.dataIndex ?? 0] ?? '';
    option.yAxis[1].axisLabel.formatter = (_value, index) => prepared.precipitationAxisLabels[index] ?? '';
    return option;
  }

  function disposeChart() {
    chart?.dispose();
    chart = null;
  }

  async function render() {
    // When prepared data empties (transient NULL forecast item) the chart div
    // unmounts; the instance must be disposed so the next refill re-inits
    // on the NEW element instead of painting a detached node (which left
    // the panel permanently blank and leaked the instance).
    const generation = ++renderGeneration;
    renderRequest?.abort(); renderRequest = null; renderError = false;
    const element = el, prepared = presentation;
    if (destroyed || !element || !prepared) {
      disposeChart();
      return;
    }
    const request = new AbortController(); renderRequest = request;
    try {
      const echarts = await getEcharts({ signal: request.signal });
      if (destroyed || generation !== renderGeneration || el !== element || request.signal.aborted) return;
      if (chart && chart.getDom?.() !== el) disposeChart();
      if (!chart) chart = echarts.init(el, null, { renderer: 'svg' });
      chart.setOption(renderOption(prepared), true);
      chart.resize();
    } catch {
      if (!destroyed && generation === renderGeneration && !request.signal.aborted) { disposeChart(); renderError = true; }
    } finally { if (renderRequest === request) renderRequest = null; }
  }

  onMount(() => {
    render();
    const onResize = () => chart?.resize();
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  });

  $effect(() => {
    void presentation;
    void el;
    render();
  });

  onDestroy(() => { destroyed = true; renderGeneration++; renderRequest?.abort(); renderRequest = null; disposeChart(); });
</script>

<div class="hourly-strip">
  {#if icons.length === 0}
    <div class="hs-empty">—</div>
  {:else}
    <div class="hs-icons">
      {#each icons as row, i (i)}
        {@const condition = row.condition}
        <div class="hs-icon-col" title={condition.label} data-condition-basis={condition.basis}>
          <ForecastConditionIcon {condition} size="1.1rem" />
          {#if row.windLabel}<span class="hs-wind" title={row.windTitle}>{row.windLabel}</span>{/if}
          {#if row.rainLabel}
            <span class="hs-rain" data-testid="hour-rain-amount" style="color: {colors.rain}">{row.rainLabel}</span>
          {/if}
        </div>
      {/each}
    </div>
    {#if renderError}<div class="hs-empty" role="status">Chart unavailable</div>{/if}
    <div bind:this={el} class="hs-chart" style="height: {height}px;" hidden={renderError}></div>
  {/if}
</div>

<style>
  .hourly-strip {
    display: flex;
    flex-direction: column;
    height: 100%;
    min-height: 0;
  }
  .hs-empty {
    display: flex;
    align-items: center;
    justify-content: center;
    height: 100%;
    color: #8b93a1;
  }
  .hs-icons {
    display: flex;
    padding: 0 36px;
    flex: 0 0 auto;
  }
  .hs-icon-col {
    flex: 1;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 0.05rem;
    color: #c7cfd9;
  }
  .hs-rain, .hs-wind {
    font-size: 0.6rem;
    line-height: 1;
    white-space: nowrap;
    font-variant-numeric: tabular-nums;
  }
  .hs-chart {
    flex: 1;
    min-height: 0;
    width: 100%;
  }
</style>
