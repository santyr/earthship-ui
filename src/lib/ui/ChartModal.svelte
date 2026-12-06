<script>
  import { onDestroy, tick } from 'svelte';
  import { chartStore, closeChart } from './chartStore.js';
  import HistoryChart from './HistoryChart.svelte';
  const TITLE_ID = 'history-chart-modal-title';
  const DESCRIPTION_ID = 'history-chart-modal-description';
  let panelEl = $state();
  let presentation = $state.raw(null);
  let observedOpenId = 0;
  $effect(() => {
    const state = $chartStore;
    if (!state.open) { presentation = null; return; }
    if (state.openId === observedOpenId) return;
    observedOpenId = state.openId;
    presentation = null;
    const id = state.openId;
    tick().then(() => {
      if ($chartStore.open && $chartStore.openId === id) panelEl?.querySelector('[aria-pressed="true"]')?.focus();
    });
  });
  function onBackdropClick(event) { if (event.target === event.currentTarget) closeChart(); }
  function onPanelKeydown(event) {
    if (event.key === 'Escape') { event.preventDefault(); closeChart(); return; }
    if (event.key !== 'Tab') return;
    const focusable = [...panelEl.querySelectorAll('button:not([disabled]), [href], [tabindex]:not([tabindex="-1"])')];
    if (!focusable.length) return;
    const first = focusable[0], last = focusable.at(-1);
    if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
    else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
  }
  onDestroy(() => { if ($chartStore.open) closeChart(); });
</script>

{#if $chartStore.open}
  <!-- svelte-ignore a11y_click_events_have_key_events -->
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div class="chart-backdrop" onclick={onBackdropClick}>
    <div bind:this={panelEl} class="chart-panel" role="dialog" aria-modal="true"
      aria-labelledby={TITLE_ID} aria-describedby={DESCRIPTION_ID} tabindex="-1" onkeydown={onPanelKeydown}>
      <div class="chart-header">
        <h2 id={TITLE_ID} class="chart-title">{presentation?.title ?? 'History'}</h2>
        <button type="button" class="chart-close" onclick={closeChart} aria-label="Close chart">×</button>
      </div>
      <p id={DESCRIPTION_ID} class="sr-only" aria-live="polite">{presentation?.description ?? 'History loading or unavailable.'}</p>
      {#if presentation?.dailySummary || presentation?.forecastSummary}
        <p class="chart-summary" role="status">{[presentation.dailySummary, presentation.forecastSummary].filter(Boolean).join(' · ')}</p>
      {/if}
      <div class="chart-body">
        {#key $chartStore.openId}
          <HistoryChart kind="modal" chartId={$chartStore.chart} initialHours={$chartStore.initialHours}
            onPresentation={(data) => { presentation = data; }} />
        {/key}
      </div>
    </div>
  </div>
{/if}

<style>
  .chart-summary { margin: 0; padding: 0.4rem 0; color: #cbd5e1; font-size: 0.85rem; }
  .chart-backdrop { position: fixed; inset: 0; background: rgba(4,6,10,0.82); z-index: 200; display: flex; align-items: center; justify-content: center; padding: 2rem; box-sizing: border-box; }
  .chart-panel { background: #11151c; border: 1px solid #1c2230; border-radius: 0.9rem; width: min(1100px,100%); height: min(640px,100%); display: flex; flex-direction: column; box-sizing: border-box; padding: 1rem 1.25rem; min-width: 0; overflow: hidden; outline: none; }
  .chart-header { display: flex; align-items: center; gap: 0.75rem; margin-bottom: 0.5rem; }
  .chart-title { margin: 0; font-size: 1rem; font-weight: 600; color: #e5e7eb; flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .chart-close { min-width: 44px; min-height: 44px; display: grid; place-items: center; background: transparent; border: none; color: #8b93a1; font-size: 1.5rem; line-height: 1; cursor: pointer; padding: 0; }
  .chart-close:hover { color: #e5e7eb; }
  .chart-body { flex: 1; min-height: 0; min-width: 0; overflow: hidden; display: flex; flex-direction: column; }
  .sr-only { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0,0,0,0); white-space: nowrap; border: 0; }
  @media (max-height: 720px) { .chart-backdrop { padding: 1rem; } .chart-panel { padding: 0.75rem 1rem; } }
</style>
