<script>
  import { onDestroy, tick } from 'svelte';
  import { priorEfcEstimateFor } from '../energy/priorEfcEstimate.js';

  let { result, sharedForecast = undefined } = $props();
  const forecastView = $derived(sharedForecast === undefined ? result?.forecast : sharedForecast);
  let open = $state(false);
  let opener = $state();
  let closeEl = $state();
  let panelEl = $state();
  let priorOverflow = '';
  let bodyLocked = false;

  const available = $derived(!!result?.accounting || (result?.state && result.state !== 'unavailable'));
  const badge = $derived(
    result?.state === 'stale' ? 'STALE' : result?.accounting?.daysPresent === 0 && !result?.acLoad?.latest ? 'WAITING' : result?.state === 'ready' ? 'CURRENT' : 'PARTIAL'
  );
  const priorEfc = $derived(priorEfcEstimateFor(result));

  function metric(value, suffix = '', digits = 1) {
    return typeof value === 'number' && Number.isFinite(value)
      ? `${value.toFixed(digits)}${suffix}`
      : 'Unavailable';
  }

  function count(value, suffix = '') {
    return Number.isInteger(value) ? `${value}${suffix}` : 'Unavailable';
  }

  function yesNo(value) {
    return value === true ? 'Yes' : value === false ? 'No' : 'Unavailable';
  }

  function shortDate(value) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(value ?? '')) return 'date unavailable';
    return new Intl.DateTimeFormat('en-US', {
      month: 'short', day: 'numeric', timeZone: 'UTC',
    }).format(new Date(`${value}T12:00:00Z`));
  }

  function openDetail(event) {
    opener = event.currentTarget;
    priorOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    bodyLocked = true;
    open = true;
    tick().then(() => closeEl?.focus());
  }

  function closeDetail() {
    open = false;
    if (bodyLocked) {
      document.body.style.overflow = priorOverflow;
      bodyLocked = false;
    }
    tick().then(() => opener?.isConnected && opener.focus());
  }

  function onBackdrop(event) {
    if (event.target === event.currentTarget) closeDetail();
  }

  function onKeydown(event) {
    if (event.key === 'Escape') {
      event.preventDefault();
      closeDetail();
      return;
    }
    if (event.key !== 'Tab') return;
    const focusable = [...panelEl.querySelectorAll('button:not([disabled]), [href], [tabindex]:not([tabindex="-1"])')];
    if (focusable.length === 1) {
      event.preventDefault();
      focusable[0].focus();
    }
  }

  onDestroy(() => {
    if (bodyLocked) document.body.style.overflow = priorOverflow;
  });
</script>

