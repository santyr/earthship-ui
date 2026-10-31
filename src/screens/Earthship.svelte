<script>
  import {SHARED_STATE_ENABLED,operationalHouseholdState,householdStateClock} from '../lib/household/stateMode.js';
  import {sharedThermalForecast} from '../lib/household/stateViews.js';
  import SharedForecastPanel from '../lib/ui/SharedForecastPanel.svelte';
  // Task 6.1 — Earthship console: the passive-thermal loop and greywater
  // circulation. North Mass (WH31E ch-193, the
  // earth-bermed thermal store) -> Room Air (WS2902A indoor console) -> South
  // Wall (Shelly H&T) -> Outdoor (WS2902A ambient sensor).
  // Mirrors the dark-console aesthetic (Tile chrome, tokens.colors,
  // click-to-chart via openChart) established on Home/Energy/Weather.
  import { onMount, onDestroy } from 'svelte';
  import RecommendationPreview from '../lib/ui/RecommendationPreview.svelte';
  import Tile from '../lib/ui/Tile.svelte';
  import ThermalLoop from '../lib/ui/ThermalLoop.svelte';
  import ThermalModelCard from '../lib/ui/ThermalModelCard.svelte';
  import HouseholdObservation from '../lib/ui/HouseholdObservation.svelte';
  import EnergyForecast from '../lib/ui/EnergyForecast.svelte';
  import WeatherSensitivity from '../lib/ui/WeatherSensitivity.svelte';
  import ProfiledEnergy from '../lib/ui/ProfiledEnergy.svelte';
  import { colors } from '../lib/ui/tokens.js';
  import { greywaterState, relativeAgeText } from '../lib/ui/homeCardState.js';
  import { greywaterSchedule } from '../lib/ui/greywaterSchedule.js';
  import { parseThermalModelResult } from '../lib/thermal/modelResult.js';
  import { parseForecast10Day, forecastDaysFromToday } from '../lib/weather/forecastDetail.js';
  import { items, connection, num, fmt, splitRoundedMinutes } from '../lib/openhab';
  import { openChart } from '../lib/ui/chartStore.js';

  // Minute wall clock (mirrors Home.svelte): "last run … ago" must keep
  // advancing on a quiet stream, not only when $items identity changes.
  const WALL_CLOCK_REFRESH_MS = 60000; // one minute
  let wallClock = $state(Date.now());
  let wallClockTimer;

  onMount(() => {
    wallClock = Date.now();
    wallClockTimer = setInterval(() => {
      wallClock = Date.now();
    }, WALL_CLOCK_REFRESH_MS);
  });

  onDestroy(() => {
    if (wallClockTimer) clearInterval(wallClockTimer);
  });

  function onKeyActivate(e, fn) {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      fn();
    }
  }

  // ---- Zone temps (North Mass -> Room Air -> South Wall -> Outdoor) ---------
  const massTemp = $derived(num($items.AmbientWeatherWS2902A_WH31E_193_Temperature));
  const roomTemp = $derived(num($items.AmbientWeatherWS2902A_IndoorSensor_Temperature));
  const wallTemp = $derived(num($items.Shelly_HT1_Indoor_Temperature));
  const outdoorTemp = $derived(num($items.AmbientWeatherWS2902A_WeatherDataWs2902a_Temperature));

  function openZonesChart() {
    openChart({
      title: 'Thermal Loop — Zone Temps (24h)',
      series: [
        { name: 'AmbientWeatherWS2902A_WH31E_193_Temperature', color: '#c2703d', label: 'North Mass' },
        { name: 'AmbientWeatherWS2902A_IndoorSensor_Temperature', color: '#e6edf3', label: 'Room Air' },
        { name: 'Shelly_HT1_Indoor_Temperature', color: '#f59e0b', label: 'South Wall' },
        {
          name: 'AmbientWeatherWS2902A_WeatherDataWs2902a_Temperature',
          color: '#38bdf8',
          label: 'Outdoor',
        },
      ],
      hours: 24,
    });
  }

  // ---- Thermal Mass — the house's heat "state of charge" -------------------
  // Sign convention: delta = mass - room. Positive => mass is warmer than the
  // room, i.e. it is discharging stored heat INTO the room (typically
  // overnight). Negative => mass is cooler, absorbing heat FROM the room
  // (typically daytime charging). Same convention ThermalLoop.svelte uses
  // for its room<->mass arrow.
  const massDelta = $derived(massTemp === null || roomTemp === null ? null : massTemp - roomTemp);
  const EQUILIBRIUM_EPS = 0.3;
  function massDeltaText(d) {
    if (d === null) return '—';
    const r = Math.round(d * 10) / 10;
    if (Math.abs(r) < EQUILIBRIUM_EPS) return 'equilibrium';
    const sign = r > 0 ? '+' : '−';
    const abs = Math.abs(r).toFixed(1);
    return r > 0 ? `${sign}${abs}°F, discharging into room` : `${sign}${abs}°F, absorbing`;
  }
  const massDeltaColor = $derived(
    massDelta === null
      ? colors.label
      : massDelta > EQUILIBRIUM_EPS
        ? '#f59e0b'
        : massDelta < -EQUILIBRIUM_EPS
          ? '#3b82f6'
          : colors.label
  );
  function openMassChart() {
    openChart({
      title: 'Thermal Mass vs Room Air (24h)',
      series: [
        { name: 'AmbientWeatherWS2902A_WH31E_193_Temperature', color: '#c2703d', label: 'North Mass' },
        { name: 'AmbientWeatherWS2902A_IndoorSensor_Temperature', color: '#e6edf3', label: 'Room Air' },
      ],
      hours: 24,
    });
  }

  // ---- Thermal Buffering — passive-envelope quality metric ------------------
  // outdoor 24h swing ÷ indoor 24h swing. Guarded against divide-by-near-zero:
  // an indoor swing under 0.5°F (a very well-buffered/stable day) reports a
  // flat "≥20×" floor instead of an exploding or NaN ratio.
  const MIN_INDOOR_SWING = 0.5;
  const bufferInfo = $derived.by(() => {
    const oHi = num($items.OutdoorTemp_24h_High);
    const oLo = num($items.OutdoorTemp_24h_Low);
    const iHi = num($items.IndoorTemp_24h_High);
    const iLo = num($items.IndoorTemp_24h_Low);
    if (oHi === null || oLo === null || iHi === null || iLo === null) {
      return { text: '—', color: colors.label };
    }
    const outdoorSwing = oHi - oLo;
    const indoorSwing = iHi - iLo;
    if (indoorSwing < MIN_INDOOR_SWING) {
      return { text: '≥20×', color: '#22c55e' }; // ≥20×
    }
    const ratio = outdoorSwing / indoorSwing;
    const color = ratio >= 8 ? '#22c55e' : ratio >= 4 ? '#eab308' : '#f97316';
    return { text: `${ratio.toFixed(1)}×`, color };
  });

  // ---- Thermal Advisory ------------------------------------------------------
  const outdoorForecast = $derived(parseForecast10Day($items.Forecast_10Day_JSON, { nowMs: wallClock }));
  const tomorrowForecast = $derived(forecastDaysFromToday(outdoorForecast, { nowMs: wallClock }).find(day => day.label === 'Tomorrow'));
  const tomorrowHiLo = $derived(tomorrowForecast
    ? `Tomorrow H ${fmt(tomorrowForecast.summary.highF, '°')} / L ${fmt(tomorrowForecast.summary.lowF, '°')}`
    : 'Outdoor forecast unavailable');
  const advisoryActive = $derived(!SHARED_STATE_ENABLED && thermalModelResult.state === 'ready' && thermalModelResult.actionConfidence === 'confirmed');
  const advisoryText = $derived(SHARED_STATE_ENABLED ? displayThermalModelResult.state === 'ready' ? 'Thermal forecast available · conditional' : 'Thermal forecast unavailable' : thermalModelResult.state === 'ready'
    ? `Thermal forecast available · ${thermalModelResult.badge.toLowerCase()}`
    : thermalModelResult.state === 'stale' ? 'Thermal forecast stale' : 'Thermal forecast unavailable');
  const thermalModelResult = $derived(
    parseThermalModelResult($items.Thermal_Model_JSON, wallClock)
  );
  const displayThermalModelResult = $derived(SHARED_STATE_ENABLED ? sharedThermalForecast($operationalHouseholdState,$householdStateClock) : thermalModelResult);

  // ---- Greywater — South and East planters in service; West planned -----------
  // Shared with Home: ON -> Running, OFF -> Idle, NULL/UNDEF/missing ->
  // Unavailable (an unknown switch state must not masquerade as "Idle").
  const gwState = $derived(greywaterState($items.SouthOutlet_Outlet2_Switch));
  const gwRunning = $derived(gwState.label === 'Running');
  const gwEastState = $derived(greywaterState($items.East_Bed_Socket_Outlet_2_Power));
  const gwSchedule = $derived(greywaterSchedule({
    south: $items.SouthOutlet_Outlet2_Switch,
    east: $items.East_Bed_Socket_Outlet_2_Power,
    status: $items.SouthOutlet_AutoStatus,
    now: Math.max(wallClock, Date.now()),
  }));

  function parseKV(raw) {
    if (!raw || raw === 'NULL' || raw === 'UNDEF') return {};
    const map = {};
    String(raw)
      .split(',')
      .forEach((part) => {
        const eq = part.indexOf('=');
        if (eq === -1) return;
        map[part.slice(0, eq).trim()] = part.slice(eq + 1).trim();
      });
    return map;
  }
  function prettify(s) {
    if (!s) return '';
    return String(s).replace(/_/g, ' ');
  }
  function minsToText(v) {
    const n = num(v);
    if (n === null || n < 0) return null;
    // Round to whole minutes first, then carry into hours (never "1h 60m").
    const { total, hours, minutes } = splitRoundedMinutes(n);
    if (total < 60) return `${total}m`;
    return `${hours}h ${minutes}m`;
  }
  const gwStatusText = $derived.by(() => {
    const kv = parseKV($items.SouthOutlet_AutoStatus);
    if (!kv.reason) return '—';
    let text = prettify(kv.reason);
    const fb = minsToText(kv.fallbackInMin);
    if (fb) text += ` · fallback in ${fb}`;
    return text;
  });

  const gwLastAgo = $derived(relativeAgeText($items.SouthOutlet_LastAutoRun, wallClock));

  // ---- Zone humidity ---------------------------------------------------------
  const humidityZones = $derived([
    { label: 'North Mass', value: $items.AmbientWeatherWS2902A_WH31E_193_RelativeHumidity },
    { label: 'Room Air', value: $items.AmbientWeatherWS2902A_IndoorSensor_RelativeHumidity },
    { label: 'South Wall', value: $items.Shelly_HT1_Atmospheric_Humidity },
  ]);
