<script>
  import { presentationScope } from '../lib/presentation/state.js';
  import OhIcon from '../lib/ui/OhIcon.svelte';
  import PreparedSparkline from '../lib/ui/PreparedSparkline.svelte';

  const presentation = presentationScope('shared-overview-weather');
  const weather = $derived($presentation.snapshot?.data?.overviewWeather);
</script>

<section aria-label="Local weather observations">
  {#if weather?.status || !weather}<p class="status" role="status">{weather?.status ?? 'Local weather station unavailable'}</p>{/if}
  <div class="cards">
    {#each weather?.cards ?? [] as card (card.title)}
      <article>
        <h2 data-color={card.color}>{#if card.icon}<span aria-hidden="true"><OhIcon icon={card.icon} /></span>{/if}{card.title}</h2>
        <strong>{card.label}</strong>
        {#if card.spark}<div class="spark"><PreparedSparkline presentation={card.spark} color="#7dd3fc" /></div>{/if}
        {#if card.detail}<p>{card.detail}</p>{/if}
        {#if card.extrema}<p>{card.extrema}</p>{/if}
      </article>
    {/each}
  </div>
</section>

<style>
  section { padding:.55rem; background:var(--surface,#151b24); color:var(--text-primary,#e5e7eb); min-height:100vh; box-sizing:border-box; }
  .cards { display:grid; grid-template-columns:repeat(6,minmax(0,1fr)); gap:.5rem; }
  article { grid-column:span 2; padding:.4rem .6rem; border:1px solid #64748b; border-radius:.4rem; }
  article:nth-child(-n+2) { grid-column:span 3; }
  h2 { font-size:.92rem; margin:0 0 .2rem; }
  h2 span { display:inline-block; width:1rem; height:1rem; margin-right:.35rem; vertical-align:middle; }
  h2[data-color='orange'] { color:#fdba74; }
  h2[data-color='red'] { color:#fca5a5; }
  h2[data-color='green'] { color:#86efac; }
  h2[data-color='blue'],h2[data-color='lightblue'] { color:#7dd3fc; }
  p { font-size:.8rem; margin:.2rem 0 0; }
  .status { margin:0 0 .35rem; }
  .spark { height:1.65rem; margin:.25rem 0; }
  @media (max-width:400px) { .cards { grid-template-columns:repeat(2,minmax(0,1fr)); } article, article:nth-child(-n+2) { grid-column:auto; } }
</style>
