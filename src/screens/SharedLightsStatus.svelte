<script>
  import { presentationScope } from '../lib/presentation/state.js';

  const presentation = presentationScope('skylights');
  const lights = $derived($presentation.snapshot?.data);
</script>

<section aria-label="Living room lights status">
  <p role="status">{lights?.statusLabel ?? 'Skylights unavailable; awaiting current observations'}</p>
  <p>{lights?.circadian?.label ?? 'Circadian status unavailable'}</p>
  <p>{lights?.temperature?.label ?? 'White temperature unavailable'}</p>
</section>

<style>
  section { box-sizing:border-box; min-height:100vh; display:flex; flex-wrap:wrap; align-items:center;
    align-content:center; gap:.25rem 1rem; padding:.45rem .65rem;
    color:var(--text-primary,#e5e7eb); background:var(--surface,#151b24); }
  p { margin:0; font-size:.85rem; }
</style>
