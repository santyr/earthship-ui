<script>
  import { presentationScope } from '../presentation/state.js';
  import SolarDetail from './SolarDetail.svelte';

  let { field } = $props();
  let open = $state(false);
  const summary = presentationScope('solar-summary');
  const view = $derived($summary.snapshot?.status === 'available' ? $summary.snapshot.data : null);
</script>

{#if view?.[field]}
  <button class="solar" aria-haspopup="dialog" aria-label="Solar outlook · {view[field]} · {view.issue}"
    onclick={() => open = true}>{view[field]} <span aria-hidden="true">↗</span></button>
{/if}
{#if open}
  <SolarDetail showShades={field === 'shadeLabel'} dismiss={() => open = false} />
{/if}

<style>
  .solar {
    min-height: 44px;
    max-width: 10rem;
    padding: .25rem .55rem;
    align-self: flex-start;
    background: #152435;
    color: #c0e3fa;
    border-radius: .5rem;
    border: 1px solid #2c465c;
    font-size: .74rem;
    font-variant-numeric: tabular-nums;
    cursor: pointer;
  }
  .solar:hover { border-color: #83c6ea; }
  .solar:focus-visible { outline: 2px solid #bae4ff; }
</style>
