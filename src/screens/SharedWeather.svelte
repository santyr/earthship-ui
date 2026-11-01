<script>
  import {operationalHouseholdState,householdStateClock} from '../lib/household/stateMode.js';
  import {sharedWeatherSummary} from '../lib/household/sharedWeatherSummary.js';
  const view = $derived(sharedWeatherSummary($operationalHouseholdState, $householdStateClock));
  const number = (value, suffix, digits=1) => value === null || value === undefined ? 'Unavailable' : `${value.toFixed(digits)}${suffix}`;
</script>
<section class="shared-weather" aria-label="Shared weather forecast" data-state-id={view.stateId} data-bundle-id={view.bundleId} data-weather-id={view.weatherId}>
  <h1>Shared weather forecast</h1>
  {#if view.days.length}
    <div class="days">
      {#each view.days as day}
        <article>
          <h2>{day.label} <small>{day.date}</small></h2>
          <strong>{number(day.summary.highF, '°F')} / {number(day.summary.lowF, '°F')}</strong>
          <p>{day.summary.temperatureScope === 'remaining' ? 'Remaining-day' : 'Forecast day'} high / low</p>
          <p>Precipitation: {number(day.summary.precipSumIn, ' in', 2)}{day.summary.precipitationScope === 'remaining' ? ' (remaining)' : ''}</p>
          <p>Precipitation probability: {number(day.summary.precipPct, '%', 0)}</p>
          <details><summary>Hourly forecast</summary>
            {#each day.hours as hour}<p>{new Date(hour.atMs).toLocaleTimeString('en-US',{timeZone:'America/Denver',hour:'numeric',minute:'2-digit',timeZoneName:'short'})}: {number(hour.tempF,'°F')} · rain {number(hour.precipIn,' in',2)} · wind {number(hour.windMph,' mph')}</p>{/each}
          </details>
        </article>
      {/each}
    </div>
    <p>UV forecast unavailable. Temperature extrema are forecasts of hourly points.</p>
    <p class="clock">Issued {view.issuedAt} · Valid until {view.validUntil}</p>
  {:else}
    <p role="status">Shared weather unavailable or expired.</p>
  {/if}
</section>
<style>
  .shared-weather {padding:1rem;min-height:100vh;box-sizing:border-box;background:var(--surface,#151b24);color:var(--text-primary,#e5e7eb);font:1rem/1.4 system-ui,sans-serif;}
  h1 {font-size:1.1rem;margin:0 0 1rem;} h2 {font-size:.95rem;margin:0 0 .4rem;} small {display:block;font-size:.75rem;font-weight:400;}
  .days {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:1rem;} article {border:1px solid #64748b;border-radius:.4rem;padding:.7rem;min-width:0;}
  strong {font-size:1.1rem;} p,summary {font-size:.8rem;} p {margin:.3rem 0;} .clock {overflow-wrap:anywhere;opacity:.8;}
  @media(max-width:650px){.days{grid-template-columns:repeat(2,minmax(0,1fr));}} @media(max-width:400px){.days{grid-template-columns:1fr;}}
</style>
