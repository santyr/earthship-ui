<script>
  import {presentationScope, presentationScopeWithLegacy} from '../lib/presentation/state.js';
  import ForecastConditionIcon from '../lib/ui/ForecastConditionIcon.svelte';
  import ForecastHourlyDisclosure from '../lib/ui/ForecastHourlyDisclosure.svelte';
  import OhIcon from '../lib/ui/OhIcon.svelte';
  const presentation=presentationScopeWithLegacy('shared-weather-summary','shared-weather');
  const stationPresentation=presentationScope('station-status');
  const extremaPresentation=presentationScope('shared-weather-extrema');
  const astronomyPresentation=presentationScope('astronomy');
  const data=$derived($presentation.snapshot?.data);
  const view=$derived(data?.weather??{stateId:null,bundleId:null,weatherId:null,days:[]});
  const station=$derived($stationPresentation.snapshot?.data);
  const extrema=$derived($extremaPresentation.snapshot?.data?.weatherExtrema);
  const astronomy=$derived($astronomyPresentation.snapshot?.data?.mainUiAstronomy);
</script>
<section class="shared-weather" aria-label="Shared weather forecast" data-state-id={view.stateId} data-bundle-id={view.bundleId} data-weather-id={view.weatherId}>
  <section class="measured-weather" aria-label="Local weather measurements">
    <h2>Current Conditions</h2>
    {#if !station || station.visible}
      <p role="status">{station?.heading??'Local weather station unavailable'}</p>
      {#if station?.message}<p>{station.message}</p>{/if}
    {/if}
    {#if station?.mainUiConditions}
      <div class="observations">
        {#each station.mainUiConditions.conditions as card}
          <div class="reading"><h3 class={card.color}>{#if card.icon}<span aria-hidden="true"><OhIcon icon={card.icon} /></span>{/if}{card.title}</h3>
            <strong>{card.label}</strong>{#if card.subtitle}<p>{card.subtitle}</p>{/if}
          </div>
        {/each}
      </div>
    {/if}
    {#if extrema}
      <p class="extrema">Past 24 hours · {extrema.outdoor} · {extrema.indoor}</p>
    {/if}
    {#if station?.mainUiConditions}
      <h2>Wind &amp; Rain</h2>
      <div class="observations">
        {#each station.mainUiConditions.windRain as card}
          <div class="reading"><h3 class={card.color}>{#if card.icon}<span aria-hidden="true"><OhIcon icon={card.icon} /></span>{/if}{card.title}</h3>
            <strong>{card.label}</strong>{#if card.subtitle}<p>{card.subtitle}</p>{/if}
          </div>
        {/each}
      </div>
    {/if}
    <div class="feed-health">
      <h2>Feed Health</h2>
      <strong>{station?.feedHealth?.label??'Unavailable'}</strong>
      {#if station?.feedHealth}
        <p>{station.feedHealth.outdoor}</p>
        <p>{station.feedHealth.indoor}</p>
      {/if}
    </div>
  </section>
  <h1>Shared weather forecast</h1>
  {#if data?.lastForecastLabel}
    <p class="historical" role="status" title={data.lastForecastTitle}>{data.lastForecastLabel}</p>
  {/if}
  {#if view.days.length}
    <div class="days">
      {#each view.days as day (day.date)}
        <article>
          <h2><span role="img" aria-label={day.condition.label} title={day.condition.label}><ForecastConditionIcon condition={day.condition} /></span> {day.label} <small>{day.date}</small></h2>
          <strong>{day.temperatureLabel}</strong><p>{day.temperatureScopeLabel}</p>
          {#if day.wind}<p title={day.wind.title}>{day.wind.text}</p>{/if}
          {#if day.rainLabel}<p>{day.rainLabel}</p>{/if}
          <ForecastHourlyDisclosure hours={day.hours} hourlyScope={day.hourlyScope} date={day.date} bundleId={view.bundleId} />
        </article>
      {/each}
    </div>
    <p>UV forecast unavailable. Temperature extrema are forecasts of hourly points.</p>
    <p class="clock">{view.issueLabel}</p>
  {:else}
    <p role="status">Shared weather unavailable or expired.</p>
  {/if}
  <section class="astronomy" aria-label="Sun &amp; Moon">
    <h2>Sun &amp; Moon</h2>
    {#if astronomy?.length}
      <div class="observations">
        {#each astronomy as card}
          <div class="reading"><h3 class={card.color}>{#if card.icon}<span aria-hidden="true"><OhIcon icon={card.icon} /></span>{/if}{card.title}</h3>
            <strong>{card.label}</strong>{#if card.subtitle}<p>{card.subtitle}</p>{/if}
          </div>
        {/each}
      </div>
    {:else}
      <p>Astronomy unavailable.</p>
    {/if}
  </section>
</section>
<style>
  .shared-weather {padding:1rem;min-height:100vh;box-sizing:border-box;background:var(--surface,#151b24);color:var(--text-primary,#e5e7eb);font:1rem/1.4 system-ui,sans-serif;}
  h1 {font-size:1.1rem;margin:0 0 1rem;} h2 {font-size:.95rem;margin:0 0 .4rem;} small {display:block;font-size:.75rem;font-weight:400;}
  .days {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:1rem;} article {border:1px solid #64748b;border-radius:.4rem;padding:.7rem;min-width:0;}
  strong {font-size:1.1rem;} p {font-size:.8rem;} p {margin:.3rem 0;} .clock {overflow-wrap:anywhere;opacity:.8;}
  .historical {margin:0 0 .75rem;color:var(--warn,#fbbf24);}
  .measured-weather {margin-bottom:1.1rem;}
  .measured-weather > h2 {margin:.7rem 0;font-size:1.03rem;}
  .feed-health, .astronomy {margin-top:1rem;}
  .feed-health h2, .astronomy h2 {font-size:1.03rem;}
  .observations {display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:.6rem;}
  .reading {min-width:0;border:1px solid #64748b;border-radius:.4rem;padding:.5rem;}
  .reading h3 {font-size:.8rem;margin:0 0 .3rem;display:flex;align-items:center;gap:.35rem;}
  .reading strong {font-size:1rem;}
  .extrema {margin:.7rem 0;}
  .green {color:#22c55e;} .yellow {color:#eab308;} .orange {color:#f97316;} .lightblue {color:#7dd3fc;}
  .blue {color:#60a5fa;} .purple {color:#c084fc;} .red {color:#f87171;} .gray {color:#94a3b8;}
  @media(max-width:570px) {.observations{grid-template-columns:repeat(2,minmax(0,1fr));}}
  @media(max-width:650px){.days{grid-template-columns:repeat(2,minmax(0,1fr));}} @media(max-width:400px){.days{grid-template-columns:1fr;}}
</style>
