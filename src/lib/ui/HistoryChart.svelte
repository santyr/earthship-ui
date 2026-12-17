<script>
  import { onMount, tick, untrack } from 'svelte';
  import { getEcharts } from '../charts/loadEcharts.js';
  import { preparedHistoryOption } from '../charts/preparedHistory.js';
  import { ChartResponseError, fetchPreparedChart } from '../presentation/chartTransport.js';
  import { observeElementSize } from './observeElementSize.js';

  let { chartId, initialHours = 24, showPeriods = true, kind = 'inline', onPresentation = () => {} } = $props();
  const periods = [{ hours: 4, label: '4h' }, { hours: 24, label: '24h' }, { hours: 168, label: '7d' }, { hours: 720, label: '30d' }];
  let activeHours = $state(untrack(() => initialHours));
  let el, chart, controller, refresh, lease = null, timeout, resizeTimer;
  let generation = 0, mounted = false, width = 320;
  let state = $state('loading');
  let description = $state('History chart');
  let warning = $state('');
  let lastDisplayId = null;

  function cancel(preserveLease = false) {
    generation++;
    controller?.abort(); controller = null;
    clearTimeout(refresh); clearTimeout(timeout);
    if (!preserveLease) { clearTimeout(lease); lease = null; }
  }
  function withdraw(nextState = 'unavailable') {
    clearTimeout(lease); lease = null;
    state = nextState; lastDisplayId = null;
    warning = ''; onPresentation(null);
    chart?.dispose(); chart = null;
  }
  async function load() {
    cancel(true);
    if (!mounted || document.hidden) { cancel(); withdraw('hidden'); return; }
    const current = generation, request = new AbortController();
    controller = request;
    // A pending refresh does not extend the prior server lease.
    if (!chart) state = 'loading';
    timeout = setTimeout(() => request.abort(), 10000);
    let receivedPresentation = false;
    try {
      const result = await fetchPreparedChart({ chart: chartId, hours: activeHours, width, kind, signal: request.signal });
      if (current !== generation || !mounted || request.signal.aborted) return;
      receivedPresentation = true;
      const remaining = result.leaseMs;
      if (!Number.isFinite(remaining) || remaining <= 0 || remaining > 30000) throw Error('Chart lease expired');
      clearTimeout(lease);
      lease = setTimeout(() => { cancel(); withdraw(); if (mounted && !document.hidden) refresh = setTimeout(load, 1000); }, remaining);
      state = result.data.state;
      description = result.data.description || result.data.candleDescription || result.data.extremaDescription || 'History chart';
      warning = result.data.errorsLabel || '';
      onPresentation(result.data);
      if ((state === 'ready' || state === 'partial-error') && result.displayId !== lastDisplayId) {
        await tick();
        const echarts = await getEcharts({ signal: request.signal });
        if (current !== generation || !mounted || request.signal.aborted) return;
        if (!chart) chart = echarts.init(el, null, { renderer: 'svg' });
        chart.setOption(preparedHistoryOption(result.data), true);
        lastDisplayId = result.displayId;
      }
      if (state === 'empty' || state === 'error') { chart?.dispose(); chart = null; lastDisplayId = null; }
      refresh = setTimeout(load, Math.min(15000, remaining));
    } catch (error) {
      if (current !== generation || !mounted) return;
      // Keep a displayed chart only for the remainder of its original server lease.
      if (receivedPresentation || error instanceof ChartResponseError || !chart || lease === null) withdraw();
      refresh = setTimeout(load, 5000);
    } finally {
      if (current === generation) { clearTimeout(timeout); controller = null; }
    }
  }
  function selectPeriod(hours) { if (hours !== activeHours) { activeHours = hours; withdraw('loading'); void load(); } }
  onMount(() => {
    mounted = true;
    const parent = el.parentElement;
    let stopObserving;
    const sizeChanged = ({ width: measured }) => {
      const next = Math.max(1, Math.min(2048, Math.round(measured)));
      chart?.resize();
      if (measured > 0 && Math.abs(next - width) >= 8) {
        width = next; clearTimeout(resizeTimer); resizeTimer = setTimeout(load, 150);
      }
    };
    function stopResize() {
      clearTimeout(resizeTimer);
      stopObserving?.();
      stopObserving = null;
    }
    function visible() {
      if (document.hidden) {
        stopResize();
        cancel();
        withdraw('hidden');
        return;
      }
      if (!stopObserving) {
        width = Math.max(1, Math.min(2048, Math.round(parent?.clientWidth || 320)));
        stopObserving = observeElementSize(parent, sizeChanged);
      }
      void load();
    }
    document.addEventListener('visibilitychange', visible);
    visible();
    return () => {
      mounted = false; cancel(); stopResize();
      document.removeEventListener('visibilitychange', visible); withdraw();
    };
  });
</script>

<div class="history-chart">
  {#if showPeriods}
  <div class="hc-periods" class:chart-periods={kind === 'modal'} role="group" aria-label="History period">
    {#each periods as period (period.hours)}
      <button type="button" class="hc-period-btn" class:chart-period-btn={kind === 'modal'} class:active={activeHours === period.hours}
        aria-pressed={activeHours === period.hours} onclick={() => selectPeriod(period.hours)}>{period.label}</button>
    {/each}
  </div>
  {/if}
  <div class="hc-content">
    {#if state !== 'ready' && state !== 'partial-error'}
      <div class="hc-message" class:hc-error={state === 'unavailable' || state === 'error'} role="status">
        {state === 'loading' ? 'Loading…' : state === 'empty' ? 'No data' : state === 'hidden' ? 'Chart paused' : 'History unavailable'}
      </div>
    {/if}
    {#if state === 'partial-error' && warning}<div class="hc-warning" role="status">{warning}</div>{/if}
    <div bind:this={el} class="hc-canvas" class:chart-canvas={kind === 'modal'} hidden={state !== 'ready' && state !== 'partial-error'} role="img" aria-label={description}></div>
  </div>
</div>

<style>
  .hc-warning { color: #f59e0b; font-size: 0.8rem; padding: 0.2rem; }
  .history-chart {
    width: 100%;
    height: 100%;
    min-width: 0;
    min-height: 0;
    display: flex;
    flex-direction: column;
    gap: 0.35rem;
    overflow: hidden;
  }
  .hc-periods {
    display: flex;
    gap: 0.3rem;
    flex: 0 0 auto;
  }
  .hc-period-btn {
    background: #161b24;
    border: 1px solid #1c2230;
    color: #8b93a1;
    font-size: 0.68rem;
    font-weight: 600;
    letter-spacing: 0.02em;
    padding: 0.3rem 0.6rem;
    min-width: 2.75rem;
    min-height: 2.75rem;
    border-radius: 999px;
    cursor: pointer;
    font-variant-numeric: tabular-nums;
    -webkit-tap-highlight-color: transparent;
  }
  .hc-period-btn.active {
    background: #1c2230;
    color: #e6edf3;
    border-color: #2a3242;
  }
  .hc-period-btn:hover { color: #e6edf3; }
  .hc-content {
    flex: 1;
    min-height: 0;
    min-width: 0;
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }
  .hc-canvas {
    width: 100%;
    flex: 1;
    min-height: 0;
  }
  .hc-message {
    display: flex;
    flex-direction: column;
    gap: 0.3rem;
    align-items: center;
    justify-content: center;
    height: 100%;
    min-height: 3rem;
    color: #8b93a1;
    font-size: 0.85rem;
  }
  .hc-error { color: #fca5a5; }
</style>
