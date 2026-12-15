<script>
  import StationStatus from '../lib/ui/StationStatus.svelte';
  import { presentationScope } from '../lib/presentation/state.js';
  const stationStatus = presentationScope('station-status');
  const frontHouseTemperature = presentationScope('front-house-temperature');
  const outdoorExtrema = presentationScope('outdoor-extrema');
  const dailyForecast = presentationScope('forecast-daily');
  const hourlyForecast = presentationScope('forecast-hourly');
  const forecastComparison = presentationScope('forecast-comparison');
  const astronomy = presentationScope('astronomy');
  // Task 5.1 — Weather console: current conditions, 14h hourly strip, 10-day
  // forecast, and measured wind/rain/pressure tiles. Mirrors Home's
  // dark-console aesthetic (Tile/StatTile chrome, tokens.colors,
  // click-to-chart via openChart) but is forecast/observation-focused
  // rather than power-flow-focused, so it gets its own grid.
  import Tile from '../lib/ui/Tile.svelte';
  import StatTile from '../lib/ui/StatTile.svelte';
  import OhIcon from '../lib/ui/OhIcon.svelte';
  import HourlyStrip from '../lib/ui/HourlyStrip.svelte';
  import DailyForecast from '../lib/ui/DailyForecast.svelte';
  import ForecastComparison from '../lib/ui/ForecastComparison.svelte';
  import { colors } from '../lib/ui/tokens.js';
  import { openChart } from '../lib/ui/chartStore.js';
  import { openWeatherDetail } from '../lib/weather/detailStore.js';

  function onKeyActivate(e, fn) {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      fn();
    }
  }

  const forecastStatus = $derived($dailyForecast.snapshot?.data?.status ?? { status: 'unavailable', legacyFallbackAllowed: false, heading: '10-Day Forecast', showComparison: false });

  // ---- 10-day controls with null-safe legacy fallback ---------------------
  const forecastDays = $derived($dailyForecast.snapshot?.data?.days ?? []);

  function selectForecastDay(day) {
    openWeatherDetail({ date: day.date, label: day.label, detailScope: day.detailScope });
  }

  const pressure = $derived($stationStatus.snapshot?.data?.pressure ?? {item:'WeatherStation_PressureAbsoluteV2',label:'Station pressure',chartTitle:'Station pressure (absolute)',valueLabel:'—'});
  const rainFooter = $derived($stationStatus.snapshot?.data?.rainDisplay?.weatherFooter ?? 'event — · wk — · mo —');
  const baroTrend = $derived(pressure.status?.label ?? '3h trend unavailable');

  // ---- Click-to-chart handlers ---------------------------------------------
  function openWindChart() { openChart({ chart: 'wind' }); }
  function openRainChart() { openChart({ chart: 'rain' }); }
  function openPressureChart() { openChart({ chart: 'pressure' }); }
</script>

