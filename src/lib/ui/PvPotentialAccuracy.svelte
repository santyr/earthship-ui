<script>
  import Tile from './Tile.svelte';
  import { presentationScope } from '../presentation/state.js';
  const presentation = presentationScope('profiled-energy');
  const report = $derived($presentation.snapshot?.data?.pvAccuracy);
</script>

<Tile label="PV potential accuracy">
  <p>Measured controller input during low-SoC charging, in five-minute intervals. Mean absolute error in watts; lower is better.</p>
  {#if report}
    {#if report.expired}<p class="notice">PV accuracy report is stale</p>{/if}
    {#if report.status === 'collecting'}<p>Collecting eligible daylight observations. No qualified error estimate yet.</p>{/if}
    {#if report.hasDailyIntervals}
      <p>Constituent power intervals of published daily totals are compared with qualified controller input. These errors do not measure observed daily energy.</p>
    {/if}
    {#if report.hasSharedIntervals}
      <p>Selected shared-state PV intervals are a separate forecast population. Their raw-model comparison is unavailable.</p>
    {/if}
    {#if report.cohorts.length}
      <div class="table"><table aria-label="PV potential forecast accuracy">
        <thead><tr><th>Forecast version</th><th>Raw error (W)</th><th>Forecast error (W)</th><th>Intervals / adjusted</th><th>Eligible days</th></tr></thead>
        <tbody>{#each report.cohorts as row (row.cohort_id)}
          <tr><td title={row.title}>
              {row.modelLabel}{#if row.native}<small>Native components</small>{/if}{#if row.shared}<small>Selected shared intervals</small>{/if}<small>{row.policyLabel}</small>
              <small>{row.windowLabel}</small>
            </td><td>{row.baselineLabel}</td><td>{row.candidateLabel}</td><td>{row.countsLabel}</td><td>{row.days}</td></tr>
          <tr><td colspan="5" class="coverage">{row.exclusionLabel}</td></tr>
        {/each}</tbody>
      </table></div>
      <p>A dash means unavailable. Each version uses its original forecasts, model and scoring method. Charging exclusions are provisional; these measurements do not certify unrestricted array output.</p>
    {/if}
    <p>{report.windowLabel}</p>
    {#if report.omitted_cohort_count}<p>{report.omitted_cohort_count} older versions omitted from this view; original scores remain retained.</p>{/if}
  {:else}<p>PV potential accuracy is collecting or unavailable.</p>{/if}
  <p>PV potential, battery capture and storage errors measure different quantities.</p>
</Tile>

<style>
  p, table { font-size:.85rem; line-height:1.45; } p { margin:.5rem 0; } .notice { color:#fbbf24; }
  .table { overflow-x:auto; } table { width:100%; border-collapse:collapse; } th,td { padding:.35rem .5rem; text-align:left; vertical-align:top; border-bottom:1px solid #1c2230; }
  th,small,.coverage { color:#94a3b8; } small { display:block; font-size:.7rem; } .coverage { font-size:.75rem; }
</style>
