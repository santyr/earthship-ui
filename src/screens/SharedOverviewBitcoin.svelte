<script>
  import { presentationScope } from '../lib/presentation/state.js';
  import HistoryChart from '../lib/ui/HistoryChart.svelte';
  import OhIcon from '../lib/ui/OhIcon.svelte';

  const presentation = presentationScope('shared-overview-bitcoin');
  const bitcoin = $derived($presentation.snapshot?.data?.overviewBitcoin);
</script>

<section aria-label="Bitcoin observations">
  <h2><span aria-hidden="true" style:color={bitcoin?.iconColor ?? '#F7931A'}><OhIcon icon="iconify:mdi:bitcoin" /></span> {bitcoin?.title ?? 'BTC'}</h2>
  <strong>{bitcoin?.priceLabel ?? '—'}</strong>
  {#if bitcoin?.feed?.label}
    <span class="status" role="status" title={bitcoin.feed.detail}>{bitcoin.feed.label}</span>
  {/if}
  <div class="trend"><HistoryChart chartId="overview-bitcoin" showPeriods={false} /></div>
</section>

<style>
  section { box-sizing:border-box; min-height:100vh; padding:.55rem .7rem; background:var(--surface,#151b24); color:var(--text-primary,#e5e7eb); }
  h2 { display:flex; align-items:center; gap:.35rem; margin:0 0 .2rem; font-size:.92rem; }
  .status { margin-inline-start:.5rem; font-size:.8rem; color:var(--text-secondary,#cbd5e1); }
  .trend { height:2.5rem; margin-top:.35rem; }
</style>
