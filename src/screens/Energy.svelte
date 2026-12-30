<script>
  import SolarOutlook from '../lib/ui/SolarOutlook.svelte';
  import { presentationScope, presentationScopeWithLegacy } from '../lib/presentation/state.js';
  const energyPresentation = presentationScope('energy-forecast');
  const dailyPresentation = presentationScope('forecast-daily');
  const storagePresentation = presentationScope('storage-forecast');
  const preparedStorage = $derived($storagePresentation.snapshot?.data ?? null);
  let cutoffDetailsOpen = $state(false);
  const preparedEnergy = $derived($energyPresentation.snapshot?.data ?? null);
  import {SHARED_STATE_ENABLED} from '../lib/household/stateModeFlag.js';
  import EnergyOutlook from '../lib/ui/EnergyOutlook.svelte';
  const outlookPresentation = presentationScopeWithLegacy('energy-outlook', 'thermal-model');
  // Task 4.1 — Energy console: battery + solar + forecast story with
  // history charts. Reuses Home's dark instrument-panel aesthetic (Tile /
  // StatTile chrome, tokens.colors) but favors inline HistoryChart panels
  // over Home's click-to-modal pattern, since this screen IS the charts.
  import RecommendationPreview from '../lib/ui/RecommendationPreview.svelte';
  import Tile from '../lib/ui/Tile.svelte';
  import StatTile from '../lib/ui/StatTile.svelte';
  import HistoryChart from '../lib/ui/HistoryChart.svelte';
  import EnergyAnalyticsDetail from '../lib/ui/EnergyAnalyticsDetail.svelte';
  import { colors } from '../lib/ui/tokens.js';
  const livePresentation = presentationScopeWithLegacy('energy-live', 'home-live');
  const live = $derived($livePresentation.snapshot?.data?.energy);
  const socColor = $derived(live?.socColor ?? '#6b7280');
  const basisLabel = $derived(live?.basisLabel ?? '—');
  // ---- PV production --------------------------------------------------------
  const pvTodayLabel = $derived(live?.pvTodayLabel ?? '—');
  const pvPredictionText = $derived(preparedEnergy?.predictionLabel ?? 'PV forecast unavailable');
  const pvAccuracyBadge = $derived(preparedEnergy?.accuracyBadge ?? 'Potential estimate unavailable');
  const curtailPct = $derived(preparedEnergy?.curtailmentPct ?? 0);
  const curtailText = $derived(preparedEnergy?.curtailmentDisplay ?? 'Unavailable');
  const pvOutlook = $derived(preparedEnergy?.periods ?? (SHARED_STATE_ENABLED ? [] : $dailyPresentation.snapshot?.data?.energyOutlook ?? []));

  // ---- Battery vitals ------------------------------------------------------
  const battTemp = $derived(live?.temperatureLabel ?? '—');
  const battCycles = $derived(live?.cyclesLabel ?? '—');
  const battCapacity = $derived(live?.capacityLabel ?? '—');
  const bmsHealth = $derived(live?.health ?? { state: 'unknown', label: 'Unknown', detail: 'BMS communication status is unavailable.' });
  const analyticsPresentation = presentationScope('energy-analytics');

</script>

