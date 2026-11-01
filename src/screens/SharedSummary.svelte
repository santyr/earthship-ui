<script>
  import {operationalHouseholdState,householdStateClock} from '../lib/household/stateMode.js';
  import {sharedSummary} from '../lib/household/sharedSummary.js';
  const view = $derived(sharedSummary($operationalHouseholdState, $householdStateClock));
  const number = (value, suffix) => value === null ? 'Unavailable' : `${value.toFixed(1)}${suffix}`;
</script>

<section class="shared-summary" aria-label="Shared household forecast" data-state-id={view.stateId} data-bundle-id={view.bundleId}>
  <h1>Shared household forecast</h1>
  {#if view.available}
    <div class="values">
      <div><h2>Potential PV</h2><strong>{number(view.potentialPvKwh, ' kWh')}</strong><small>Forecast horizon</small></div>
      <div><h2>Modeled captured PV</h2><strong>{number(view.capturedPvKwh, ' kWh')}</strong><small>Forecast horizon</small></div>
      <div><h2>Forecast minimum SoC</h2><strong>{number(view.minimumSocPct, '%')}</strong><small>Includes the original initial state</small></div>
      <div><h2>Hallway forecast</h2><strong>{number(view.hallwayLowF, '°F')} / {number(view.hallwayHighF, '°F')}</strong><small>Low / high</small></div>
    </div>
    {#if view.suggestions.length}<ul>{#each view.suggestions as text}<li>{text}</li>{/each}</ul>{/if}
    <p>Conditional forecasts. Shade and ventilation effects remain unqualified.</p>
    <p class="clock">Issued {view.issuedAt} · Valid until {view.validUntil}</p>
  {:else}
    <p role="status">Shared forecast unavailable or expired.</p>
  {/if}
</section>

<style>
  .shared-summary { padding: 1rem; color: var(--text-primary, #e5e7eb); background: var(--surface, #151b24); min-height: 100vh; box-sizing: border-box; font: 1rem/1.4 system-ui, sans-serif; }
  h1 { font-size: 1.1rem; margin: 0 0 1rem; } h2 { font-size: .85rem; margin: 0 0 .3rem; font-weight: 500; }
  .values { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 1rem; }
  strong { display: block; font-size: 1.2rem; } small { display: block; font-size: .7rem; opacity: .8; }
  p, li { font-size: .8rem; } ul { padding-left: 1.25rem; } .clock { overflow-wrap: anywhere; opacity: .8; }
  @media(max-width: 650px) { .values { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
</style>
