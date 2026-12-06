<script>
  import Tile from './Tile.svelte';
  import { presentationScope } from '../presentation/state.js';
  const presentation = presentationScope('energy-monitoring');
  let selectedHour = $state(1);
  const energy = $derived($presentation.snapshot?.data?.forecast);
  const performance = $derived($presentation.snapshot?.data?.accuracy);
  const accuracyUnavailableLabel = $derived($presentation.snapshot?.data?.accuracyUnavailableLabel ?? 'Scenario accuracy report unavailable');
  const selected = $derived(energy?.hours[selectedHour]);
</script>

<section class="energy-monitoring" aria-label="Solar and battery forecast monitoring">
  <Tile label="Solar and battery forecast">
    <p>Next 24 hours · provisional</p>
    {#if energy}
      {#if energy.expired}<p class="notice">Forecast is stale</p>{/if}
      <dl class="totals">
        <div><dt>Potential PV</dt><dd>{energy.potentialLabel}</dd></div>
        <div><dt>Modeled capture</dt><dd>{energy.captureLabel}</dd></div>
        <div><dt>Nominal SoC at 24h</dt><dd>{energy.finalSocLabel}</dd></div>
      </dl>
      <svg viewBox="0 0 710 215" role="img" aria-label="Next 24 hour potential PV generation and nominal battery SoC">
        <text x="4" y="20">kWh/h</text><text x="665" y="20">SoC</text>
        <line x1="42" y1="180" x2="666" y2="180" class="axis" />
        <text x="10" y="40">{energy.maxPvLabel}</text><text x="12" y="180">0</text><text x="670" y="40">100%</text><text x="670" y="180">0%</text>
        {#each energy.bars as row}
          <rect data-series="potential-pv" x={row.x} y={row.y} width="20" height={row.height} class="pv-bar">
            <title>{row.title}</title>
          </rect>
        {/each}
        {#if energy.socLine}<polyline data-series="nominal-soc" points={energy.socLine} class="soc-line" />{/if}
        <text x="42" y="205">{energy.issueLabel}</text><text x="666" y="205" text-anchor="end">{energy.endLabel}</text>
      </svg>
      <p class="legend"><span class="pv-key">■ Potential PV</span> <span class="soc-key">— Nominal SoC</span></p>
      <label class="hour">Forecast hour <input aria-label="Forecast hour" type="range" min="1" max="24" step="1" bind:value={selectedHour} /></label>
      {#if selected}<p>{selected}</p>{/if}
      <p>{energy.assumptionLabel}</p>
      <p>Issued {energy.issueLabel}. Potential PV includes energy the system may not capture. Losses and the mountain skyline remain provisional.</p>
    {:else}<p>Solar and storage forecast unavailable</p>{/if}
  </Tile>
  <Tile label="Solar/load scenario accuracy">
    {#if performance}
      {#if performance.expired}<p class="notice">Accuracy report is stale</p>{/if}
      <p>Matched battery SoC errors in percentage points; lower is better.</p>
      <div class="table"><table><thead><tr><th>Horizon</th><th>Solar/load scenario</th><th>Constant power</th><th>Hold SoC</th><th>Samples / attempts</th><th>Origin days</th></tr></thead>
        <tbody>{#each performance.rows as row}
          <tr><td>{row.hourLabel}</td>{#each row.values as value}<td>{value}</td>{/each}<td>{row.samplesLabel}</td><td>{row.days}</td></tr>
        {/each}</tbody>
      </table></div>
      <p>One original per hour over seven days, compared with the same measured endpoints under actual household use.</p>
      <p>Last measured endpoint: {performance.lastTargetLabel}. Updated {performance.updatedLabel}.</p>
    {:else}<p>{accuracyUnavailableLabel}</p>{/if}
    <p>PV energy accuracy awaits a comparable production measurement. These comparisons do not establish action benefits or calibrated usable energy.</p>
  </Tile>
</section>

<style>
  .energy-monitoring { display: grid; grid-template-columns: minmax(0, 1fr); gap: .7rem; min-width: 0; }
  p, label, table { font-size: .85rem; line-height: 1.45; } p { margin: .5rem 0; }
  .totals { display: flex; flex-wrap: wrap; gap: .6rem 1.4rem; } dt, th { color: #8b93a1; text-align: left; } dd { margin: .25rem 0; font-size: 1.1rem; }
  svg { width: 100%; height: auto; } svg text { fill: #aeb7c6; font-size: 11px; } .axis { stroke: #394455; }
  .pv-bar { fill: #eabf43; opacity: .8; } .soc-line { fill: none; stroke: #67c6f5; stroke-width: 2.5; }
  .pv-key { color: #eabf43; } .soc-key { color: #67c6f5; margin-left: 1rem; } .notice { color: #fbbf24; }
  .hour { display: flex; align-items: center; gap: 1rem; } input { flex: 1; min-width: 0; } .table { overflow-x: auto; }
  table { width: 100%; border-collapse: collapse; } td, th { padding: .35rem .5rem; border-bottom: 1px solid #1c2230; vertical-align: top; }
  @media (min-width: 1050px) { .energy-monitoring { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
</style>
