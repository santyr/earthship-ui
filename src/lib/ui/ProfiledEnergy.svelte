<script>
  import Tile from './Tile.svelte';
  import PvPotentialAccuracy from './PvPotentialAccuracy.svelte';
  import { presentationScope } from '../presentation/state.js';
  const presentation = presentationScope('profiled-energy');
  const data = $derived($presentation.snapshot?.data);
  const forecast = $derived(data?.forecast), report = $derived(data?.report);
  const calibrated = $derived(data?.calibrated), calibratedReport = $derived(data?.calibratedReport);
  let selectedHour = $state(1);
  const selected = $derived(forecast?.hours?.[selectedHour]);
</script>

<section class="profiled-energy" aria-label="Learned AC demand and storage comparisons">
  <Tile label="Learned AC demand">
    {#if calibrated?.load_status === 'projected'}
      {#if calibrated.expired}<p class="notice">Calibrated forecast is stale</p>{/if}
      <p>Next 24 hours: {calibrated.load_total_ac_kwh} learned AC demand.</p>
      <svg viewBox="0 0 710 215" role="img" aria-label="Next 24 hour learned household AC demand">
        <text x="5" y="20">Watts</text>
        <line x1="42" y1="180" x2="666" y2="180" class="axis" />
        <polyline points={calibrated.loadLine} class="learned" />
        <text x="42" y="205">{calibrated.issued_at}</text><text x="666" y="205" text-anchor="end">{calibrated.endLabel}</text>
      </svg>
      <p>Training data through {calibrated.load_trained_through}. Issued {calibrated.issued_at}.</p>
      <p>Forecast uncertainty has not been calibrated.</p>
    {:else if forecast?.status === 'conditional'}
      {#if forecast.expired}<p class="notice">Demand forecast is stale</p>{/if}
      <p>Next 24 hours: {forecast.total_ac_kwh} AC demand. Current-load comparison holds {forecast.current_ac_w} W constant.</p>
      <svg viewBox="0 0 710 215" role="img" aria-label="Next 24 hour learned AC load and current-load persistence">
        <text x="5" y="20">Watts</text><text x="5" y="40">{forecast.maxLoadLabel}</text><text x="14" y="180">0</text>
        <line x1="42" y1="180" x2="666" y2="180" class="axis" />
        <polyline points={forecast.loadLine} class="learned" />
        <polyline points={forecast.constantLoadLine} class="reference" />
        <text x="42" y="205">{forecast.issued_at}</text><text x="666" y="205" text-anchor="end">{forecast.endLabel}</text>
      </svg>
      <p class="legend"><span>— Learned profile</span> <span>┄ Current load held constant</span></p>
      <label class="hour">Forecast hour <input aria-label="Demand forecast hour" type="range" min="1" max="24" step="1" bind:value={selectedHour} /></label>
      {#if selected}<p>{selected}</p>{/if}
      <p>Training data through {forecast.trained_through}. Issued {forecast.issued_at}.</p>
      <p>The observed range describes training data. Forecast uncertainty has not been calibrated.</p>
    {:else if forecast?.reason === 'load_model_expired'}<p>Load model is stale; waiting for the next daily refresh.</p>
    {:else}<p>Hourly demand profile is collecting. The existing solar and battery forecast remains available above.</p>{/if}
    <p>Based on inverter AC output. Battery charging and DC solar-system loads remain separate.</p>
  </Tile>
  <Tile label="Learned-load storage scenario">
    {#if calibrated?.status === 'projected_provisional_calibrated_potential'}
      {#if calibrated.expired}<p class="notice">Calibrated forecast is stale</p>{/if}
      {#if calibrated.nativeComponents}
        <p>Next 24 hours PV potential: {calibrated.calibrated_potential_kwh} from native solar components; {calibrated.raw_potential_kwh} before the electrical correction.</p>
        <p>{calibrated.source_support.native_hours} native component source intervals; {calibrated.source_support.fallback_hours} raw fallback source intervals. {calibrated.calibrationExplanation}</p>
      {:else}<p>Next 24 hours PV potential: {calibrated.calibrated_potential_kwh} with the empirical correction; {calibrated.raw_potential_kwh} from raw physics.</p>{/if}
      {#if calibrated.profiled_storage_status === 'conditional_nominal_simulation'}
        <p>Modeled PV capture with learned demand: {calibrated.profiled_captured_pv_kwh}.</p>
        <svg viewBox="0 0 710 215" role="img" aria-label="Battery SoC with calibrated and uncalibrated PV">
          <text x="5" y="20">SoC</text><text x="5" y="40">100%</text><text x="8" y="180">0%</text>
          <line x1="42" y1="180" x2="666" y2="180" class="axis" />
          <polyline points={calibrated.socLine} class="learned" />
          <polyline points={calibrated.rawSocLine} class="reference" />
          <text x="42" y="205">{calibrated.issued_at}</text><text x="666" y="205" text-anchor="end">{calibrated.endLabel}</text>
        </svg>
        <p class="legend"><span>— Calibrated PV</span> <span>┄ Raw physics PV</span></p>
        <p>Conditional nominal storage from {calibrated.initial_soc_pct}% SoC; conversion losses and usable capacity remain provisional.</p>
      {:else}<p>Storage forecast is unavailable; the PV potential remains independent.</p>{/if}
    {:else if forecast?.status === 'conditional'}
      <p>Modeled PV capture: {forecast.profiled_captured_pv_24h_kwh} with learned demand; {forecast.constant_captured_pv_24h_kwh} with current demand held constant.</p>
      <svg viewBox="0 0 710 215" role="img" aria-label="Nominal battery SoC with learned and constant AC demand">
        <text x="5" y="20">SoC</text><text x="5" y="40">100%</text><text x="8" y="180">0%</text>
        <line x1="42" y1="180" x2="666" y2="180" class="axis" />
        <polyline points={forecast.socLine} class="learned" />
        <polyline points={forecast.constantSocLine} class="reference" />
        <text x="42" y="205">{forecast.issued_at}</text><text x="666" y="205" text-anchor="end">{forecast.endLabel}</text>
      </svg>
      <p class="legend"><span>— Learned demand</span> <span>┄ Constant demand</span></p>
      <p>Conditional nominal storage from {forecast.initial_soc_pct}% SoC; conversion losses and usable capacity remain provisional.</p>
    {:else}<p>Learned-load storage scenario is collecting.</p>{/if}
    {#if calibratedReport}
      {#if calibratedReport.expired}<p class="notice">Calibrated accuracy report is stale</p>{/if}
      <p>Mean absolute forecast error; lower is better. SoC errors are percentage points. AC energy compares the hour ending at each lead time.</p>
      <div class="table"><table aria-label="Calibrated PV and storage forecast accuracy"><thead><tr><th>Lead</th><th>Learned AC<br />(kWh)</th><th>Current AC<br />(kWh)</th><th>AC samples<br />(current)</th><th>Calibrated PV SoC</th><th>Raw PV SoC</th><th>Hold SoC</th><th>SoC samples</th></tr></thead><tbody>
        {#each calibratedReport.rows as row}
          <tr><td>{row.hourLabel}</td><td>{row.learnedLabel}</td><td>{row.currentLabel}</td><td>{row.loadSamples}</td>
            {#each row.socValues as value}<td>{value}</td>{/each}<td>{row.socSamples}</td></tr>
        {/each}
      </tbody></table></div>
      <p>Samples / mature forecasts; a dash means unavailable. AC samples require at least 99% measured coverage.</p>
      {#if calibratedReport.first_issue}<p>Forecasts issued {calibratedReport.first_issue}–{calibratedReport.last_issue} across {calibratedReport.independent_origin_days} issue s. Updated {calibratedReport.generated_at}.</p>{/if}
    {:else if calibrated}<p>Calibrated scenario accuracy is collecting.</p>{/if}
    {#if report}
      {#if report.expired}<p class="notice">Demand accuracy report is stale</p>{/if}
      <p>Mean absolute error; lower is better. AC energy compares the hour ending at each lead time.</p>
      <div class="table"><table><thead><tr><th>Lead</th><th>Learned AC<br />(kWh)</th><th>Current AC<br />(kWh)</th><th>AC samples</th><th>Learned SoC<br />(points)</th><th>Constant-load SoC<br />(points)</th><th>Constant power<br />(points)</th><th>Hold SoC<br />(points)</th><th>SoC samples</th></tr></thead><tbody>
        {#each report.rows as row}
          <tr><td>{row.hourLabel}</td><td>{row.learnedLabel}</td><td>{row.currentLabel}</td><td>{row.loadSamples}</td>
            {#each row.socValues as value}<td>{value}</td>{/each}<td>{row.socSamples}</td></tr>
        {/each}
      </tbody></table></div>
      <p>Rolling comparisons across {report.model_version_count} as-issued daily models. Each scored AC hour has at least 99% coverage; both predictions use the same observed duration.</p>
    {:else if !calibrated}<p>Collecting comparisons for this model</p>{/if}
    <p>These observations do not establish calibrated storage or benefits from equipment actions.</p>
  </Tile>
  <PvPotentialAccuracy />
</section>

<style>
  .profiled-energy { display: grid; grid-template-columns: minmax(0, 1fr); gap: .7rem; margin-top: .7rem; min-width: 0; }
  p, label, table { font-size: .85rem; line-height: 1.45; } p { margin: .5rem 0; }
  svg { width: 100%; height: auto; } svg text { fill: #aeb7c6; font-size: 11px; } .axis { stroke: #394455; }
  .learned { fill: none; stroke: #6bd6ad; stroke-width: 2.5; } .reference { fill: none; stroke: #eabf43; stroke-width: 2; stroke-dasharray: 6 4; }
  .legend { display: flex; gap: 1rem; flex-wrap: wrap; } .legend span:first-child { color: #6bd6ad; } .legend span:last-child { color: #eabf43; }
  .hour { display: flex; align-items: center; gap: 1rem; } input { flex: 1; min-width: 0; } .table { overflow-x: auto; }
  table { width: 100%; border-collapse: collapse; } td, th { padding: .35rem .5rem; border-bottom: 1px solid #1c2230; text-align: left; vertical-align: top; } th { color: #8b93a1; } .notice { color: #fbbf24; }
  @media (min-width: 1050px) { .profiled-energy { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
</style>
