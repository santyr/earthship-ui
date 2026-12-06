<script>
  import { presentationScope } from '../lib/presentation/state.js';
  import PreparedSparkline from '../lib/ui/PreparedSparkline.svelte';

  const presentation = presentationScope('shared-overview-solar');
  const solar = $derived($presentation.snapshot?.data?.overviewSolar);
</script>

<section aria-label="Solar observations">
  <h2>Solar</h2>
  <strong style:color={solar?.powerColor}>{solar?.powerLabel ?? 'PV input unavailable'}</strong>
  <dl>
    <div><dt>Today</dt><dd>{solar?.todayLabel ?? '—'}</dd></div>
    <div><dt>Irradiance</dt><dd>{solar?.irradianceLabel ?? '—'}</dd></div>
  </dl>
  {#if solar?.trend}
    <div class="trend" role="img" aria-label="Historical PV input power over the past 24 hours">
      <PreparedSparkline presentation={solar.trend} color="#5ac8fa" />
    </div>
  {/if}
</section>

<style>
  section { box-sizing:border-box; min-height:100vh; padding:.55rem .7rem; background:var(--surface,#151b24); color:var(--text-primary,#e5e7eb); }
  h2 { margin:0 0 .2rem; font-size:.92rem; }
  dl { display:flex; gap:1rem; flex-wrap:wrap; margin:.35rem 0 0; font-size:.8rem; }
  dt { color:var(--text-secondary,#cbd5e1); }
  dd { margin:0; }
  .trend { height:2rem; margin-top:.3rem; }
</style>
