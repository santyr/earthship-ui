<script>
  import { presentationScope } from '../lib/presentation/state.js';
  import OhIcon from '../lib/ui/OhIcon.svelte';

  const presentation = presentationScope('shared-overview-fountain');
  const fountain = $derived($presentation.snapshot?.data?.overviewFountain);
</script>

<section aria-label="Fountain status" data-tone={fountain?.color ?? 'amber'}>
  <span aria-hidden="true"><OhIcon icon="iconify:mdi:fountain" size="1.2rem" /></span>
  <div>
    <h1>Fountain · {fountain?.label ?? 'Unavailable'}</h1>
    {#if fountain?.detail}<p>{fountain.detail}</p>{/if}
  </div>
</section>

<style>
  section { box-sizing:border-box; min-height:100vh; display:flex; align-items:center; gap:.6rem;
    padding:.45rem .65rem; color:var(--text-primary,#e5e7eb); background:var(--surface,#151b24); }
  section[data-tone='blue'] span { color:#7dd3fc; }
  section[data-tone='amber'] span { color:#f59e0b; }
  h1 { margin:0; font-size:1rem; }
  p { margin:.15rem 0 0; font-size:.8rem; }
</style>