</script>

<div class="earthship-page">
<div class="earthship-grid">
  <div class="cell advisory-cell">
    <Tile label="Thermal Advisory" accent={advisoryActive ? colors.advisory : colors.label}>
      <div class="advisory-body">
        <div class="advisory-main">
          <span class="advisory-dot" class:active={advisoryActive}></span>
          <span class="advisory-text" class:active={advisoryActive}>
            {advisoryText}
          </span>
        </div>
        <div class="advisory-footer">{tomorrowHiLo}</div>
      </div>
    </Tile>
  </div>

  <div class="cell thermal-model-cell">
    <ThermalModelCard result={displayThermalModelResult} nowMs={SHARED_STATE_ENABLED ? $householdStateClock : wallClock} />
  </div>

  <div class="cell loop-cell">
    <Tile label="Passive Thermal Loop" accent={colors.temperature}>
      <ThermalLoop
        mass={massTemp}
        room={roomTemp}
        wall={wallTemp}
        outdoor={outdoorTemp}
        onZoneClick={openZonesChart}
      />
    </Tile>
  </div>

  <div
    class="cell mass-cell clickable"
    role="button"
    tabindex="0"
    onclick={openMassChart}
    onkeydown={(e) => onKeyActivate(e, openMassChart)}
  >
    <Tile label="Thermal Mass" accent="#c2703d">
      <div class="mass-body">
        <div class="mass-temp">{fmt($items.AmbientWeatherWS2902A_WH31E_193_Temperature, '°')}</div>
        <div class="mass-caption">heat state-of-charge</div>
        <div class="mass-delta" style="color: {massDeltaColor}">{massDeltaText(massDelta)}</div>
      </div>
    </Tile>
  </div>

  <div class="cell buffering-cell">
    <Tile label="Thermal Buffering" accent={bufferInfo.color}>
      <div class="buffering-body">
        <div class="buffering-value" style="color: {bufferInfo.color}">{bufferInfo.text}</div>
        <div class="buffering-caption">outdoor swing &divide; indoor swing</div>
      </div>
    </Tile>
  </div>

  <div class="cell greywater-cell">
    <Tile label="Greywater Circulation" accent={colors.water}>
      <div class="greywater-body">
        <div class="gw-pumps">
        <div class="gw-top">
          <span class="gw-dot" class:active={gwRunning}></span>
          <div class="gw-text">
            <div class="gw-name">South planter</div>
            <div class="gw-state">{gwState.label}</div>
          </div>
        </div>
        <div class="gw-top">
          <span class="gw-dot" class:active={gwEastState.label === 'Running'}></span>
          <div class="gw-text">
            <div class="gw-name">East planter</div>
            <div class="gw-state gw-east-state">{gwEastState.label}</div>
          </div>
        </div>
        </div>
        <div class="gw-status" title={gwSchedule.detail}>
          <span class="gw-next">{gwSchedule.next}</span>
          {#if gwSchedule.next !== 'Next unavailable' && gwStatusText !== '—'}
            <span class="gw-reason">{gwStatusText}</span>
          {/if}
        </div>
        <div class="gw-footer">
          <span>last run {gwLastAgo}</span>
          <span class="gw-caption">South + East in service &middot; West planter planned</span>
        </div>
      </div>
    </Tile>
  </div>

  <div class="cell humidity-cell">
    <Tile label="Zone Humidity" accent={colors.water}>
      <div class="humidity-body">
        {#each humidityZones as z (z.label)}
          <div class="humidity-row">
            <span class="humidity-label">{z.label}</span>
            <span class="humidity-value">{fmt(z.value, '%')}</span>
          </div>
        {/each}
      </div>
    </Tile>
  </div>
</div>
<section class="earthship-observation" aria-label="Household intelligence">
  {#if SHARED_STATE_ENABLED}<SharedForecastPanel domain="energy"/>{:else}
  <HouseholdObservation />
  <EnergyForecast />
  <ProfiledEnergy />
  <WeatherSensitivity />
  {/if}
</section>
</div>

<style>
  .earthship-page { block-size: 100%; min-height: 0; min-width: 0; overflow-y: auto; overflow-x: hidden; }
  .earthship-observation { margin-top: 0.75rem; }
  .earthship-grid {
    block-size: 100%;
    min-width: 0;
    min-height: 0;
    display: grid;
    grid-template-columns: repeat(6, minmax(0, 1fr));
    grid-template-rows:
      minmax(0, 1.05fr) minmax(0, 1.6fr) minmax(0, 0.9fr);
    grid-template-areas:
      'advisory advisory model model model model'
      'loop loop loop loop mass buffering'
      'greywater greywater greywater humidity humidity humidity';
    gap: 0.75rem;
    overflow: hidden;
  }
  .cell {
    min-width: 0;
    min-height: 0;
    overflow: hidden;
  }
  .cell :global(.tile) {
    height: 100%;
  }
  .clickable {
    cursor: pointer;
  }
  .clickable:hover :global(.tile) {
    border-color: #333d4f;
  }
  .clickable:focus-visible :global(.tile) {
    outline: 2px solid #3b82f6;
    outline-offset: 2px;
  }

  .advisory-cell {
    grid-area: advisory;
  }
  .thermal-model-cell {
    grid-area: model;
  }
  .loop-cell {
    grid-area: loop;
  }
  .mass-cell {
    grid-area: mass;
  }
  .buffering-cell {
    grid-area: buffering;
  }
  .greywater-cell {
    grid-area: greywater;
  }
  .humidity-cell {
    grid-area: humidity;
  }

  /* ---- Advisory ---- */
  .advisory-body {
    display: flex;
    flex-direction: column;
    justify-content: center;
    height: 100%;
    gap: 0.3rem;
  }
  .advisory-main {
    display: flex;
    align-items: center;
    min-width: 0;
    gap: 0.5rem;
  }
  .advisory-dot {
    width: 0.6rem;
    height: 0.6rem;
    border-radius: 50%;
    background: #374151;
    flex-shrink: 0;
  }
  .advisory-dot.active {
    background: #f97316;
    box-shadow: 0 0 0.4rem #f97316;
  }
  .advisory-text {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    font-size: 0.95rem;
    font-weight: 600;
    color: #8b93a1;
  }
  .advisory-text.active {
    color: #f97316;
  }
  .advisory-footer {
    font-size: 0.72rem;
    color: #6b7280;
  }

  /* ---- Thermal loop ---- */
  .loop-cell :global(.tile-body) {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 0;
  }

  /* ---- Thermal Mass ---- */
  .mass-body {
    display: flex;
    flex-direction: column;
    justify-content: center;
    height: 100%;
    gap: 0.15rem;
  }
  .mass-temp {
    font-size: 2.2rem;
    font-weight: 700;
    line-height: 1;
    font-variant-numeric: tabular-nums;
    color: #c2703d;
  }
  .mass-caption {
    font-size: 0.68rem;
    color: #6b7280;
    text-transform: uppercase;
    letter-spacing: 0.03em;
  }
  .mass-delta {
    margin-top: 0.3rem;
    font-size: 0.82rem;
    font-weight: 600;
  }

  /* ---- Thermal Buffering ---- */
  .buffering-body {
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    text-align: center;
    height: 100%;
    gap: 0.25rem;
  }
  .buffering-value {
    font-size: 2.2rem;
    font-weight: 700;
    line-height: 1;
    font-variant-numeric: tabular-nums;
  }
  .buffering-caption {
    font-size: 0.66rem;
    color: #6b7280;
  }

  /* ---- Greywater ---- */
  .gw-pumps { display: flex; flex-wrap: wrap; gap: 0.5rem 2rem; }
  .gw-name { font-size: 0.72rem; color: #aab4c2; }
  .greywater-cell :global(.tile-body) { display:flex; flex-direction:column; min-height:0; }
  .greywater-body {
    flex:1; min-height:0; overflow:auto;
    display: flex;
    flex-direction: column;
    justify-content: flex-start;
    height: auto;
    gap: 0.5rem;
  }
  .gw-top {
    display: flex;
    align-items: center;
    gap: 0.6rem;
  }
  .gw-dot {
    width: 0.6rem;
    height: 0.6rem;
    border-radius: 50%;
    background: #3b82f6;
    opacity: 0.4;
    flex-shrink: 0;
  }
  .gw-dot.active {
    opacity: 1;
    box-shadow: 0 0 0.4rem #3b82f6;
  }
  .gw-state {
    font-size: 0.95rem;
    font-weight: 600;
    color: #e6edf3;
    line-height: 1.2;
  }
  .gw-status {
    display: flex;
    flex-direction: column;
    min-width: 0;
    font-size: 0.72rem;
    color: #8b93a1;
  }
  .gw-next {
    color: #cbd5e1;
    font-weight: 600;
  }
  .gw-next, .gw-reason {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .gw-footer {
    display: flex;
    flex-direction: column;
    gap: 0.1rem;
    font-size: 0.7rem;
    color: #6b7280;
  }
  .gw-caption {
    color: #94a3b8;
  }

  /* ---- Zone humidity ---- */
  .humidity-body {
    display: flex;
    flex-direction: column;
    justify-content: center;
    height: 100%;
    gap: 0.35rem;
  }
  .humidity-row {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    font-size: 0.85rem;
  }
  .humidity-label {
    color: #8b93a1;
  }
  .humidity-value {
    color: #e6edf3;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
  }
</style>
