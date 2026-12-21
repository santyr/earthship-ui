<script>
  import StationStatus from '../lib/ui/StationStatus.svelte';
  import { presentationScope, presentationScopeWithLegacy } from '../lib/presentation/state.js';
  const stationStatus = presentationScope('station-status');
  const dailyForecast = presentationScope('forecast-daily');
  const zoneStatus = presentationScope('zones');
  const astronomy = presentationScope('astronomy');
  const terrain = presentationScope('terrain-daylight');
  const goatFeedings = presentationScope('goat-feedings');
  const energyForecast = presentationScope('energy-forecast');
  // Task 3.1 — LIVE dense Home console. Binds real openHAB items (Task 0.1-3.0
  // infra), renders real icons via OhIcon, and makes weather/battery/solar/
  // wind/rain/baro tiles clickable -> openChart(). Indoor added alongside
  // Outdoor per operator request. No controls row (Home is data-only; toggles
  // move to a separate Controls screen).
  import Tile from '../lib/ui/Tile.svelte';
  import Clock from '../lib/ui/Clock.svelte';
  import StatTile from '../lib/ui/StatTile.svelte';
  import Arc from '../lib/ui/Arc.svelte';
  import BitcoinCandles from '../lib/ui/BitcoinCandles.svelte';
  import CompassRose from '../lib/ui/CompassRose.svelte';
  import GoatFeedingsCard from '../lib/ui/GoatFeedingsCard.svelte';
  import SeasonCountdown from '../lib/ui/SeasonCountdown.svelte';
  import OhIcon from '../lib/ui/OhIcon.svelte';
  import DailyForecast from '../lib/ui/DailyForecast.svelte';
  import { colors } from '../lib/ui/tokens.js';
  import PreparedSparkline from '../lib/ui/PreparedSparkline.svelte';
  import { openChart } from '../lib/ui/chartStore.js';
  import { openWeatherDetail } from '../lib/weather/detailStore.js';

  // Fit the wider of the two energy rows, including current values and icons.
  // Actions run only in the browser; the SSR/default style remains readable
  // and horizontally scrollable until layout is available.
  function fitEnergyLine(node) {
    const line = node.firstElementChild;
    let active = true;
    let frame = null;
    let lastWidth = -1;
    const fit = () => {
      if (!active || !node.isConnected || !line?.isConnected) return;
      const available = node.clientWidth;
      if (available <= 1) return;
      const minimum = window.innerWidth < 500 ? 6 : 2;
      line.style.fontSize = '12px';
      const natural = line.getBoundingClientRect().width;
      if (!natural) return;
      let size = Math.min(12, Math.max(minimum, Math.floor(12 * (available - 1) / natural * 100) / 100));
      line.style.fontSize = `${size}px`;
      // At most two corrections account for rounded glyph/emoji widths.
      for (let attempt = 0; attempt < 2; attempt += 1) {
        const actual = line.getBoundingClientRect().width;
        if (actual <= available || size <= minimum) break;
        size = Math.max(minimum, Math.floor(size * (available - 1) / actual * 100) / 100);
        line.style.fontSize = `${size}px`;
      }
    };
    const schedule = () => {
      if (!active || frame !== null) return;
      if (typeof requestAnimationFrame !== 'function') { fit(); return; }
      frame = requestAnimationFrame(() => { frame = null; if (active) fit(); });
    };
    const observer = typeof ResizeObserver === 'function' ? new ResizeObserver(() => {
      const width = node.clientWidth;
      if (width !== lastWidth) { lastWidth = width; schedule(); }
    }) : null;
    observer?.observe(node);
    window.addEventListener('resize', schedule);
    document.fonts?.ready?.then(schedule);
    schedule();
    return {
      update: schedule,
      destroy() {
        active = false;
        observer?.disconnect();
        window.removeEventListener('resize', schedule);
        if (frame !== null && typeof cancelAnimationFrame === 'function') cancelAnimationFrame(frame);
        frame = null;
      },
    };
  }

  // ---- Small null-safe formatting helpers ----------------------------------


  function onKeyActivate(e, fn) {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      fn();
    }
  }

  const homeLive = presentationScopeWithLegacy('home-metrics', 'home-live');
  const liveHome = $derived($homeLive.snapshot?.data);
  const gwSchedule = $derived(liveHome?.greywater?.schedule ?? { label: 'Unavailable', next: 'Next unavailable' });
  const gwColor = $derived(liveHome?.greywater?.color ?? '#8b93a1');
  const gwAccessibleLabel = $derived(liveHome?.greywater?.accessibleLabel ?? 'Greywater status unavailable');
  const gwTitle = $derived(liveHome?.greywater?.title ?? 'Controller scheduling presentation unavailable');

  const livePower = $derived(liveHome?.power);
  const battFlow = $derived(livePower?.battery ?? { text: '—', glyph: '', color: '#8b93a1' });
  const netColor = $derived(livePower?.netColor ?? '#8b93a1');
  const history = $derived(liveHome?.history);
  const sparklineScope = presentationScopeWithLegacy('home-sparklines', 'home-live');
  const sparklines = $derived($sparklineScope.snapshot?.data?.history);
  const dailyEnergy = $derived(history?.energy);
  const netTodayColor = $derived(dailyEnergy?.netColor ?? '#8b93a1');
  const powerFlowLabel = $derived(livePower?.accessibleLabel ?? 'Power data unavailable');
  const dailyEnergyLabel = $derived(dailyEnergy?.accessibleLabel ?? 'Daily energy unavailable');

  const outdoorConditionIcon = $derived($astronomy.snapshot?.data?.skyIcon ?? 'iconify:mdi:weather-partly-cloudy');
  const outdoorIconColor = $derived($stationStatus.snapshot?.data?.display?.outdoorColor ?? '#8b93a1');
  const uvColor = $derived($stationStatus.snapshot?.data?.display?.uvColor ?? '#8b93a1');
  const indoorIconColor = $derived($stationStatus.snapshot?.data?.display?.indoorColor ?? '#8b93a1');

  const batteryCard = $derived(liveHome?.battery);
  const socColor = $derived(batteryCard?.color ?? '#6b7280');
  const batteryChartLabel = $derived(batteryCard?.chartLabel ?? 'Open Battery chart; current SoC unavailable');
  const battIndicator = $derived(batteryCard?.direction ?? { glyph: '', color: '#6b7280' });

  const windPresentation = $derived($stationStatus.snapshot?.data?.wind);
  const windMaxColor = $derived(history?.gustColor ?? '#8b93a1');

  const pressure = $derived($stationStatus.snapshot?.data?.pressure ?? {item:'WeatherStation_PressureAbsoluteV2',label:'Station pressure',chartTitle:'Station pressure (absolute)',valueLabel:'—'});
  const rainIconColor = $derived($stationStatus.snapshot?.data?.rainDisplay?.color ?? '#8b93a1');
  const rainRateLabel = $derived($stationStatus.snapshot?.data?.rainDisplay?.rateLabel ?? null);
  const rainValue = $derived($stationStatus.snapshot?.data?.rainDisplay?.homeValue ?? '—');
  const rainFooter = $derived($stationStatus.snapshot?.data?.rainDisplay?.homeFooter ?? 'Week —');

  const curtailActive = $derived($energyForecast.snapshot?.data?.curtailmentActive ?? false);
  const curtailText = $derived($energyForecast.snapshot?.data?.curtailmentLabel ?? '—');
  const curtailColor = $derived($energyForecast.snapshot?.data?.curtailmentColor ?? '#8b93a1');
  const solarColor = $derived(livePower?.solarColor ?? '#8b93a1');

  const pressureStatus = $derived(pressure.status ?? {color:'#8b93a1',icon:'iconify:mdi:gauge',label:'3h trend unavailable'});

  const zonesList = $derived($zoneStatus.snapshot?.data?.rows ?? [{label:'Hallway',temperatureLabel:'—',deltaLabel:'—'}, {label:'N.Wall',temperatureLabel:'—',deltaLabel:'—'}, {label:'S.Glass',temperatureLabel:'—',deltaLabel:'—'}, {label:'Mushrooms',temperatureLabel:'—',deltaLabel:'—'}]);

  const forecastDays = $derived($dailyForecast.snapshot?.data?.days ?? []);

  function selectForecastDay(day) {
    openWeatherDetail({ date: day.date, label: day.label, detailScope: day.detailScope });
  }

  // ---- Bitcoin card (mirrors Indoor's slot under Battery) ------------------
  const BTC_ACCENT = '#f7931a';
  const bitcoinCard = presentationScope('bitcoin-card');
  const btcFeed = $derived($bitcoinCard.snapshot?.data?.feed ?? { status: 'unavailable', label: 'Feed unavailable', detail: 'Bitcoin presentation unavailable.' });
  const btcPriceText = $derived($bitcoinCard.snapshot?.data?.priceLabel ?? '—');
  const btcPctText = $derived($bitcoinCard.snapshot?.data?.changeLabel ?? '—');
  const btcPctColor = $derived($bitcoinCard.snapshot?.data?.changeColor ?? '#8b93a1');

  const sunRiseText = $derived($terrain.snapshot?.data?.riseLabel ?? '—');
  const sunSetText = $derived($terrain.snapshot?.data?.setLabel ?? '—');
  const moonText = $derived($astronomy.snapshot?.data?.moonLabel ?? '—');
  const daylight = $derived($terrain.snapshot?.data?.daylightLabel ?? '—');
  const daylightTitle = $derived($astronomy.snapshot?.data?.daylightTitle ?? 'Astronomical daylight unavailable. Terrain is a map estimate.');

  // ---- Click-to-chart handlers ----------------------------------------------
  function openOutdoorChart() { openChart({ chart: 'outdoor' }); }
  function openIndoorChart() { openChart({ chart: 'indoor' }); }
  function openBatteryChart() { openChart({ chart: 'battery' }); }
  function openWindChart() { openChart({ chart: 'wind' }); }
  function openRainChart() { openChart({ chart: 'rain' }); }
  function openSolarChart() { openChart({ chart: 'solar' }); }
  function openBaroChart() { openChart({ chart: 'pressure' }); }
  function openBitcoinChart() { openChart({ chart: 'bitcoin' }); }
