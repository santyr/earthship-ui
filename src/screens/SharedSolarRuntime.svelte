<script>
  import { presentationScope } from '../lib/presentation/state.js';
  import OhIcon from '../lib/ui/OhIcon.svelte';

  let { overview = false } = $props();
  const solarPresentation = presentationScope('shared-solar-runtime');
  const overviewPresentation = presentationScope('shared-overview-battery');
  const presentation = $derived(overview ? overviewPresentation : solarPresentation);
  const data = $derived($presentation.snapshot?.data);
  const runtime = $derived(overview ? data?.overviewBattery?.runtime : data?.solarRuntime);
  const capacity = $derived(data?.overviewBattery?.capacity);
  const dc = $derived(data?.overviewBattery?.dc);
</script>

<section class:overview aria-label={overview ? 'Battery metrics' : 'Battery runtime'} aria-live="polite">
  {#if overview}
    <article class="dc" style:background={dc?.background} style:color={dc?.color}>
      <h2>Battery voltage and current</h2>
      <strong class="soc" aria-label={`State of charge ${dc?.socLabel ?? 'unavailable'}`}>
        <span class:charging={dc?.charging} aria-hidden="true"><OhIcon icon={dc?.icon ?? 'iconify:mdi:battery-unknown'} /></span>
        {dc?.socLabel ?? '—'}
      </strong>
      <p>{dc?.title ?? 'Battery voltage and current unavailable'}</p>
    </article>
    <article>
      <h2>Remaining Capacity</h2>
      <strong style:color={capacity?.color}>{capacity?.label ?? 'Unavailable'}</strong>
    </article>
  {/if}
  <article>
    <h2 data-color={runtime?.emptyColor}>Runtime to Empty</h2>
    <strong>{runtime?.emptyLabel ?? 'Unavailable'}</strong>
    {#if runtime?.emptyDetail}<p>{runtime.emptyDetail}</p>{/if}
  </article>
  <article>
    <h2>Time to Full</h2>
    <strong>{runtime?.fullLabel ?? 'Completion unknown'}</strong>
  </article>
</section>

<style>
  section { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:.6rem; padding:.6rem; color:var(--text-primary,#e5e7eb); background:var(--surface,#151b24); min-height:100vh; box-sizing:border-box; }
  article { padding:.55rem .65rem; border:1px solid #64748b; border-radius:.4rem; }
  h2 { font-size:.9rem; margin:0 0 .25rem; }
  h2[data-color='red'] { color:#fca5a5; }
  h2[data-color='orange'] { color:#fdba74; }
  h2[data-color='green'] { color:#86efac; }
  p { margin:.25rem 0 0; font-size:.78rem; }
  .overview { grid-template-columns:1fr; gap:.25rem; padding:.35rem; }
  .overview article { display:grid; grid-template-columns:1fr auto; gap:.15rem .3rem; align-items:baseline; padding:.25rem .4rem; }
  .overview h2, .overview p { margin:0; }
  .overview p { grid-column:1 / -1; }
  .soc { display:flex; align-items:center; gap:.2rem; white-space:nowrap; }
  .dc p { font-variant-numeric:tabular-nums; }
  @media (prefers-reduced-motion: no-preference) {
    .charging { animation:flash 1.5s infinite; }
  }
  @keyframes flash { 50% { opacity:.4; } }
</style>