<div class="weather-grid" data-bundle-id={$dailyForecast.snapshot?.provenance?.bundleId ?? undefined} data-weather-id={$dailyForecast.snapshot?.provenance?.weatherId ?? undefined}>
  <div class="cell current-cell">
    <Tile label="Current Conditions" accent={colors.temperature}>
      <div class="current-body">
        <div class="cur-main">
          <span class="cur-icon">
            <OhIcon
              icon={$astronomy.snapshot?.data?.skyIcon ?? 'iconify:mdi:weather-partly-cloudy'}
              size="2.4rem"
              color={$astronomy.snapshot?.data?.skyColor ?? 'currentColor'}
            />
          </span>
          <span class="cur-temp">{($stationStatus.snapshot?.data?.display?.outdoorTemperature ?? '—')}</span>
          <div class="cur-meta">
            <div class="cur-feels">
              feels like {($stationStatus.snapshot?.data?.display?.apparentTemperature ?? '—')}
            </div>
            <div class="cur-hilo">
              H {$outdoorExtrema.snapshot?.data?.highLabel ?? '—'} &nbsp;/&nbsp; L {$outdoorExtrema.snapshot?.data?.lowLabel ?? '—'}
            </div>
            <div class="cur-hum">
              {($stationStatus.snapshot?.data?.display?.outdoorHumidity ?? '—')} RH
            </div>
          </div>
        </div>
        <div class="front-temperature">
          <span>Front of house · T-Echo 1</span>
          <strong>{$frontHouseTemperature.snapshot?.data?.temperatureLabel ?? 'Unavailable'}</strong>
        </div>
        <StationStatus presentation={$stationStatus} />
      </div>
    </Tile>
  </div>

  <div class="cell hourly-cell">
    <Tile label={$hourlyForecast.snapshot?.status === 'stale' ? 'Last hourly forecast' : 'Next 14 Hours'} accent={colors.forecast}>
      <div class="hourly-wrap">
        {#if $hourlyForecast.snapshot?.status === 'stale'}
          <HourlyStrip presentation={$hourlyForecast.snapshot.data} height={96} />
        {:else if forecastStatus.status === 'stale'}
          <div class="forecast-unavailable" role="status">Forecast stale</div>
        {:else if forecastStatus.status !== 'ready' && !forecastStatus.legacyFallbackAllowed}
          <div class="forecast-unavailable" role="status">Forecast unavailable</div>
        {:else}
          <HourlyStrip presentation={$hourlyForecast.snapshot?.data ?? null} height={96} />
        {/if}
      </div>
    </Tile>
  </div>

  <div class="cell daily-cell">
    <Tile label={forecastStatus.heading} accent={colors.forecast}>
      {#if $dailyForecast.snapshot?.status === 'stale'}
        <div class="retained-forecast" role="status" title={$dailyForecast.snapshot.data.lastForecastTitle}>{$dailyForecast.snapshot.data.lastForecastLabel}</div>
      {/if}
      <DailyForecast days={forecastDays} variant="weather" onselect={selectForecastDay} />
      {#if forecastStatus.showComparison && $forecastComparison.snapshot?.data?.visible}
        <ForecastComparison presentation={$forecastComparison.snapshot?.data ?? null} />
      {/if}
    </Tile>
  </div>

  <div
    class="cell wind-cell clickable"
    role="button"
    tabindex="0"
    onclick={openWindChart}
    onkeydown={(e) => onKeyActivate(e, openWindChart)}
  >
    <StatTile
      label="Wind"
      value={($stationStatus.snapshot?.data?.display?.windSpeed ?? '—')}
      unit=" mph"
      accent={colors.wind}
      footer={`gust ${($stationStatus.snapshot?.data?.display?.windGust ?? '—')}`}
    />
  </div>

  <div
    class="cell rain-cell clickable"
    title="Recorded rainfall: accepted continuous counter increments; unknown gaps are excluded. Complete interval coverage remains separately qualified."
    role="button"
    tabindex="0"
    onclick={openRainChart}
    onkeydown={(e) => onKeyActivate(e, openRainChart)}
  >
    <StatTile
      label="Rain"
      value={$stationStatus.snapshot?.data?.rainLabels?.day ?? '—'}
      unit=""
      accent={colors.rain}
      footer={rainFooter}
    />
  </div>

  <div
    class="cell pressure-cell clickable"
    title={pressure.chartTitle}
    aria-label={`Open ${pressure.chartTitle} chart`}
    role="button"
    tabindex="0"
    onclick={openPressureChart}
    onkeydown={(e) => onKeyActivate(e, openPressureChart)}
  >
    <StatTile
      label={pressure.label}
      value={pressure.valueLabel}
      unit=" inHg"
      accent={colors.label}
      footer={baroTrend}
    />
  </div>
</div>

<style>
  .daily-cell { position: relative; }
  .weather-grid {
    block-size: 100%;
    min-width: 0;
    min-height: 0;
    display: grid;
    grid-template-columns: repeat(6, minmax(0, 1fr));
    grid-template-rows:
      minmax(0, 0.75fr) minmax(0, 1.05fr)
      minmax(0, 1.2fr) minmax(0, 0.6fr);
    grid-template-areas:
      'current current current current current current'
      'hourly hourly hourly hourly hourly hourly'
      'daily daily daily daily daily daily'
      'wind wind rain rain pressure pressure';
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

  .current-cell {
    grid-area: current;
  }
  .hourly-cell {
    grid-area: hourly;
  }
  .daily-cell {
    grid-area: daily;
    position: relative;
  }
  .wind-cell {
    grid-area: wind;
  }
  .rain-cell {
    grid-area: rain;
  }
  .pressure-cell {
    grid-area: pressure;
  }

  /* ---- Current conditions ---- */
  .current-body {
    display: flex;
    column-gap: clamp(0.75rem, 2vw, 2rem);
    align-items: center;
    height: 100%;
    min-width: 0;
    min-height: 0;
    overflow: hidden;
  }
  .front-temperature {
    display: grid;
    gap: 0.2rem;
    align-content: center;
    min-width: 0;
    font-size: 0.75rem;
  }
  .front-temperature strong {
    font-size: 1rem;
    font-variant-numeric: tabular-nums;
  }
  .cur-main {
    display: flex;
    align-items: center;
    min-width: 0;
    min-height: 0;
    gap: 0.9rem;
  }
  .cur-icon {
    display: inline-flex;
    align-items: center;
    line-height: 1;
  }
  .cur-temp {
    font-size: 3.4rem;
    font-weight: 700;
    line-height: 1;
    font-variant-numeric: tabular-nums;
    color: #f59e0b;
  }
  .cur-meta {
    display: flex;
    flex-direction: column;
    gap: 0.2rem;
    font-size: 0.9rem;
    color: #c7cfd9;
  }
  .cur-feels {
    color: #8b93a1;
  }
  .cur-hum {
    color: #8b93a1;
  }

  /* ---- Hourly strip ---- */
  .hourly-wrap {
    height: 100%;
    min-width: 0;
    min-height: 0;
    overflow: hidden;
  }
  .retained-forecast { color: #fbbf24; font-size: .75rem; }
  .forecast-unavailable {
    display: grid;
    place-items: center;
    height: 100%;
    color: #94a3b8;
    font-size: 0.75rem;
  }

</style>
