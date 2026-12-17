<script>
  import { onDestroy, tick } from 'svelte';
  import { currentRoute } from '../../routes.js';
  import { getEcharts } from '../charts/loadEcharts.js';
  import { weatherDetailRenderOption } from '../charts/preparedWeatherDetail.js';
  import { presentationScope } from '../presentation/state.js';
  import { closeWeatherDetail, weatherDetailStore } from '../weather/detailStore.js';
  import ForecastConditionIcon from './ForecastConditionIcon.svelte';
  import AtmosphericContext from './AtmosphericContext.svelte';
  import ProductionForecastDetails from './ProductionForecastDetails.svelte';
  import ForecastShadowDetails from './ForecastShadowDetails.svelte';
  import { observeElementSize } from './observeElementSize.js';
  import { colors } from './tokens.js';
  let shadowDetailsOpen = $state(false);
  let detailState = $state.raw(null), verificationState = $state.raw(null);
  const detail = $derived(detailState?.snapshot?.data?.date === $weatherDetailStore.date ? detailState.snapshot.data : null);
  const verification = $derived(verificationState?.snapshot?.data?.date === $weatherDetailStore.date ? verificationState.snapshot.data : null);
  const summary = $derived(detail?.summary ?? null);
  const warnings = $derived(detail?.warnings ?? []);
  const description = $derived(detail?.description ?? 'No hourly forecast periods are available.');
  const hourSignature = $derived(detail?.chartId ?? '');
  $effect(() => {
    const state = $weatherDetailStore;
    detailState = null;
    if (!state.open || !/^forecast-detail-[0-9]$/.test(state.detailScope ?? '')) return;
    return presentationScope(state.detailScope).subscribe(value => { detailState = value; });
  });
  $effect(() => {
    verificationState = null;
    if (!$weatherDetailStore.open || !shadowDetailsOpen || !detail?.verificationScope) return;
    return presentationScope(detail.verificationScope).subscribe(value => { verificationState = value; });
  });
  $effect(() => { if (!$weatherDetailStore.open) shadowDetailsOpen = false; });

  const TITLE_ID = 'weather-detail-modal-title';
  const DESCRIPTION_ID = 'weather-detail-modal-description';

  let panelEl = $state();
  let closeEl = $state();
  let chartEl = $state();
  let chart, chartRequest;
  let chartError = $state(false);
  let stopObserving = () => {};
  let observedOpenId = 0;
  let observedHourSignature = '';
  let routeAtOpen = null;
  let chartGeneration = 0;
  let bodyLocked = false;
  let priorBodyOverflow = '';
  let latestWidthPx = 0;
  function disposeChart() {
    chartRequest?.abort(); chartRequest = null; chartError = false;
    stopObserving();
    stopObserving = () => {};
    chart?.dispose();
    chart = null;
    latestWidthPx = 0;
  }

  function lockBody() {
    if (bodyLocked || typeof document === 'undefined') return;
    priorBodyOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    bodyLocked = true;
  }

  function restoreBody() {
    if (!bodyLocked || typeof document === 'undefined') return;
    document.body.style.overflow = priorBodyOverflow;
    bodyLocked = false;
  }

  function renderChart(widthPx) {
    if (!chart || widthPx <= 0) return;
    latestWidthPx = widthPx;
    if (!detail?.chart) return;
    chart.setOption(weatherDetailRenderOption(detail.chart, widthPx), true);
    chart.resize();
  }

  async function initializeChart(openId, signature) {
    const generation = ++chartGeneration;
    disposeChart();
    await tick();
    if (!$weatherDetailStore.open
      || $weatherDetailStore.openId !== openId
      || observedHourSignature !== signature
      || !chartEl
      || !detail?.chart) return;
    const request = new AbortController(); chartRequest = request;
    try {
      const echarts = await getEcharts({ signal: request.signal });
      if (generation !== chartGeneration || request.signal.aborted
        || !$weatherDetailStore.open || $weatherDetailStore.openId !== openId || !chartEl) return;
      chart = echarts.init(chartEl, null, { renderer: 'svg' });
      renderChart(chartEl.clientWidth || chartEl.parentElement?.clientWidth || 900);
      stopObserving = observeElementSize(chartEl, ({ width }) => {
        if (width > 0 && Math.abs(width - latestWidthPx) >= 8) renderChart(width);
        else chart?.resize();
      });
    } catch {
      if (generation === chartGeneration && !request.signal.aborted && $weatherDetailStore.open) {
        disposeChart(); chartError = true;
      }
    } finally { if (chartRequest === request) chartRequest = null; }
  }

  function finishClose() {
    chartGeneration += 1;
    disposeChart();
    restoreBody();
    routeAtOpen = null;
    observedHourSignature = '';
  }

  $effect(() => {
    const state = $weatherDetailStore;
    const route = $currentRoute;
    const signature = hourSignature;
    if (state.open && state.openId !== observedOpenId) {
      observedOpenId = state.openId;
      observedHourSignature = signature;
      routeAtOpen = route;
      lockBody();
      const openId = state.openId;
      tick().then(() => {
        if (!$weatherDetailStore.open || $weatherDetailStore.openId !== openId) return;
        closeEl?.focus();
        initializeChart(openId, signature);
      });
    } else if (state.open && routeAtOpen !== null && route !== routeAtOpen) {
      closeWeatherDetail();
    } else if (state.open && signature !== observedHourSignature) {
      observedHourSignature = signature;
      initializeChart(state.openId, signature);
    } else if (!state.open) {
      finishClose();
    }
  });

  function onBackdropClick(event) {
    if (event.target === event.currentTarget) closeWeatherDetail();
  }

  function onPanelKeydown(event) {
    if (event.key === 'Escape') {
      event.preventDefault();
      closeWeatherDetail();
      return;
    }
    if (event.key !== 'Tab') return;
    const focusable = [...panelEl.querySelectorAll(
      'button:not([disabled]), summary, select:not([disabled]), [href], [tabindex]:not([tabindex="-1"])',
    )].filter(element => !element.closest('details:not([open])') || element.matches('summary'));
    if (!focusable.length) return;
    const first = focusable[0];
    const last = focusable.at(-1);
    if (focusable.length === 1) {
      event.preventDefault();
      first.focus();
    } else if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  }

  onDestroy(() => {
    const state = $weatherDetailStore;
    chartGeneration += 1;
    disposeChart();
    restoreBody();
    if (state.open) {
      closeWeatherDetail();
    }
  });