<div class="analytics-compact" data-state={result?.state ?? 'unavailable'}>
  {#if available}
    <div class="analytics-copy">
      <div class="analytics-label">Analytics <span class="analytics-badge">{badge}</span></div>
      <div class="analytics-meta">
        <span class="analytics-value">{result.accounting?.daysPresent === 0 ? result.acLoad?.latest ? metric(result.acLoad.latest.observedKwh, ' kWh AC') : 'No daily data' : metric(result.accounting ? result.lifecycle?.periodEfc : result.lifecycle?.endingCumulativeEfc, result.accounting ? ' observed EFC' : ' EFC', 2)}</span>
        <span class="analytics-through">{result.accounting && result.throughDate ? `since ${shortDate(result.accounting.windowStart)} · through ${shortDate(result.throughDate)}` : result.throughDate ? `through ${shortDate(result.throughDate)}` : result.acLoad?.latest?.date ? `AC through ${shortDate(result.acLoad.latest.date)}` : result.accounting ? `since ${shortDate(result.accounting.windowStart)} · awaiting daily data` : 'No completed daily records'}</span>
      </div>
    </div>
    <button class="analytics-open" type="button" aria-label="Open energy analytics details" onclick={openDetail}>
      Details
    </button>
  {:else}
    <div class="analytics-copy unavailable">
      <div class="analytics-label">Analytics unavailable</div>
      <div class="analytics-through">No validated summary</div>
    </div>
  {/if}
</div>

{#if open && available}
  <!-- svelte-ignore a11y_click_events_have_key_events -->
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div class="analytics-backdrop" onclick={onBackdrop}>
    <div
      bind:this={panelEl}
      class="analytics-panel"
      role="dialog"
      aria-modal="true"
      aria-labelledby="energy-analytics-title"
      tabindex="-1"
      onkeydown={onKeydown}
    >
      <header>
        <div>
          <h2 id="energy-analytics-title">Energy analytics details</h2>
          <p>{badge} · {result.throughDate ? `through ${shortDate(result.throughDate)}` : result.acLoad?.latest?.date ? `AC through ${shortDate(result.acLoad.latest.date)}` : 'No completed daily records'} · {result.epochId}</p>
        </div>
        <button bind:this={closeEl} type="button" aria-label="Close energy analytics details" onclick={closeDetail}>×</button>
      </header>

      <div class="analytics-sections">
        <section>
          <h3>Battery</h3>
          <dl>
            <div><dt>Latest daily low</dt><dd>{metric(result.battery.latestMinSocPct, '%')}</dd></div>
            <div><dt>Daily SoC range (DoD)</dt><dd class="metric-value">{metric(result.battery.latestDepthOfDischargePct, ' pp')}</dd></div>
            <div><dt>{result.accounting ? 'Daily observed EFC' : 'Daily estimated EFC'}</dt><dd>{metric(result.battery.latestEfc, '', 3)}</dd></div>
            <div><dt>Reached 99%</dt><dd>{yesNo(result.battery.latestReached99)}</dd></div>
            {#if result.battery.daysSinceFull !== null}<div><dt>Days since full</dt><dd>{count(result.battery.daysSinceFull)}</dd></div>{/if}
            {#if result.battery.currentNoFullDays !== null}<div><dt>Current no-full run</dt><dd>{count(result.battery.currentNoFullDays, ' d')}</dd></div>{/if}
          </dl>
        </section>
        <section>
          <h3>Energy</h3>
          <dl>
            <div><dt>PV</dt><dd>{metric(result.energy.latest?.pvKwh, ' kWh')}</dd></div>
            <div><dt>{result.acLoad ? 'Observed AC load' : 'Load'}</dt><dd>{result.accounting && !result.acLoad?.latest ? 'Awaiting qualified AC day' : metric(result.acLoad?.latest?.observedKwh ?? result.energy.latest?.loadKwh, ' kWh')}</dd></div>
            <div><dt>Charge</dt><dd>{metric(result.energy.latest?.chargeKwh, ' kWh')}</dd></div>
            <div><dt>Discharge</dt><dd>{metric(result.energy.latest?.dischargeKwh, ' kWh')}</dd></div>
            {#if result.energy.observedCurtailmentKwh !== null}<div><dt>Observed curtailment</dt><dd>{metric(result.energy.observedCurtailmentKwh, ' kWh')}</dd></div>{/if}
          </dl>
        </section>
        <section>
          <h3>Winter</h3>
          {#if result.winter.status === 'unavailable'}
            <p class="section-pending">Qualified winter analysis is pending.</p>
          {:else}<dl>
            <div><dt>Observation days</dt><dd>{count(result.winter.observationDays)}</dd></div>
            <div><dt>Lowest SoC</dt><dd>{metric(result.winter.lowestSocPct, '%')}</dd></div>
            <div><dt>Median daily low</dt><dd>{metric(result.winter.medianMinSocPct, '%')}</dd></div>
            <div><dt>Longest no-full run</dt><dd>{count(result.winter.longestNoFullDays, ' d')}</dd></div>
          </dl>{/if}
        </section>
        <section>
          <h3>Lifecycle</h3>
          <dl>
            <div><dt>{result.accounting ? 'Window observed EFC' : 'Ending estimated EFC'}</dt><dd>{metric(result.accounting ? result.lifecycle.periodEfc : result.lifecycle.endingCumulativeEfc, '', 2)}</dd></div>
            {#if priorEfc}<div><dt>Earlier estimated EFC ({shortDate(priorEfc.firstDate)}–{shortDate(priorEfc.throughDate)})</dt><dd>{metric(priorEfc.estimateEfc, '', 2)}</dd></div>{/if}
            <div><dt>Charge throughput</dt><dd>{metric(result.lifecycle.chargeKwh, ' kWh')}</dd></div>
            {#if result.lifecycle.highSocHoursAbove90 !== null}<div><dt>Observed above 90% SoC</dt><dd>{metric(result.lifecycle.highSocHoursAbove90, ' h')}</dd></div>{/if}
            {#if result.lifecycle.highSocHoursAbove95 !== null}<div><dt>Observed above 95% SoC</dt><dd>{metric(result.lifecycle.highSocHoursAbove95, ' h')}</dd></div>{/if}
            {#if result.lifecycle.stateOfHealthPct !== null}<div><dt>State of health</dt><dd>{metric(result.lifecycle.stateOfHealthPct, '%')}</dd></div>{/if}
          </dl>
        </section>
        <section data-shared-state-id={forecastView?.shared?.state_id} data-shared-bundle-id={forecastView?.shared?.bundle_id}>
          <h3>Forecast</h3>
          {#if forecastView?.schema === 'earthship-shared-analytics-forecast/v1'}
            <p class="section-pending">{forecastView.status} · {forecastView.reason ?? 'Selected household forecast'}</p>
            {#if forecastView.shared}
              {@const shared = forecastView.shared}
              <p class="analytics-note">Conditional forecast; physical calibration remains unqualified.</p>
              <dl>
                <div><dt>Issued / expires</dt><dd>{shared.issued_at ?? 'Unavailable'} / {shared.valid_until ?? 'Unavailable'}</dd></div>
                {#each shared.pv?.days ?? [] as day}
                  <div><dt>PV {day.date} ({day.scope === 'remaining' ? 'remaining' : 'full day'})</dt><dd>{metric(day.potential_kwh, ' kWh')}</dd></div>
                {/each}
                {#if shared.storage}
                  {#if Number.isFinite(shared.storage.horizon_hours)}<div><dt>Storage forecast horizon</dt><dd>{shared.storage.horizon_hours} hours</dd></div>{/if}
                  <div><dt>Predicted low SoC</dt><dd>{metric(shared.storage.minimum, '%')}</dd></div>
                {/if}
                {#if shared.thermal}
                  {#if Number.isFinite(shared.thermal.horizon_hours)}<div><dt>Thermal forecast horizon</dt><dd>{shared.thermal.horizon_hours} hours</dd></div>{/if}
                  <div><dt>{shared.thermal.entity_id === 'hallway' ? 'Hallway' : 'Home'} forecast range</dt><dd>{metric(shared.thermal.minimum, '°F')} – {metric(shared.thermal.maximum, '°F')}</dd></div>
                {/if}
              </dl>
              <details class="forecast-references">
                <summary>Forecast references</summary>
                <dl>
                  <div><dt>State</dt><dd>{shared.state_id}</dd></div>
                  <div><dt>Snapshot</dt><dd>{shared.snapshot_id}</dd></div>
                  <div><dt>Bundle / scenario</dt><dd>{shared.bundle_id ?? 'Unavailable'} / {shared.scenario_id ?? 'Unavailable'}</dd></div>
                </dl>
              </details>
            {/if}
          {:else if forecastView?.weather}
            <p class="section-pending">Forecast set: {forecastView.status} · {forecastView.reason ?? 'Current issued products'}</p>
            <dl>
              <div><dt>Weather provider</dt><dd>{forecastView.weather.provider ?? 'Unavailable'} · {forecastView.weather.status}</dd></div>
              <div><dt>Weather issued / expires</dt><dd>{forecastView.weather.issuedAt ?? 'Unavailable'} / {forecastView.weather.validUntil ?? 'Unavailable'}</dd></div>
              <div><dt>Selected weather support</dt><dd>{forecastView.weather.productionStatus ?? 'Unavailable'}</dd></div>
            </dl>
            <p class="analytics-note">Experimental component estimate — physical calibration unqualified</p>
            <dl>
              <div><dt>Daily PV provider</dt><dd>{forecastView.dailyPv.provider ?? 'Unavailable'} · {forecastView.dailyPv.status}</dd></div>
              <div><dt>Daily PV issued / expires</dt><dd>{forecastView.dailyPv.issuedAt ?? 'Unavailable'} / {forecastView.dailyPv.validUntil ?? 'Unavailable'}</dd></div>
              <div><dt>Component support</dt><dd>{forecastView.dailyPv.calibrationMode ?? 'Unavailable'} · {forecastView.dailyPv.reason ?? forecastView.dailyPv.confidence ?? 'Unavailable'}</dd></div>
              {#if forecastView.dailyPv.status === 'current'}
                <div><dt>PV potential remaining today</dt><dd>{metric(forecastView.dailyPv.today?.potentialKwh, ' kWh')}</dd></div>
                <div><dt>PV potential tomorrow (full day)</dt><dd>{metric(forecastView.dailyPv.tomorrow?.potentialKwh, ' kWh')}</dd></div>
              {/if}
            </dl>
            <p class="analytics-note">Potential estimate — uncalibrated</p>
            <dl>
              <div><dt>Household potential</dt><dd>{forecastView.householdEnergy.status} · {forecastView.householdEnergy.reason ?? forecastView.householdEnergy.confidence ?? 'Unavailable'}</dd></div>
              <div><dt>Household issued / expires</dt><dd>{forecastView.householdEnergy.issuedAt ?? 'Unavailable'} / {forecastView.householdEnergy.validUntil ?? 'Unavailable'}</dd></div>
              {#if forecastView.householdEnergy.status === 'current'}
                <div><dt>PV potential next 24 hours</dt><dd>{metric(forecastView.householdEnergy.potentialNext24hKwh, ' kWh')}</dd></div>
                {#if forecastView.householdEnergy.storageStatus === 'conditional' && forecastView.householdEnergy.capturedNext24hKwh !== null}
                  <div><dt>Modeled captured PV next 24 hours</dt><dd>{metric(forecastView.householdEnergy.capturedNext24hKwh, ' kWh')}</dd></div>
                {/if}
              {/if}
            </dl>
          {:else}
            <p class="section-pending">{forecastView?.status ?? 'unavailable'} · {forecastView?.reason ?? 'No current forecast'}</p>
            <p class="analytics-note">Issued {forecastView?.issuedAt ?? 'unavailable'}</p>
            {#if forecastView?.status === 'current'}
              <dl>
                <div><dt>Today's PV forecast</dt><dd>{metric(forecastView.pv24hKwh, ' kWh')}</dd></div>
                {#if forecastView.nextMorningSocPct !== null}<div><dt>Next morning SoC</dt><dd>{metric(forecastView.nextMorningSocPct, '%')}</dd></div>{/if}
                {#if forecastView.fullToday !== null}<div><dt>Full today</dt><dd>{yesNo(forecastView.fullToday)}</dd></div>{/if}
                {#if forecastView.fullTomorrow !== null}<div><dt>Full tomorrow</dt><dd>{yesNo(forecastView.fullTomorrow)}</dd></div>{/if}
              </dl>
            {/if}
          {/if}
        </section>
        <section>
          <h3>Health</h3>
          <dl>
            <div><dt>Analytics</dt><dd>{result.health.analytics}</dd></div>
            <div><dt>BMS</dt><dd>{result.health.bms}</dd></div>
            <div><dt>Schneider</dt><dd>{result.health.schneider}</dd></div>
            <div><dt>Weather / forecast</dt><dd>{result.health.weather} / {result.health.forecast}</dd></div>
            <div><dt>Collector / publisher</dt><dd>{result.health.collector} / {result.health.publisher}</dd></div>
          </dl>
          {#if result.reasons.includes('daily_source_quality_not_ok')}
            <p class="analytics-note">At least one daily source did not meet its quality policy. Check battery and PV coverage, and any withheld fields, separately below.</p>
          {/if}
        </section>
      </div>
      {#if result.accounting}
        <p class="analytics-note">Qualified observations: {result.accounting.windowStart} to {result.accounting.windowEndExclusive} (end exclusive). {result.accounting.daysPresent} days present; {result.accounting.missingDays} missing. Latest battery coverage {metric(result.accounting.latestBatteryCoverage === null ? null : result.accounting.latestBatteryCoverage * 100, '%')}; PV coverage {metric(result.accounting.latestPvCoverage === null ? null : result.accounting.latestPvCoverage * 100, '%')}.</p>
        <p class="analytics-note">Policy {result.accounting.policy}; collection began {result.accounting.cutover}. Revision {result.accounting.latestRevision?.id ?? 'unavailable'}. EFC is observed throughput within this window, not lifetime use. Legacy estimates are excluded from observed totals. {result.acLoad ? 'DC PV and AC load cannot be subtracted into a valid balance.' : 'Load balance is unavailable pending qualified inverter-output receipts; inverter output represents household load only while all loads remain inverter-served.'}</p>
        {#if result.lifecycle.highSocHoursAbove90 !== null}<p class="analytics-note">High-SoC hours count observed atomic BMS intervals in this window. They are published only when every selected day has at least 90% source coverage; they are not a lifetime total.</p>{/if}
        {#if priorEfc}<p class="analytics-note">Earlier estimate: {priorEfc.days} consecutive recorded days in this bank epoch, with {priorEfc.insufficientDataDays} insufficient-data day. It is a dated legacy estimate, not a BMS lifetime count, and is not added to observed EFC.</p>{/if}
        {#if result.acLoad}
          <p class="analytics-note">AC load {result.acLoad.status}: {result.acLoad.latest?.date ?? 'no completed day'}; coverage {metric(result.acLoad.latest === null ? null : result.acLoad.latest.coverage * 100, '%')}; revision {result.acLoad.latest?.revision.id ?? 'unavailable'}. Inverter output represents household load only while all loads remain inverter-served, without bypass or generator supplementation.</p>
        {/if}
      {:else}
        <p class="analytics-note">EFC uses measured charge/discharge energy over available bank-epoch history, not the BMS lifetime cycle count. Daily SoC range does not count repeated partial cycles.</p>
      {/if}
      {#if result.battery.status === 'degraded'}
        <p class="analytics-note">The latest day is incomplete; daily battery values may change.</p>
      {/if}
      <p class="analytics-note">Missing qualified measurements remain pending; no values are filled from unrelated telemetry.</p>
    </div>
  </div>
{/if}

<style>
  .analytics-compact { display: flex; align-items: center; justify-content: space-between; gap: .45rem; min-width: 0; }
  .analytics-copy { display: flex; flex-direction: column; gap: .15rem; min-width: 0; }
  .analytics-label { color: #8b93a1; font-size: .68rem; text-transform: uppercase; letter-spacing: .03em; }
  .analytics-value { color: #e6edf3; font-size: 1rem; font-weight: 650; font-variant-numeric: tabular-nums; }
  .analytics-meta { display: flex; align-items: baseline; gap: .35rem; white-space: nowrap; }
  .analytics-through { color: #8b93a1; font-size: .65rem; white-space: nowrap; }
  .analytics-badge { color: #f59e0b; font-size: .55rem; margin-left: .2rem; }
  .analytics-open { border: 1px solid #334155; border-radius: .45rem; background: #18202b; color: #dbeafe; padding: .35rem .5rem; font: inherit; font-size: .68rem; cursor: pointer; }
  .analytics-open:focus-visible { outline: 2px solid #60a5fa; outline-offset: 2px; }
  .analytics-backdrop { position: fixed; inset: 0; z-index: 3000; display: grid; place-items: center; padding: 1rem; background: rgb(2 6 23 / .82); }
  .analytics-panel { width: min(70rem, calc(100vw - 2rem)); max-height: calc(100vh - 2rem); overflow: auto; box-sizing: border-box; border: 1px solid #334155; border-radius: .9rem; background: #0d1118; color: #e6edf3; padding: 1rem; box-shadow: 0 1.5rem 5rem rgb(0 0 0 / .55); }
  header { display: flex; justify-content: space-between; gap: 1rem; align-items: flex-start; margin-bottom: .8rem; }
  h2 { margin: 0; font-size: 1.15rem; }
  header p { margin: .2rem 0 0; color: #8b93a1; font-size: .72rem; }
  header button { border: 1px solid #334155; border-radius: .45rem; background: #18202b; color: #e6edf3; width: 2rem; height: 2rem; font-size: 1.3rem; cursor: pointer; }
  .analytics-sections { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: .65rem; }
  section { border: 1px solid #1f2937; border-radius: .65rem; background: #11151c; padding: .7rem; }
  h3 { margin: 0 0 .45rem; color: #93c5fd; font-size: .78rem; text-transform: uppercase; letter-spacing: .06em; }
  dl { margin: 0; display: grid; gap: .3rem; }
  dl div { display: flex; justify-content: space-between; gap: .6rem; border-bottom: 1px solid #1c2230; padding-bottom: .2rem; }
  dt { color: #8b93a1; font-size: .7rem; }
  dd { margin: 0; min-width: 0; overflow-wrap: anywhere; font-size: .72rem; font-weight: 600; text-transform: capitalize; text-align: right; }
  .forecast-references dd { text-transform: none; }
  dd.metric-value { text-transform: none; }
  .analytics-note { margin: .75rem 0 0; color: #8b93a1; font-size: .68rem; }
  .section-pending { margin: 0; color: #8b93a1; font-size: .72rem; line-height: 1.4; }
  @media (max-width: 760px) { .analytics-sections { grid-template-columns: 1fr; } }
</style>
