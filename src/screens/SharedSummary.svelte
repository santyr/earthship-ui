<script>
  import {presentationScope} from '../lib/presentation/state.js';
  const {showTemperature=false}=$props();
  const presentation=presentationScope('shared-summary');
  const temperaturePresentation=$derived(showTemperature?presentationScope('shared-temperature-difference'):null);
  const observationPresentation=$derived(showTemperature?presentationScope('shared-earthship-observations'):null);
  const view=$derived($presentation.snapshot?.data?.summary??{stateId:null,bundleId:null,available:false,suggestions:[]});
  const temperature=$derived($temperaturePresentation?.snapshot?.data?.temperatureDifference);
  const observations=$derived($observationPresentation?.snapshot?.data?.mainUiObservations);
  const buffer=$derived(observations?.thermalBuffer);
</script>

<section class="shared-summary" aria-label="Shared household forecast" data-state-id={view.stateId} data-bundle-id={view.bundleId}>
  <h1>Shared household forecast</h1>
  {#if showTemperature}
    <div class="measurements">
      <div class="temperature-difference">
        <h2>Indoor / outdoor difference</h2>
        <strong>{temperature?.label??'Unavailable'}</strong>
      </div>
      <div class="thermal-buffering">
        <h2>Thermal Buffering</h2>
        <strong class={buffer?.color}>{buffer?.label??'Unavailable'}</strong>
        {#if buffer?.detail}<small>{buffer.detail}</small>{/if}
      </div>
    </div>
  {/if}
  {#if view.available}
    <div class="values">
      <div><h2>Potential PV</h2><strong>{view.potentialLabel}</strong><small>Forecast horizon</small></div>
      <div><h2>Modeled captured PV</h2><strong>{view.capturedLabel}</strong><small>Forecast horizon</small></div>
      <div><h2>Forecast minimum SoC</h2><strong>{view.minimumSocLabel}</strong><small>Includes the original initial state</small></div>
      <div><h2>Hallway forecast</h2><strong>{view.hallwayLabel}</strong><small>Low / high</small></div>
    </div>
    {#if view.suggestions.length}<ul>{#each view.suggestions as text}<li>{text}</li>{/each}</ul>{/if}
    <p>Conditional forecasts. Shade and ventilation effects remain unqualified.</p>
    <p class="clock">{view.issueLabel}</p>
  {:else}
    <p role="status">Shared forecast unavailable or expired.</p>
  {/if}
  {#if showTemperature}
    <section class="zone-observations" aria-label="Temperature and humidity by zone">
      <h2>Temperature and humidity by zone</h2>
      {#if observations?.zones?.length}
        <div class="zone-readings">
          {#each observations.zones as zone (zone.label)}
            <div>
              <h3>{zone.label}</h3>
              <strong>{zone.temperatureLabel}</strong>
              {#if zone.temperatureTime}<small>{zone.temperatureTime}</small>{/if}
              <strong>{zone.humidityLabel}</strong>
              {#if zone.humidityTime}<small>{zone.humidityTime}</small>{/if}
            </div>
          {/each}
        </div>
        <div class="measurements">
          {#each [observations.mass, observations.glazing] as comparison (comparison.title)}
            <div>
              <h3>{comparison.title}</h3>
              <strong class={comparison.color}>{comparison.label}</strong>
              <small>{comparison.detail}</small>
            </div>
          {/each}
        </div>
      {:else}
        <p>Zone readings unavailable.</p>
      {/if}
    </section>
    <section class="circulation" aria-label="Greywater Circulation">
      <h2>Greywater Circulation</h2>
      <div class="measurements">
        <div><h3>South Planter Pump</h3><strong>{observations?.circulation?.pump??'Unavailable'}</strong>
          {#if observations?.circulation?.pumpDetail}<small>{observations.circulation.pumpDetail}</small>{/if}
        </div>
        <div><h3>Last Circulation</h3><strong>{observations?.circulation?.lastRun??'Unavailable'}</strong></div>
      </div>
    </section>
  {/if}
</section>

<style>
  .shared-summary { padding: 1rem; color: var(--text-primary, #e5e7eb); background: var(--surface, #151b24); min-height: 100vh; box-sizing: border-box; font: 1rem/1.4 system-ui, sans-serif; }
  h1 { font-size: 1.1rem; margin: 0 0 1rem; } h2 { font-size: .85rem; margin: 0 0 .3rem; font-weight: 500; }
  .values { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 1rem; }
  strong { display: block; font-size: 1.2rem; } small { display: block; font-size: .7rem; opacity: .8; }
  .measurements { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:1rem; margin-bottom:1rem; }
  .green { color:#22c55e; }
  .yellow { color:#eab308; }
  .orange { color:#f97316; }
  .lightblue { color:#7dd3fc; }
  .zone-observations, .circulation { margin-top:1rem; padding-top:.75rem; border-top:1px solid #64748b; }
  .zone-observations h2, .circulation h2 { font-size:1rem; }
  .zone-readings { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:1rem; margin:.75rem 0; }
  h3 { margin:0 0 .3rem; font-size:.85rem; font-weight:500; }
  .zone-readings small { margin-bottom:.4rem; }
  p, li { font-size: .8rem; } ul { padding-left: 1.25rem; } .clock { overflow-wrap: anywhere; opacity: .8; }
  @media(max-width: 650px) { .values { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
  @media(max-width: 420px) { .zone-readings { grid-template-columns:1fr; } }
</style>