</script>

{#if $weatherDetailStore.open}
  <!-- svelte-ignore a11y_click_events_have_key_events -->
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div class="weather-detail-backdrop" onclick={onBackdropClick}>
    <div
      bind:this={panelEl}
      class="weather-detail-panel"
      data-bundle-id={detailState?.snapshot?.provenance?.bundleId}
      data-weather-id={detailState?.snapshot?.provenance?.weatherId}
      role="dialog"
      aria-modal="true"
      aria-labelledby={TITLE_ID}
      aria-describedby={DESCRIPTION_ID}
      tabindex="-1"
      onkeydown={onPanelKeydown}
    >
      <header class="weather-detail-header">
        <div class="weather-detail-heading">
          <h2 id={TITLE_ID}>{detail?.title ?? `${$weatherDetailStore.label || 'Selected day'} Forecast`}</h2>
          {#if detailState?.snapshot?.status === 'stale' && detail}
            <div class="retained-forecast" role="status" title={detail.lastForecastTitle}>{detail.lastForecastLabel}</div>
          {/if}
          {#if summary}
            <p class="weather-detail-summary">
              <ForecastConditionIcon condition={summary.condition} size="1.15rem" />
              <span>{summary.condition.label}</span>
              <span>{summary.temperatureLabel}</span>
              {#if summary.wind}<span title={summary.wind.title}>{summary.wind.text}</span>{/if}
              {#if summary.rain.visible}<span>
                {#if summary.rain.probability}{summary.rain.probability} precip{/if}
                {#if summary.rain.amount}
                  <span data-testid="modal-day-rain-amount" style="color: {colors.rain}">{summary.rain.amount}</span>
                {:else if summary.rain.unavailable}<span>Precipitation unavailable</span>{/if}
                {#if summary.precipitationNote}<span title={summary.precipitationTitle}>{summary.precipitationNote}</span>{/if}
              </span>{/if}
              {#if summary.pvLabel}<span>{summary.pvLabel}</span>{/if}
            </p>
          {/if}
        </div>
        <button
          bind:this={closeEl}
          type="button"
          class="weather-detail-close"
          onclick={closeWeatherDetail}
          aria-label="Close weather detail"
        >×</button>
      </header>

      <p id={DESCRIPTION_ID} class="sr-only" aria-live="polite">{description}</p>

      <div class="weather-detail-warning" role={warnings.length > 0 ? 'status' : undefined}>
        {#each warnings as warning, index (warning)}
          {#if index > 0}<span aria-hidden="true"> · </span>{/if}
          <span>{warning}</span>
        {/each}
        {#if detail?.rawFallbackLabel}<div class="native-legend"><span>{detail.rawFallbackLabel}</span></div>{/if}
        {#if detail?.nativeRangeLabel}<div class="native-legend"><span>{detail.nativeRangeLabel}</span></div>{/if}
        <AtmosphericContext presentation={detail?.atmosphere ?? null} />
        <details class="forecast-verification" ontoggle={event => shadowDetailsOpen = event.currentTarget.open}>
          <summary>{detail?.verificationLabel ?? 'Forecast comparisons unavailable'}</summary>
          {#if shadowDetailsOpen}
            {#if verification?.kind === 'production'}<ProductionForecastDetails presentation={verification.presentation} />
            {:else if verification?.kind === 'shadow'}<ForecastShadowDetails presentation={verification.presentation} />
            {:else}<p role="status">Forecast comparisons unavailable</p>{/if}
          {/if}
        </details>
      </div>

      {#if !summary}
        <div class="weather-detail-unavailable">Hourly detail unavailable</div>
      {:else}
        <div class="weather-detail-content">
          <div class="weather-detail-hours">
            {#each detail.hours as hour (hour.at)}
              <div
                class="weather-detail-hour"
                data-testid={hour.missing ? "weather-detail-gap" : "weather-detail-hour"}
                aria-label={hour.ariaLabel}
              >
                <span class="hour-time">{hour.label}</span>
                {#if hour.missing}<span>Unavailable</span>{:else}
                <ForecastConditionIcon condition={hour.condition} />
                <span class="hour-temp">{hour.temperatureLabel}</span>
                {#if hour.rangeLabel}<span class="hour-range">{hour.rangeLabel}</span>{/if}
                {#if hour.medianLabel}<span class="hour-range">{hour.medianLabel}</span>{/if}
                {#if hour.precipitationLabel}<span class="hour-precip">{hour.precipitationLabel}</span>{/if}
                {#if hour.cloudLabel}<span class="hour-cloud">{hour.cloudLabel}</span>{/if}
                {#if hour.rainLabel}<span class="hour-rain" data-testid="modal-hour-rain-amount" style="color: {colors.rain}">{hour.rainLabel}</span>{/if}
                <span class="hour-radiation">{hour.radiationLabel}</span>
                <span class="hour-wind" title={hour.windTitle ?? undefined}>{hour.windLabel}</span>
                {/if}
              </div>
            {/each}
          </div>
          {#if detail.chart}
            {#if chartError}<div class="weather-detail-unavailable" role="status">Chart unavailable</div>{/if}
            <div bind:this={chartEl} class="weather-detail-chart" aria-hidden="true" hidden={chartError}></div>
          {:else}
            <div class="weather-detail-unavailable">Hourly detail unavailable</div>
          {/if}
        </div>
      {/if}
    </div>
  </div>
{/if}

<style>
  .weather-detail-backdrop {
    position: fixed;
    inset: 0;
    z-index: 210;
    box-sizing: border-box;
    padding: 1.25rem;
    display: grid;
    place-items: center;
    background: rgba(4, 6, 10, 0.86);
  }

  .weather-detail-panel {
    width: min(1160px, 100%);
    height: min(680px, 100%);
    min-width: 0;
    min-height: 0;
    overflow: hidden;
    box-sizing: border-box;
    padding: 1rem 1.25rem;
    display: grid;
    grid-template-rows: auto auto minmax(0, 1fr);
    background: #11151c;
    border: 1px solid #242b38;
    border-radius: 0.9rem;
    outline: none;
  }

  .weather-detail-header {
    min-width: 0;
    display: flex;
    align-items: flex-start;
    gap: 0.75rem;
  }

  .retained-forecast { color: #fbbf24; font-size: .75rem; }
  .forecast-verification {text-align:left;border-top:1px solid #273244;margin:.2rem 0;color:#cbd5e1;font-size:.73rem;}
  .forecast-verification summary {cursor:pointer;min-height:2.75rem;align-content:center;color:#93c5fd;}
  .forecast-verification summary:focus-visible {outline:2px solid #a78bfa;outline-offset:1px;}

  .weather-detail-heading {
    min-width: 0;
    flex: 1;
  }

  h2 {
    margin: 0;
    color: #e5e7eb;
    font-size: 1.05rem;
    font-weight: 650;
  }

  .weather-detail-summary {
    min-width: 0;
    margin: 0.3rem 0 0;
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.35rem 0.75rem;
    color: #9ca3af;
    font-size: 0.78rem;
    font-variant-numeric: tabular-nums;
  }

  .weather-detail-close {
    min-width: 44px;
    min-height: 44px;
    display: grid;
    place-items: center;
    padding: 0;
    border: 0;
    background: transparent;
    color: #8b93a1;
    font: inherit;
    font-size: 1.5rem;
    line-height: 1;
    cursor: pointer;
  }

  .weather-detail-close:hover,
  .weather-detail-close:focus-visible {
    color: #e5e7eb;
    outline: 1px solid #8b5cf6;
    outline-offset: 2px;
  }

  .weather-detail-warning {
    min-height: 1.4rem;
    padding: 0.2rem 0;
    color: #fbbf24;
    font-size: 0.76rem;
    text-align: center;
  }

  .weather-detail-content {
    min-width: 0;
    min-height: 0;
    overflow: hidden;
    display: grid;
    grid-template-rows: minmax(6.5rem, auto) minmax(0, 1fr);
  }

  .weather-detail-hours {
    min-width: 0;
    display: grid;
    grid-template-columns: repeat(12, minmax(0, 1fr));
    border-block: 1px solid #242b38;
  }

  .weather-detail-hour {
    min-width: 0;
    padding: 0.45rem 0.18rem;
    display: grid;
    place-items: center;
    gap: 0.12rem;
    color: #9ca3af;
    font-size: 0.66rem;
    font-variant-numeric: tabular-nums;
  }

  .weather-detail-hour + .weather-detail-hour {
    border-left: 1px solid #1d2430;
  }

  .hour-time {
    color: #d1d5db;
    font-size: 0.72rem;
    font-weight: 650;
  }

  .hour-temp { color: #f59e0b; }
  .hour-range { color: #c4b5fd; text-align: center; overflow-wrap: anywhere; }
  .native-legend { display: flex; flex-wrap: wrap; justify-content: center; gap: 0.15rem 0.7rem; color: #c4b5fd; }
  .native-legend > span:first-child { flex-basis: 100%; font-weight: 600; }
  .hour-precip { color: #38bdf8; }
  .hour-rain { font-size: 0.6rem; }
  .hour-radiation { color: #fbbf24; }
  .hour-wind { color: #22d3ee; }

  .weather-detail-chart {
    width: 100%;
    min-width: 0;
    min-height: 0;
  }

  .weather-detail-unavailable {
    min-height: 0;
    display: grid;
    place-items: center;
    color: #8b93a1;
    font-size: 0.95rem;
  }

  .sr-only {
    position: absolute;
    width: 1px;
    height: 1px;
    padding: 0;
    margin: -1px;
    overflow: hidden;
    clip: rect(0, 0, 0, 0);
    white-space: nowrap;
    border: 0;
  }

  @media (max-height: 720px) {
    .weather-detail-backdrop { padding: 0.75rem; }
    .weather-detail-panel { padding: 0.75rem 1rem; }
    .weather-detail-content { grid-template-rows: minmax(5.75rem, auto) minmax(0, 1fr); }
    .weather-detail-hour { padding-block: 0.25rem; }
  }
</style>
