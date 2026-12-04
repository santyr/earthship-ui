<script>
  import { onMount } from 'svelte';
  import { fetchPreparedChart } from '../lib/presentation/chartTransport.js';
  import PreparedSparkline from '../lib/ui/PreparedSparkline.svelte';

  // The server supplies immutable chart series, which the renderer must be able to clone.
  let region, cards = $state.raw([]), telemetry = $state([]), batteryHealth = $state(null), status = $state('Loading history…');

  onMount(() => {
    let active = false, visible = false, request, refresh, expiry, timeout, displayId;
    function withdraw(message) {
      displayId = null;
      cards = [];
      telemetry = [];
      batteryHealth = null;
      status = message;
    }
    function stop(message) {
      active = false;
      request?.abort(); request = null;
      clearTimeout(refresh); clearTimeout(expiry); clearTimeout(timeout);
      withdraw(message);
    }
    async function load() {
      if (!active || request) return;
      const controller = request = new AbortController();
      timeout = setTimeout(() => controller.abort(), 10000);
      try {
        const result = await fetchPreparedChart({ kind: 'solar', chart: 'solar-diagnostics', hours: 24, width: 320, signal: controller.signal });
        if (request !== controller || controller.signal.aborted || !active) return;
        if (displayId !== result.displayId) {
          displayId = result.displayId;
          cards = result.data.cards;
          telemetry = result.data.telemetry ?? [];
          batteryHealth = result.data.batteryHealth;
          status = cards.length ? '' : 'History unavailable';
        }
        clearTimeout(expiry);
        expiry = setTimeout(() => withdraw('History unavailable'), result.leaseMs);
        refresh = setTimeout(load, Math.max(500, result.leaseMs - 1000));
      } catch {
        if (request !== controller || !active) return;
        if (!cards.length) status = 'History unavailable';
        refresh = setTimeout(load, 5000);
      } finally {
        if (request === controller) { clearTimeout(timeout); request = null; }
      }
    }
    function reconcile() {
      const next = visible && !document.hidden;
      if (next === active) return;
      if (!next) { stop('History paused'); return; }
      active = true;
      status = 'Loading history…';
      void load();
    }
    const observer = new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; reconcile(); });
    observer.observe(region);
    document.addEventListener('visibilitychange', reconcile);
    return () => {
      observer.disconnect();
      document.removeEventListener('visibilitychange', reconcile);
      stop('History paused');
    };
  });
</script>

<section bind:this={region} aria-label="Recorded Solar trends">
  {#if status}<p role="status">{status}</p>{/if}
  {#if batteryHealth}
    <p class="health" data-tone={batteryHealth.color} style:background={batteryHealth.background}>
      <strong>BMS health {batteryHealth.label}</strong> <span>{batteryHealth.detail}</span>
    </p>
  {/if}
  <div class="trends">
    {#each cards as card (card.item)}
      <article>
        <h2>{card.title}</h2>
        {#if card.measurement}
          <strong data-tone={card.measurement.color}>{card.measurement.label}</strong>
          {#if card.measurement.detail}<p>{card.measurement.detail}</p>{/if}
        {/if}
        {#if card.trend}
          <div class="chart" role="img" aria-label={card.trend.title}>
            <PreparedSparkline presentation={card.trend} color="#5ac8fa" />
          </div>
        {:else}<p>{card.statusLabel}</p>{/if}
      </article>
    {/each}
  </div>
  {#if telemetry.length}
    <div class="trends telemetry">
      {#each telemetry as card (card.title)}
        <article style:background={card.background}>
          <h2>{card.title}</h2>
          <strong data-tone={card.color}>{card.label}</strong>
          {#if card.detail}<p>{card.detail}</p>{/if}
        </article>
      {/each}
    </div>
  {/if}
</section>

<style>
  section { box-sizing:border-box; min-height:100vh; padding:.5rem; color:var(--text-primary,#e5e7eb); background:var(--surface,#151b24); }
  .trends { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:.45rem; }
  .telemetry { margin-top:.45rem; }
  article { min-width:0; padding:.4rem .5rem; border:1px solid #64748b; border-radius:.4rem; }
  h2 { font-size:.9rem; margin:0 0 .25rem; }
  p { margin:.2rem 0; font-size:.8rem; }
  .health { padding:.25rem .4rem; border-radius:.4rem; }
  .health span { padding-inline-start:.4rem; }
  [data-tone='green'], [data-tone='#22c55e'] { color:#86efac; }
  [data-tone='blue'], [data-tone='lightblue'] { color:#7dd3fc; }
  [data-tone='orange'], [data-tone='deeporange'], [data-tone='#f97316'] { color:#fdba74; }
  [data-tone='red'], [data-tone='#ef4444'] { color:#fca5a5; }
  [data-tone='yellow'], [data-tone='#eab308'] { color:#fde047; }
  [data-tone='teal'] { color:#5eead4; }
  [data-tone='white'] { color:white; }
  .chart { height:2rem; }
  @media (max-width:600px) { .trends { grid-template-columns:repeat(2,minmax(0,1fr)); } }
</style>