</script>

<div data-bundle-id={$dailyForecast.snapshot?.provenance?.bundleId ?? undefined} data-weather-id={$dailyForecast.snapshot?.provenance?.weatherId ?? undefined} class="home-grid">
  <div class="cell powerflow-cell">
      <Tile label="Power Flow" accent={colors.solar} hideLabel fill clip centerBody padding="0.55rem 0.65rem">
        <div class="powerflow-body">
          <div class="powerflow-clock"><Clock large showDate={false} /></div>
          <div class="powerflow-metrics" role="region" tabindex="0" aria-label="Power and daily energy" use:fitEnergyLine={[powerFlowLabel, dailyEnergyLabel]}>
            <div class="pf-energy-line">
              <div class="pf-line1" role="group" aria-label={powerFlowLabel} title={powerFlowLabel}>
                <span class="pf-seg" style="color: {colors.solar}">&#9728; {livePower?.solarLabel ?? '—'}</span>
                <span class="pf-seg" style="color: {battFlow.color}">&#128267; {battFlow.text} {battFlow.glyph}</span>
                <span class="pf-seg pf-load">&#127968; {livePower?.loadLabel ?? '—'}</span>
                <span class="pf-net" style="color: {netColor}">net {livePower?.netLabel ?? '—'}</span>
              </div>
              <div class="pf-line2" role="group" aria-label={dailyEnergyLabel} title={dailyEnergyLabel}>
                <span class="pf-label">Today:</span>
                <span class="pf-daily">{dailyEnergy?.pvLabel ?? '—'} in</span>
                <span class="pf-daily">{dailyEnergy?.loadLabel ?? '—'} used</span>
                <span class="pf-daily" style="color: {netTodayColor}">{dailyEnergy?.netLabel ?? '—'} net</span>
              </div>
            </div>
          </div>
        </div>
      </Tile>
  </div>

  <div class="cell goat-cell">
    <GoatFeedingsCard
      presentation={$goatFeedings.snapshot?.data ?? null}
    />
  </div>

  <div class="cell greywater-cell">
    <Tile label="Greywater" accessibleLabel={gwAccessibleLabel} accent={colors.water} hideLabel fill clip centerBody padding="0.55rem 0.65rem">
      <div class="greywater-body">
        <span class="gw-icon" style="color: {gwColor}">
          <OhIcon icon="iconify:mdi:fountain" size="1.35rem" />
        </span>
        <div class="gw-text">
          <div class="gw-state" style="color: {gwColor}">{gwSchedule.label}</div>
          <div class="gw-next" title={gwTitle}>{gwSchedule.next}</div>
        </div>
      </div>
    </Tile>
  </div>

  <div
    class="cell outdoor-cell clickable"
    role="button"
    tabindex="0"
    aria-label="Open Outdoor temperature chart"
    onclick={openOutdoorChart}
    onkeydown={(e) => onKeyActivate(e, openOutdoorChart)}
  >
    <Tile label="Outdoor" accent={colors.temperature} hideLabel fill clip centerBody padding="0.7rem">
      <div class="outdoor-body">
        <div class="outdoor-top">
          <div class="outdoor-main">
            <span class="cond-icon"><OhIcon icon={outdoorConditionIcon} size="2rem" color={outdoorIconColor} /></span>
            <span class="big-temp">{($stationStatus.snapshot?.data?.display?.outdoorTemperature ?? '—')}</span>
            <div class="outdoor-chips">
              <span class="uv-chip" style="color: {uvColor}">UV {($stationStatus.snapshot?.data?.display?.uv ?? '—')}</span>
              {#if rainRateLabel}
                <span class="rain-rate-chip" style="color: {colors.rain}; border-color: {colors.rain}">{rainRateLabel}</span>
              {/if}
            </div>
          </div>
          <div class="outdoor-meta">
            <div class="outdoor-sub">
              feels like {($stationStatus.snapshot?.data?.display?.apparentTemperature ?? '—')}
              &middot; {($stationStatus.snapshot?.data?.display?.outdoorHumidity ?? '—')} RH
            </div>
            <div class="outdoor-hilo">
              H {history?.outdoor?.highLabel ?? '—'} / L {history?.outdoor?.lowLabel ?? '—'}
            </div>
          </div>
        </div>
        <StationStatus presentation={$stationStatus} />
        <div class="outdoor-spark"><PreparedSparkline presentation={sparklines?.outdoorSpark} color={outdoorIconColor} /></div>
      </div>
    </Tile>
  </div>

  <div
    class="cell indoor-cell clickable"
    role="button"
    tabindex="0"
    aria-label="Open Indoor temperature chart"
    onclick={openIndoorChart}
    onkeydown={(e) => onKeyActivate(e, openIndoorChart)}
  >
    <Tile label="Indoor" accent={colors.temperature} hideLabel fill clip centerBody padding="0.65rem">
      <div class="indoor-body">
        <div class="indoor-copy">
          <div class="indoor-reading">
            <span class="indoor-icon" style="color: {indoorIconColor}">
              <OhIcon icon="iconify:mdi:home-thermometer" size="2rem" />
            </span>
            <div class="indoor-temp">{($stationStatus.snapshot?.data?.display?.indoorTemperature ?? '—')}</div>
          </div>
          <div class="indoor-meta">
            <div class="indoor-hum">{($stationStatus.snapshot?.data?.display?.indoorHumidity ?? '—')} RH</div>
            <div class="indoor-hilo">H {history?.indoor?.highLabel ?? '—'} / L {history?.indoor?.lowLabel ?? '—'}</div>
          </div>
        </div>
        <div class="indoor-spark">
          <PreparedSparkline presentation={sparklines?.indoorSpark} color={indoorIconColor} />
        </div>
      </div>
    </Tile>
  </div>

  <div
    class="cell battery-cell clickable"
    role="button"
    tabindex="0"
    aria-label={batteryChartLabel}
    onclick={openBatteryChart}
    onkeydown={(e) => onKeyActivate(e, openBatteryChart)}
  >
    <Tile label="Battery" accent={socColor} hideLabel fill clip centerBody padding="0.65rem">
      <div class="battery-body">
        <div class="battery-top">
          <div class="battery-arc"
            style:--arc-value-size={batteryCard?.valueLabel?.length >= 5 ? '1rem' : batteryCard?.valueLabel?.length === 4 ? '1.15rem' : undefined}
            title={batteryCard?.title ?? undefined}>
            <Arc value={batteryCard?.value ?? null} valueLabel={batteryCard?.valueLabel ?? '—'} color={socColor} label="" sublabel={batteryCard?.currentLabel ?? '—'} />
          </div>
          <div class="battery-meta">
            {#if batteryCard?.heldLabel}<span class="batt-held" role="status" title={batteryCard.title}>{batteryCard.heldLabel}</span>{/if}
            <div class="batt-status">
              <span class="batt-icon" class:charging={batteryCard?.charging ?? false} style="color: {socColor}">
                <OhIcon icon={batteryCard?.icon ?? 'iconify:mdi:battery-unknown'} size="1.35rem" />
              </span>
              <span class="batt-indicator" title="Solar charger status" style="color: {battIndicator.color}">{battIndicator.glyph} <span class="charger-stage" style:color={batteryCard?.chargerColor ?? '#c7cfd9'}>{batteryCard?.chargerLabel ?? 'unavailable'}</span></span>
            </div>
            <span class="batt-runtime batt-runtime-empty"><strong>Empty</strong> {batteryCard?.emptyLabel ?? '—'}</span>
            <span class="batt-runtime batt-runtime-full"><strong>Full</strong> {batteryCard?.fullLabel ?? '—'}</span>
          </div>
        </div>
        <div class="battery-spark"><PreparedSparkline presentation={batteryCard?.spark} color={socColor} /></div>
      </div>
    </Tile>
  </div>

  <div
    class="cell bitcoin-cell clickable"
    role="button"
    tabindex="0"
    aria-label="Open Bitcoin history chart"
    onclick={openBitcoinChart}
    onkeydown={(e) => onKeyActivate(e, openBitcoinChart)}
  >
    <Tile label="Bitcoin" accent={BTC_ACCENT} hideLabel fill clip centerBody padding="0.65rem">
      <div class="bitcoin-body" title={btcFeed.detail}>
        <div class="btc-top">
          <span class="btc-icon" style="color: {btcPctColor}">
            <OhIcon icon="iconify:mdi:bitcoin" size="1.5rem" />
          </span>
          <span class="btc-price">{btcPriceText}</span>
          <span class="btc-pct" style="color: {btcPctColor}">{btcPctText}</span>
        </div>
        <div class="btc-candles">
          <BitcoinCandles />
          {#if btcFeed.label}
            <span class="btc-feed-status">{btcFeed.label}</span>
          {/if}
        </div>
      </div>
    </Tile>
  </div>

  <div
    class="cell wind-cell clickable"
    role="button"
    tabindex="0"
    aria-label="Open Wind chart"
    onclick={openWindChart}
    onkeydown={(e) => onKeyActivate(e, openWindChart)}
  >
    <Tile label="Wind" accent={colors.wind} hideLabel fill clip centerBody padding="0.5rem 0.6rem">
      <div class="wind-body">
        <div class="compass-cap">
          <CompassRose presentation={windPresentation?.compass} showGust={false} accent={windPresentation?.accent ?? '#8b93a1'} />
        </div>
        <div class="wind-meta">
          <span class="wind-gust" style="color: {windPresentation?.gustColor ?? '#8b93a1'}">gust {windPresentation?.gustLabel ?? '—'}</span>
          <span class="wind-separator" aria-hidden="true">·</span>
          <span class="wind-max" style="color: {windMaxColor}">max {history?.gustLabel ?? '—'} mph</span>
        </div>
      </div>
    </Tile>
  </div>

  <div
    class="cell baro-cell clickable"
    role="button"
    tabindex="0"
    aria-label={`Open ${pressure.chartTitle} chart`}
    title={pressure.chartTitle}
    onclick={openBaroChart}
    onkeydown={(e) => onKeyActivate(e, openBaroChart)}
  >
    <Tile label="Baro" accessibleLabel={pressure.label} accent={pressureStatus.color} hideLabel fill clip centerBody padding="0.65rem">
      <div class="baro-body">
        <div class="baro-head">
          <span class="baro-status-icon" style="color: {pressureStatus.color}"><OhIcon icon={pressureStatus.icon} size="1.15rem" /></span>
          <div class="baro-value">
            {pressure.valueLabel} <span class="unit">inHg</span>
          </div>
        </div>
        <div class="baro-spark"><PreparedSparkline presentation={sparklines?.pressureSpark} color={colors.label} /></div>
        <div class="baro-trend" style="color: {pressureStatus.color}">{pressureStatus.label}</div>
      </div>
    </Tile>
  </div>

  <div
    class="cell rain-cell clickable"
    role="button"
    tabindex="0"
    aria-label="Open Rain chart"
    aria-description="Recorded rainfall and estimated harvested gallons. Only observed rain increments are counted; unknown gaps are excluded. Harvesting estimate uses 3,500 sq ft, 0.623 gal per sq ft-inch and 80% collection efficiency."
    title="Recorded rainfall and estimated harvested gallons. Only observed rain increments are counted; unknown gaps are excluded. Harvesting estimate uses 3,500 sq ft, 0.623 gal per sq ft-inch and 80% collection efficiency."
    onclick={openRainChart}
    onkeydown={(e) => onKeyActivate(e, openRainChart)}
  >
    <StatTile
      label="Rain"
      value={rainValue}
      unit=""
      accent={colors.rain}
      iconName="iconify:mdi:weather-rainy"
      iconColor={rainIconColor}
      footer={rainFooter}
      valueSize="1rem"
      footerSize="0.72rem"
      wrapValue={true}
      stackValue
      centerContent
      hideLabel fill clip
      padding="0.65rem"
    />
  </div>

  <div class="cell sunmoon-cell">
    <Tile label="Sun &amp; Moon" accent={colors.label} hideLabel fill clip centerBody padding="0.65rem">
      <div class="sunmoon-body">
        <div class="sm-row">
          <span class="sm-icon"><OhIcon icon={$astronomy.snapshot?.data?.sunPhaseIcon ?? null} size="1em" /></span>
          <span class="sm-times" title={daylightTitle}>&uarr;{sunRiseText} &darr;{sunSetText}</span>
        </div>
        <div class="sm-row">
          <span class="sm-icon"><OhIcon icon={$astronomy.snapshot?.data?.moonPhaseIcon ?? null} size="1em" /></span>
          <span class="sm-moon" title={moonText}>{moonText}</span>
        </div>
        <div class="sm-row sm-daylight" data-testid="terrain-daylight" title={daylightTitle}>direct sun {daylight}</div>
        <SeasonCountdown />
      </div>
    </Tile>
  </div>

  <div
    class="cell solar-cell clickable"
    role="button"
    tabindex="0"
    aria-label="Open Solar chart"
    onclick={openSolarChart}
    onkeydown={(e) => onKeyActivate(e, openSolarChart)}
  >
    <Tile label="Solar" accent={colors.solar} hideLabel fill clip centerBody padding="0.65rem">
      <div class="solar-body">
        <div class="solar-head">
          <span class="solar-icon" style="color: {solarColor}"><OhIcon icon="iconify:mdi:solar-power-variant" size="1.25rem" /></span>
          <div class="solar-main">{dailyEnergy?.pvValueLabel ?? '—'}<span class="unit"> kWh</span></div>
        </div>
        <div class="solar-sub" title={$energyForecast.snapshot?.data?.lastForecastTitle}>{$energyForecast.snapshot?.data?.remainingLabel ?? $dailyForecast.snapshot?.data?.homeSolarLabel ?? 'PV forecast unavailable'}</div>
        <div class="solar-current" style="color: {solarColor}">{livePower?.solarLabel ?? '—'} now</div>
        <div class="curtail-lamp" style="color: {curtailColor}" title="Predicted curtailment · next 24 hours · current-load estimate, uncalibrated">
          <span class="lamp-dot" class:active={curtailActive}></span>
          curtail {curtailText} · 24h
        </div>
      </div>
    </Tile>
  </div>

  <div class="cell zones-cell">
    <Tile label="Zones" accent={colors.temperature} hideLabel fill clip centerBody padding="var(--home-zones-padding, 0.65rem)">
      <div class="zones-body">
        {#each zonesList as z (z.label)}
          <div class="zone-row">
            <span class="zone-label">{z.label}</span>
            <span class="zone-temp">{z.temperatureLabel}</span>
            <span class="zone-delta" class:up={z.up} class:down={z.down}
              >{z.deltaLabel}</span
            >
          </div>
        {/each}
      </div>
    </Tile>
  </div>

  <div class="cell forecast-cell">
    <Tile label="Forecast" accent={colors.forecast} hideLabel fill clip centerBody padding="var(--home-forecast-padding, 0.55rem 0.65rem)">
      <div class="home-forecast">
        {#if $dailyForecast.snapshot?.status === 'stale'}
          <div class="retained-forecast" role="status" title={$dailyForecast.snapshot.data.lastForecastTitle}>{$dailyForecast.snapshot.data.lastForecastLabel}</div>
        {/if}
        <DailyForecast days={forecastDays} variant="home" onselect={selectForecastDay} />
      </div>
    </Tile>
  </div>
</div>

<style>
  .home-grid {
    width: 100%;
    height: 100%;
    min-width: 0;
    min-height: 0;
    display: grid;
    grid-template-columns: repeat(6, minmax(0, 1fr));
    grid-template-rows:
      minmax(5.75rem, 0.38fr)
      repeat(6, minmax(0, 0.425fr))
      minmax(0, 0.72fr);
    grid-template-areas:
      'topbar topbar topbar topbar goat greywater'
      'outdoor outdoor battery battery wind baro'
      'outdoor outdoor battery battery wind baro'
      'outdoor outdoor battery battery rain sunmoon'
      'indoor indoor bitcoin bitcoin rain sunmoon'
      'indoor indoor bitcoin bitcoin solar zones'
      'indoor indoor bitcoin bitcoin solar zones'
      'forecast forecast forecast forecast forecast forecast';
    gap: 0.55rem;
    overflow: hidden;
  }
  .cell {
    min-width: 0;
    min-height: 0;
    overflow: hidden;
  }
  .clickable {
    cursor: pointer;
    border-radius: 0.75rem;
  }
  .clickable:hover { filter: brightness(1.07); }
  .clickable:focus-visible {
    outline: 2px solid #3b82f6;
    outline-offset: 2px;
  }

  .powerflow-cell {
    grid-area: topbar;
  }
  .goat-cell {
    grid-area: goat;
  }
  .greywater-cell {
    grid-area: greywater;
  }
  .outdoor-cell {
    grid-area: outdoor;
  }
  .indoor-cell {
    grid-area: indoor;
  }
  .battery-cell {
    grid-area: battery;
  }
  .bitcoin-cell {
    grid-area: bitcoin;
  }
  .wind-cell {
    grid-area: wind;
  }
  .baro-cell {
    grid-area: baro;
  }
  .rain-cell {
    grid-area: rain;
  }
  .sunmoon-cell {
    grid-area: sunmoon;
  }
  .solar-cell {
    grid-area: solar;
  }
  .zones-cell {
    grid-area: zones;
  }
  .home-forecast { display: flex; flex-direction: column; width: 100%; height: 100%; min-width: 0; min-height: 0; }
  .retained-forecast { color: #fbbf24; font-size: .75rem; }
  .forecast-cell {
    grid-area: forecast;
  }

  /* ---- Power-flow strip; advisories live only in the fixed header. ---- */
  .powerflow-body {
    display: grid;
    grid-template-columns: max-content minmax(0, 1fr);
    align-items: center;
    gap: 1rem;
    min-width: 0;
  }
  .powerflow-clock {
    padding-right: 1rem;
    border-right: 1px solid #30394a;
  }
  .powerflow-clock :global(.clock.large .time) {
    font-size: 4rem;
  }
  .powerflow-metrics {
    display: flex;
    align-items: baseline;
    min-width: 0;
    overflow-x: auto;
    white-space: nowrap;
    font-size: 0.75rem;
    line-height: 1.35;
    font-variant-numeric: tabular-nums;
    scrollbar-width: thin;
  }
  .pf-energy-line {
    display: inline-flex;
    flex-direction: column;
    align-items: flex-start;
    flex: 0 0 auto;
    gap: 0.2em;
    font-size: 12px;
    padding-right: 1px;
    white-space: nowrap;
  }
  .pf-line1, .pf-line2 {
    display: flex;
    align-items: baseline;
    flex: 0 0 auto;
    gap: 0.3em;
    white-space: nowrap;
  }
  .pf-line1 { font-weight: 600; color: #e6edf3; }
  .pf-line2, .pf-label { color: #aab4c2; }
  .pf-seg, .pf-net, .pf-daily, .pf-label { flex: 0 0 auto; }
  .pf-load { color: #c7cfd9; }
  .pf-net { font-weight: 700; }

  @media (max-width: 1100px) {
    .home-grid {
      grid-template-rows:
        minmax(max-content, 0.38fr)
        repeat(6, minmax(0, 0.425fr))
        minmax(0, 0.72fr);
    }
    .powerflow-body {
      grid-template-columns: minmax(0, 1fr);
      gap: 0.5rem;
      align-content: center;
    }
    .powerflow-clock {
      padding-right: 0;
      border-right: 0;
    }
  }

  @media (min-width: 500px) and (max-width: 1100px) {
    .powerflow-body {
      grid-template-columns: max-content minmax(0, 1fr);
      gap: 0.75rem;
    }
    .powerflow-metrics { grid-column: 2; grid-row: 1; }
    .powerflow-clock {
      grid-column: 1;
      grid-row: 1;
      padding-right: 0.5rem;
      border-right: 1px solid #30394a;
    }
  }

  @media (max-width: 699px) {
    .powerflow-body { gap: 0.5rem; }
    .powerflow-clock :global(.clock.large .time) {
      font-size: clamp(1.5rem, 6vw, 2.625rem);
    }
  }

  @media (max-width: 499px) {
    .powerflow-clock :global(.clock.large .time) {
      font-size: clamp(1.5rem, 9vw, 2.625rem);
    }
  }

  /* ---- Greywater ---- */
  .greywater-body {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    height: 100%;
  }
  .gw-icon {
    display: inline-flex;
    align-items: center;
    flex-shrink: 0;
    line-height: 1;
  }
  .gw-state {
    font-size: 0.85rem;
    font-weight: 600;
    color: #e6edf3;
    line-height: 1.1;
  }
  .gw-text { min-width: 0; }
  .gw-next { font-size: 0.68rem; line-height: 1.25; color: #d0d8e2; overflow-wrap: anywhere; }

  /* ---- Outdoor hero ---- */
  .outdoor-body {
    display: flex;
    flex-direction: column;
    height: 100%;
    min-width: 0;
    min-height: 0;
    gap: 0.4rem;
    overflow: hidden;
  }
  .outdoor-top {
    display: flex;
    flex-direction: column;
    gap: 0.35rem;
    flex: 0 0 auto;
  }
  .outdoor-main {
    display: flex;
    align-items: flex-start;
    gap: 0.6rem;
  }
  .cond-icon {
    display: inline-flex;
    align-items: center;
    line-height: 1;
  }
  .big-temp {
    font-size: 4rem;
    font-weight: 700;
    line-height: 1;
    font-variant-numeric: tabular-nums;
    color: #fff;
  }
  .outdoor-chips {
    margin-left: auto;
    display: flex;
    flex-direction: column;
    align-items: stretch;
    gap: 0.25rem;
    flex: 0 0 auto;
  }
  .uv-chip,
  .rain-rate-chip {
    font-size: 0.7rem;
    letter-spacing: 0.04em;
    border-radius: 999px;
    border: 1px solid currentColor;
    padding: 0.2rem 0.6rem;
    text-align: center;
    white-space: nowrap;
  }
  .uv-chip,
  .rain-rate-chip {
    background: #202631;
  }
  .outdoor-meta {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 0.5rem;
    min-width: 0;
    font-size: clamp(0.72rem, 1.05vw, 0.95rem);
    line-height: 1.25;
    font-variant-numeric: tabular-nums;
  }
  .outdoor-sub,
  .outdoor-hilo {
    flex: 0 0 auto;
    white-space: nowrap;
  }
  .outdoor-sub {
    color: #aab4c2;
  }
  .outdoor-hilo {
    color: #d7dee6;
  }
  .outdoor-spark {
    flex: 1;
    min-height: 2.2rem;
    min-width: 0;
    overflow: hidden;
    position: relative;
  }

  /* ---- Indoor ---- */
  .indoor-body {
    display: flex;
    flex-direction: column;
    height: 100%;
    min-width: 0;
    min-height: 0;
    gap: 0.35rem;
    overflow: hidden;
  }
  .indoor-copy {
    display: flex;
    align-items: center;
    width: 100%;
    min-width: 0;
    justify-content: space-between;
    gap: 0.65rem;
    flex: 0 0 auto;
  }
  .indoor-reading {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    flex: 0 0 auto;
    min-width: 0;
  }
  .indoor-icon {
    display: inline-flex;
    align-items: center;
    flex: 0 0 auto;
    line-height: 1;
  }
  .indoor-temp {
    font-size: 4rem;
    font-weight: 700;
    line-height: 1;
    font-variant-numeric: tabular-nums;
    color: #fff;
  }
  .indoor-meta {
    display: flex;
    flex-direction: column;
    gap: 0.15rem;
    min-width: 0;
  }
  .indoor-hum {
    font-size: 1.05rem;
    font-weight: 600;
    color: #c7cfd9;
  }
  .indoor-hilo {
    font-size: 1.05rem;
    color: #d7dee6;
  }
  .indoor-spark {
    width: 100%;
    flex: 1;
    min-width: 0;
    min-height: 2.2rem;
    overflow: hidden;
    position: relative;
  }

  /* ---- Battery hero ---- */
  .battery-body {
    display: flex;
    flex-direction: column;
    height: 100%;
    min-width: 0;
    min-height: 0;
    gap: 0.5rem;
    overflow: hidden;
  }
  .battery-top {
    display: flex;
    align-items: center;
    gap: 0.85rem;
    flex: 0 0 auto;
  }
  .battery-arc {
    width: 30%;
    max-width: 6.25rem;
    --arc-value-size: 1.45rem;
  }
  .battery-meta {
    display: flex;
    flex-direction: column;
    gap: 0.3rem;
    font-size: 0.85rem;
  }
  .batt-status {
    display: flex;
    align-items: center;
    gap: 0.35rem;
  }
  .batt-held {
    color: #fbbf24;
    font-size: 0.68rem;
    line-height: 1;
    white-space: nowrap;
  }
  .batt-icon {
    display: inline-flex;
    align-items: center;
    flex: 0 0 auto;
    line-height: 1;
  }
  .batt-icon.charging :global(svg) {
    animation: batt-pulse 1.4s ease-in-out infinite;
  }
  @keyframes batt-pulse {
    0%,
    100% {
      opacity: 1;
    }
    50% {
      opacity: 0.45;
    }
  }
  .batt-indicator {
    font-weight: 600;
  }
  .batt-runtime {
    display: flex;
    align-items: baseline;
    gap: 0.3rem;
    color: #c7cfd9;
    font-size: 0.76rem;
    line-height: 1;
    white-space: nowrap;
  }
  .batt-runtime strong {
    color: #aab4c2;
    font-size: 0.68rem;
    font-weight: 500;
    min-width: 2.5rem;
  }
  .battery-spark {
    flex: 1;
    min-width: 0;
    min-height: 2.2rem;
    overflow: hidden;
    position: relative;
  }

  /* ---- Bitcoin (mirrors Indoor's slot under Battery) ---- */
  .bitcoin-body {
    display: grid;
    grid-template-rows: auto minmax(2.5rem, 1fr);
    gap: 0.35rem;
    height: 100%;
    min-width: 0;
    min-height: 0;
    overflow: hidden;
  }
  .btc-top {
    display: flex;
    align-items: center;
    gap: 0.6rem;
    min-width: 0;
  }
  .btc-icon {
    display: inline-flex;
    flex: 0 0 auto;
    line-height: 1;
  }
  .btc-price {
    font-size: 1.65rem;
    font-weight: 700;
    line-height: 1;
    font-variant-numeric: tabular-nums;
    color: #f7931a;
  }
  .btc-pct {
    font-size: 0.8rem;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
  }
  .btc-candles {
    min-width: 0;
    min-height: 2.2rem;
    overflow: hidden;
    position: relative;
  }
  .btc-feed-status {
    position: absolute;
    top: 0;
    right: 0;
    font-size: 0.65rem;
    line-height: 1.3;
    color: #fbbf24;
    background: #0b101bcc;
    padding: 0.1rem 0.25rem;
    border-radius: 0.2rem;
    pointer-events: none;
  }
  /* ---- Wind ---- */
  /* The rose measures the remaining content box. Gust and daily maximum stay
     in a dedicated row so they can never overlap the needle. */
  .wind-body {
    display: grid;
    grid-template-rows: minmax(0, 1fr) auto;
    height: 100%;
    gap: 0.25rem;
    overflow: hidden;
    min-height: 0;
    min-width: 0;
  }
  .compass-cap {
    width: 100%;
    height: 100%;
    min-height: 0;
    min-width: 0;
  }
  .wind-meta {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 0.5rem;
    font-size: 0.68rem;
    line-height: 1;
    white-space: nowrap;
  }
  .wind-separator {
    color: #64748b;
  }

  /* ---- Baro ---- */
  .baro-body {
    display: flex;
    flex-direction: column;
    height: 100%;
    justify-content: center;
    gap: 0.2rem;
  }
  .baro-head {
    display: flex;
    align-items: center;
    gap: 0.35rem;
  }
  .baro-status-icon {
    display: inline-flex;
    align-items: center;
    flex: 0 0 auto;
    line-height: 1;
  }
  .baro-value {
    font-size: 1.1rem;
    font-weight: 600;
    color: #e6edf3;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }
  .baro-value .unit {
    font-size: 0.65rem;
    color: #aab4c2;
  }
  .baro-spark {
    flex: 1;
    min-height: 1.4rem;
    overflow: hidden;
  }
  .baro-trend {
    font-size: 0.68rem;
    color: #aab4c2;
    text-transform: capitalize;
    line-height: 1;
  }

  /* ---- Sun & Moon ---- */
  .sunmoon-body {
    display: flex;
    flex-direction: column;
    height: 100%;
    justify-content: center;
    gap: 0.28rem;
    min-width: 0;
    overflow: hidden;
  }
  .sm-row {
    display: flex;
    align-items: center;
    gap: 0.3rem;
    font-size: 0.86rem;
    color: #c7cfd9;
    line-height: 1.15;
    white-space: nowrap;
    min-width: 0;
    max-width: 100%;
    overflow: hidden;
  }
  .sm-icon {
    display: inline-flex;
    flex: 0 0 auto;
    line-height: 1;
  }

  .sm-times,
  .sm-moon {
    white-space: nowrap;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .sm-daylight {
    color: #aab4c2;
  }

  /* ---- Solar ---- */
  .solar-body {
    display: flex;
    flex-direction: column;
    height: 100%;
    justify-content: center;
    gap: 0.18rem;
  }
  .solar-head {
    display: flex;
    align-items: center;
    gap: 0.35rem;
  }
  .solar-icon {
    display: inline-flex;
    align-items: center;
    flex: 0 0 auto;
    line-height: 1;
  }
  .solar-main {
    font-size: 1.4rem;
    font-weight: 700;
    color: #eab308;
    font-variant-numeric: tabular-nums;
    line-height: 1;
  }
  .solar-main .unit {
    font-size: 0.8rem;
    font-weight: 500;
    color: #aab4c2;
  }
  .solar-sub {
    font-size: 0.68rem;
    color: #aab4c2;
    line-height: 1.15;
  }
  .solar-current {
    font-size: 0.74rem;
    line-height: 1.15;
  }
  .curtail-lamp {
    margin-top: 0.1rem;
    display: flex;
    align-items: center;
    gap: 0.3rem;
    font-size: 0.62rem;
    line-height: 1;
    text-transform: uppercase;
    letter-spacing: 0.03em;
    white-space: nowrap;
  }
  .lamp-dot {
    width: 0.45rem;
    height: 0.45rem;
    border-radius: 50%;
    background: currentColor;
  }
  .lamp-dot.active {
    box-shadow: 0 0 0.25rem currentColor;
  }

  /* ---- Zones ---- */
  .zones-body {
    display: flex;
    flex-direction: column;
    height: 100%;
    justify-content: center;
    gap: 0.3rem;
  }
  .zone-row {
    display: flex;
    align-items: baseline;
    gap: 0.4rem;
    font-size: 0.82rem;
  }
  .zone-label {
    color: #aab4c2;
    flex: 1;
  }
  .zone-temp {
    color: #e6edf3;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
  }
  .zone-delta.up {
    color: #f59e0b;
  }
  .zone-delta.down {
    color: #3b82f6;
  }

  @media (min-width: 700px) and (max-height: 600px) and (orientation: landscape) {
    .home-grid {
      grid-template-rows:
        minmax(5.75rem, 0.38fr)
        repeat(6, minmax(0, 0.425fr))
        minmax(4.9rem, 0.72fr);
      gap: 0.35rem;
    }
    .zones-cell { --home-zones-padding: 0.5rem; }
    .zones-body { gap: 0.1rem; }
    .zone-row { line-height: 1; }
    .forecast-cell { --home-forecast-padding: 0.15rem 0.45rem; }
  }

  @media (prefers-reduced-motion: reduce) {
    .batt-icon.charging :global(svg) {
      animation: none;
    }
  }
</style>