<div class="energy-grid" data-bundle-id={$analyticsPresentation.snapshot?.provenance?.bundleId ?? undefined}>
  <div class="cell hero-cell">
    <Tile label="Battery history" accent={socColor} padding="0.65rem 0.9rem">
      <div class="hero-body">
        <div class="hero-chart"><HistoryChart chartId="energy-battery" initialHours={24} /></div>
        <div class="hero-footer">
          <span class="hero-soc" style="color: {socColor}">SoC {live?.socLabel ?? '—'}</span>
          <span class="hero-trough" title={preparedStorage?.lowTitle ?? undefined}>{preparedStorage?.lowLabel ?? 'Predicted low SoC unavailable'}</span>
        </div>
        {#if preparedStorage?.lastForecastLabel}
          <p class="cutoff-estimate" role="status" title={preparedStorage.lastForecastTitle}>{preparedStorage.lastForecastLabel}</p>
        {/if}
        {#if SHARED_STATE_ENABLED}<EnergyOutlook presentation={$outlookPresentation.snapshot?.data?.energyOutlook}/>{/if}
        {#if preparedStorage?.cutoffEstimate}
          {#if preparedStorage.cutoffEstimate.horizons}
            <div class="cutoff-estimate">
              {#if preparedStorage.cutoffEstimate.nominal?.firstCutoffLabel}
                <p>{preparedStorage.cutoffEstimate.nominal.firstCutoffLabel}</p>
              {/if}
              {#if preparedStorage.cutoffEstimate.nominal?.minimumLabel}
                <p>{preparedStorage.cutoffEstimate.nominal.minimumLabel}</p>
              {/if}
              <details bind:open={cutoffDetailsOpen}>
                <summary>{preparedStorage.cutoffEstimate.title}</summary>
                <p>{preparedStorage.cutoffEstimate.basis}</p>
                <ul>
                  {#each preparedStorage.cutoffEstimate.horizons as horizon (horizon.hours)}
                    <li>{horizon.label}</li>
                  {/each}
                </ul>
              </details>
            </div>
          {:else}
            <p class="cutoff-estimate">{preparedStorage.cutoffEstimate.title}</p>
          {/if}
        {/if}
        <RecommendationPreview group="loads" />
      </div>
    </Tile>
  </div>

  <div class="cell pv-cell">
    <Tile label="Solar PV" accent={colors.solar} padding="0.65rem 0.9rem">
      <div class="pv-body">
        <div class="pv-top">
          <div class="pv-numbers">
            <span class="pv-today">{pvTodayLabel}</span>
            <span class="pv-unit">kWh today</span>
          </div>
          <div class="pv-sub">{pvPredictionText}</div>
          <span class="pv-badge" title={preparedEnergy?.lastForecastTitle ?? (preparedEnergy ? 'Uncalibrated array potential; battery charging and household demand can limit captured energy.' : 'Waiting for a current PV potential forecast.')}>{pvAccuracyBadge}</span>
        </div>
        <div class="pv-chart">
          <HistoryChart
            chartId="energy-solar"
            initialHours={24}
          />
        </div>
      </div>
    </Tile>
  </div>

  <div class="cell runtime-cell">
    <Tile label="Runtime" accent={colors.label}>
      <div class="runtime-body">
        <div class="runtime-value">{live?.runtimeLabel ?? '—'}</div>
        <div class="runtime-basis">{basisLabel}</div>
      </div>
    </Tile>
  </div>

  <div class="cell curtail-cell">
    <Tile label={preparedEnergy?.curtailmentTitle ?? 'Predicted Curtailment · Next 24 Hours'} accent={colors.advisory}>
      <div class="curtail-wrap">
      <div class="curtail-body">
        <div class="curtail-value">{curtailText}</div>
        <div class="curtail-note">{SHARED_STATE_ENABLED ? "Selected scenario · conditional" : "Current-load estimate · uncalibrated"}</div>
        <div class="curtail-bar-track">
          <div class="curtail-bar-fill" style="width: {curtailPct}%; background: {colors.advisory}"></div>
        </div>
      </div>
      {#if SHARED_STATE_ENABLED}<SolarOutlook field="pvLabel" />{/if}
      </div>
    </Tile>
  </div>

  <div class="cell outlook-cell">
    <Tile label={preparedEnergy?.outlookTitle ?? (preparedEnergy ? 'PV Potential · Next 24 Hours' : '7-Day PV Outlook')} accent={colors.solar}>
      <div class="outlook-layout">
      <div class="outlook-body" style:grid-template-columns={`repeat(${preparedEnergy ? 8 : 7}, minmax(0, 1fr))`}>
        {#if pvOutlook.length === 0}
          <div class="outlook-empty">PV forecast unavailable</div>
        {:else}
          {#each pvOutlook as d, i (i)}
            <div class="outlook-day">
              <div class="outlook-bar-track">
                <div class="outlook-bar-fill" style="height: {d.pct}%"></div>
              </div>
              <div class="outlook-label">{d.label}</div>
              <div class="outlook-value">{d.valueLabel}</div>
            </div>
          {/each}
        {/if}
      </div>
      {#if preparedEnergy}<div class="outlook-note">{preparedEnergy.outlookNote}</div>{/if}
      </div>
    </Tile>
  </div>

  <div class="cell vitals-cell">
    <Tile label="Battery Vitals" accent={colors.label}>
      <div class="vitals-body">
        <div class="vital">
          <div class="vital-label">Temp</div>
          <div class="vital-value">{battTemp}</div>
        </div>
        <div class="vital">
          <div class="vital-label">Charge cycles</div>
          <div class="vital-value" title="Gateway-reported charge-cycle count. Not equivalent full cycles; reset behavior is unverified.">{battCycles}</div>
        </div>
        <div class="vital">
          <div class="vital-label">BMS remaining</div>
          <div class="vital-value">{battCapacity}</div>
        </div>
        <div class="vital">
          <div class="vital-label">BMS Health</div>
          <div class="vital-value vital-lamp" title={bmsHealth.detail}>
            <span class="lamp-dot" class:ok={bmsHealth.state === 'ok'} class:stale={bmsHealth.state === 'stale'} class:unknown={bmsHealth.state === 'unknown'}></span>
            {bmsHealth.label}
          </div>
        </div>
        <div class="analytics-slot"><EnergyAnalyticsDetail presentation={$analyticsPresentation.snapshot?.data ?? null} /></div>
      </div>
    </Tile>
  </div>
</div>

<style>
  .cutoff-estimate { font-size: .68rem; color: #9caec5; margin: .25rem 0 0; }
  .cutoff-estimate summary { cursor: pointer; }
  .cutoff-estimate p { margin: .25rem 0; }
  .cutoff-estimate ul { display: flex; flex-wrap: wrap; gap: .25rem .75rem; margin: 0; padding-left: 1rem; }
  .energy-grid {
    height: 100%;
    min-height: 0;
    display: grid;
    grid-template-columns: repeat(6, minmax(0, 1fr));
    grid-template-rows: minmax(15rem, 1.3fr) minmax(9rem, 1fr) auto auto;
    grid-template-areas:
      'hero hero hero hero hero hero'
      'pv pv pv runtime curtail curtail'
      'outlook outlook outlook outlook outlook outlook'
      'vitals vitals vitals vitals vitals vitals';
    gap: 0.75rem;
    overflow: hidden;
  }
  .cell {
    min-width: 0;
    min-height: 0;
  }
  .cell :global(.tile) {
    height: 100%;
  }
  .hero-cell {
    grid-area: hero;
  }
  .pv-cell {
    grid-area: pv;
  }
  .runtime-cell {
    grid-area: runtime;
  }
  .curtail-cell {
    grid-area: curtail;
  }
  .outlook-cell {
    grid-area: outlook;
  }
  .vitals-cell {
    grid-area: vitals;
  }

  /* ---- Hero SoC chart ---- */
  .hero-body {
    display: flex;
    flex-direction: column;
    height: 100%;
    gap: 0.4rem;
  }
  .hero-chart {
    flex: 1;
    min-height: 0;
    min-width: 0;
    overflow: hidden;
  }
  .hero-footer {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    font-size: 0.8rem;
    font-weight: 600;
    flex: 0 0 auto;
    flex-wrap: wrap;
    gap: 0.25rem 0.75rem;
  }
  .hero-trough {
    color: #8b93a1;
    font-variant-numeric: tabular-nums;
  }

  /* ---- PV production ---- */
  .pv-body {
    display: flex;
    flex-direction: column;
    height: 100%;
    gap: 0.4rem;
  }
  .pv-top {
    display: flex;
    align-items: baseline;
    flex-wrap: wrap;
    gap: 0.5rem;
    flex: 0 0 auto;
  }
  .pv-numbers {
    display: flex;
    align-items: baseline;
    gap: 0.35rem;
  }
  .pv-today {
    font-size: 1.6rem;
    font-weight: 700;
    color: #eab308;
    font-variant-numeric: tabular-nums;
    line-height: 1;
  }
  .pv-unit {
    font-size: 0.75rem;
    color: #8b93a1;
  }
  .pv-sub {
    font-size: 0.75rem;
    color: #8b93a1;
  }
  .pv-badge {
    margin-left: auto;
    font-size: 0.68rem;
    letter-spacing: 0.02em;
    background: #2a2410;
    color: #eab308;
    border-radius: 999px;
    padding: 0.15rem 0.55rem;
  }
  .pv-chart {
    flex: 1;
    min-height: 0;
    min-width: 0;
    overflow: hidden;
  }

  /* ---- Runtime ---- */
  .runtime-body {
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: flex-start;
    height: 100%;
    gap: 0.3rem;
  }
  .runtime-value {
    font-size: 1.4rem;
    font-weight: 700;
    color: #e6edf3;
    font-variant-numeric: tabular-nums;
    line-height: 1;
  }
  .runtime-basis {
    font-size: 0.72rem;
    color: #8b93a1;
    text-transform: capitalize;
  }

  /* ---- Curtailment ---- */
  .curtail-wrap {
    display: flex;
    align-items: center;
    height: 100%;
    gap: .5rem;
  }
  .curtail-body {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    justify-content: center;
    height: 100%;
    gap: 0.5rem;
  }
  .curtail-value {
    font-size: 1.4rem;
    font-weight: 700;
    color: #e6edf3;
    font-variant-numeric: tabular-nums;
    line-height: 1;
  }
  .curtail-bar-track {
    height: 0.5rem;
    border-radius: 999px;
    background: #1c2230;
    overflow: hidden;
  }
  .curtail-note { color: #94a3b8; font-size: .6rem; line-height: 1.2; }
  .curtail-bar-fill {
    height: 100%;
    border-radius: 999px;
  }

  /* ---- 7-day PV outlook ---- */
  .outlook-layout { display: flex; flex-direction: column; height: 100%; min-height: 0; }
  .outlook-note { flex: 0 0 auto; color: #94a3b8; font-size: .6rem; line-height: 1.2; margin-top: .3rem; }
  .outlook-body {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: repeat(7, minmax(0, 1fr));
    gap: 0.5rem;
    align-items: stretch;
  }
  .outlook-empty {
    grid-column: 1 / -1;
    display: flex;
    align-items: center;
    justify-content: center;
    color: #8b93a1;
    height: 100%;
  }
  .outlook-day {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 0.25rem;
    min-height: 0;
  }
  .outlook-bar-track {
    flex: 1;
    width: 60%;
    display: flex;
    align-items: flex-end;
    min-height: 1.25rem;
  }
  .outlook-bar-fill {
    width: 100%;
    background: #eab308;
    border-radius: 0.2rem 0.2rem 0 0;
    min-height: 0;
  }
  .outlook-label {
    font-size: 0.65rem;
    color: #8b93a1;
    text-transform: uppercase;
    letter-spacing: 0.03em;
    font-variant-caps: small-caps;
  }
  .outlook-value {
    font-size: 0.72rem;
    font-weight: 600;
    color: #e6edf3;
    font-variant-numeric: tabular-nums;
  }

  /* ---- Battery vitals ---- */
  .vitals-body {
    display: grid;
    grid-template-columns: repeat(6, minmax(0, 1fr));
    height: 100%;
    align-items: center;
    gap: 0.5rem;
  }
  .vital {
    display: flex;
    flex-direction: column;
    gap: 0.2rem;
  }
  .analytics-slot { grid-column: span 2; min-width: 0; }
  .vital-label {
    font-size: 0.68rem;
    color: #8b93a1;
    text-transform: uppercase;
    letter-spacing: 0.03em;
    font-variant-caps: small-caps;
  }
  .vital-value {
    font-size: 1.1rem;
    font-weight: 600;
    color: #e6edf3;
    font-variant-numeric: tabular-nums;
  }
  .vital-lamp {
    display: flex;
    align-items: center;
    gap: 0.4rem;
    font-size: 0.95rem;
  }
  .lamp-dot {
    width: 0.55rem;
    height: 0.55rem;
    border-radius: 50%;
    background: #ef4444;
    flex-shrink: 0;
  }
  .lamp-dot.ok {
    background: #22c55e;
  }
  .lamp-dot.stale {
    background: #f59e0b;
  }
  .lamp-dot.unknown {
    background: #94a3b8;
  }

  @media (min-width: 1280px) and (max-height: 720px) {
    .energy-grid {
      /* Keep 44px history controls, readable plots, and the advisory inside
         the hero. The outlook yields bar height while retaining its labels. */
      grid-template-rows: 14.75rem minmax(12rem, 1fr) 7.125rem 5.625rem;
      gap: 0.55rem;
    }
  }
</style>
