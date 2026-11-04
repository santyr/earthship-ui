<script>
  import {SHARED_STATE_ENABLED,operationalHouseholdState} from '../lib/household/stateMode.js';
  import {selectSharedWeather} from '../lib/household/weather.js';
  import {sharedStorageForecast,sharedEnergyForecast} from '../lib/household/stateViews.js';
  import { energyForecastRaw, energyForecastClock } from '../lib/energy/forecastState.js';
  import { energyForecastPresentation } from '../lib/energy/forecastPresentation.js';
  const liveEnergyForecast = $derived(SHARED_STATE_ENABLED ? sharedEnergyForecast($operationalHouseholdState,$energyForecastClock) : energyForecastPresentation($energyForecastRaw, { nowMs: $energyForecastClock }));
  import { itemUpdateEvidence, thingStatuses } from '../lib/openhab/store.js';
  import {parseTerrainDaylight,terrainDaylightText} from '../lib/weather/terrainDaylight.js';
  import {terrainDaylightRaw,terrainDaylightClock} from '../lib/weather/terrainDaylightState.js';
  import { nativeCurrentSkyContext, nativeDaylightText, siteTimeLabel } from '../lib/weather/astroPresentation.js';

  // Task 3.1 — LIVE dense Home console. Binds real openHAB items (Task 0.1-3.0
  // infra), renders real icons via OhIcon, and makes weather/battery/solar/
  // wind/rain/baro tiles clickable -> openChart(). Indoor added alongside
  // Outdoor per operator request. No controls row (Home is data-only; toggles
  // move to a separate Controls screen).
  import { onMount, onDestroy, untrack } from 'svelte';
  import Tile from '../lib/ui/Tile.svelte';
  import Clock from '../lib/ui/Clock.svelte';
  import StatTile from '../lib/ui/StatTile.svelte';
  import Arc from '../lib/ui/Arc.svelte';
  import Sparkline from '../lib/ui/Sparkline.svelte';
  import BitcoinCandles from '../lib/ui/BitcoinCandles.svelte';
  import CompassRose from '../lib/ui/CompassRose.svelte';
  import GoatFeedingsCard from '../lib/ui/GoatFeedingsCard.svelte';
  import SeasonCountdown from '../lib/ui/SeasonCountdown.svelte';
  import OhIcon from '../lib/ui/OhIcon.svelte';
  import DailyForecast from '../lib/ui/DailyForecast.svelte';
  import { colors } from '../lib/ui/tokens.js';
  import { createLatestRefreshCoordinator } from '../lib/ui/latestRefresh.js';
  import { freshSocSparkline } from '../lib/charts/socSparkline.js';
  import { freshCurrentSoc, retainSocReading } from '../lib/battery/currentSoc.js';
  import { greywaterSchedule } from '../lib/ui/greywaterSchedule.js';
  import { bitcoinReceiptState } from '../lib/ui/bitcoinReceipt.js';
  import { officeHallwayTemperature } from '../lib/thermal/officeHallwayTemperature.js';
  import { stationPresentation } from '../lib/weather/stationPresentation.js';
  import { pressureProduct } from '../lib/weather/pressureProduct.js';
  import { estimateDailyLoadKWh } from '../lib/ui/dailyLoad.js';
  import {
    batteryPowerFlowPresentation,
    batteryDirectionState,
    batteryIcon as selectBatteryIcon,
    bitcoinStateColor,
    curtailmentColor,
    greywaterState,
    harvestedGallons,
    historyExtremaForDay,
    indoorTemperatureIconColor,
    localDayHistoryRange,
    maxHistoryValue,
    netStateColor,
    outdoorConditionIcon as selectOutdoorConditionIcon,
    outdoorTemperatureIconColor,
    pressurePresentation,
    rainRateChip,
    relativeAgeText,
    rainStateColor,
    solarPvColor,
    uvIndexColor,
    windSpeedColor,
  } from '../lib/ui/homeCardState.js';
  import { items, connection, num, fmt, socBands, runtimeText, getClientOnce, clientReady } from '../lib/openhab';
  import { openChart } from '../lib/ui/chartStore.js';
  import { openWeatherDetail } from '../lib/weather/detailStore.js';
  import {
    parseForecast10Day,
    parseLegacyDailyForecast,
    forecastDaysFromToday,
    todayPvForecastKwh,
  } from '../lib/weather/forecastDetail.js';

  // History starts after clientReady, including delayed OpenHAB startup.
  // The shared client bounds each GET and the refresh coordinators own aborts.
  async function fetchHistorySafe(name, hours = 6, signal) {
    if (signal?.aborted) return [];
    const client = getClientOnce();
    if (!client) return [];
    const now = Date.now();
    const starttime = new Date(now - hours * 3600 * 1000).toISOString();
    const endtime = new Date(now).toISOString();
    try {
      return await client.getHistory(name, { starttime, endtime, signal, includeStartState: true });
    } catch {
      return [];
    }
  }

  let outdoorSpark = $state([]);
  let indoorSpark = $state([]);
  let outdoorTodayHistory = $state([]);
  let indoorTodayHistory = $state([]);
  let temperatureHistoryDay = $state(null);
  let battSpark = $state([]);
  let baroSpark = $state([]);
  let btcHistory = $state([]);
  let btcHistoryStartMs = $state(0);
  let btcHistoryEndMs = $state(0);
  let windGustMaxToday = $state(null);
  let loadToday = $state(null);

  const outdoorRefresh = createLatestRefreshCoordinator();
  const batteryRefresh = createLatestRefreshCoordinator();
  const pressureRefresh = createLatestRefreshCoordinator();
  const temperatureRefresh = createLatestRefreshCoordinator();
  const bitcoinRefresh = createLatestRefreshCoordinator();
  const loadRefresh = createLatestRefreshCoordinator();
  const gustRefresh = createLatestRefreshCoordinator();

  let wallClock = $state(Date.now());
  // Explicit ranges preserve local-midnight integration semantics.
  async function fetchHistoryRange(name, starttime, endtime, signal, includeStartState = false) {
    if (signal?.aborted) return [];
    const client = getClientOnce();
    if (!client) return [];
    try {
      return await client.getHistory(name, { starttime, endtime, signal, includeStartState });
    } catch {
      return [];
    }
  }

  async function refreshLoadToday() {
    const range = localDayHistoryRange(new Date());
    if (!range) return;
    return loadRefresh.run(
      signal => fetchHistoryRange('ConextGateway_ACPowerValue', range.starttime, range.endtime, signal, true),
      data => {
        if (range.starttime !== localDayHistoryRange(new Date()).starttime) return;
        loadToday = estimateDailyLoadKWh(data, Date.parse(range.starttime), Date.parse(range.endtime));
      },
    );
  }

  // Refetched on mount AND on a 5-minute interval below, so the trend lines
  // on the always-on wall display stay current (tile numeric values already
  // update live via $items — this is only for the sparkline history).
  async function refreshOutdoorSpark() {
    return outdoorRefresh.run(
      signal => fetchHistorySafe('AmbientWeatherWS2902A_WeatherDataWs2902a_Temperature', 6, signal),
      data => { outdoorSpark = data; },
    );
  }
  async function refreshTemperatureHistory() {
    const range = localDayHistoryRange(new Date());
    if (!range) return;
    return temperatureRefresh.run(
      (signal) => Promise.all([
        fetchHistoryRange('AmbientWeatherWS2902A_WeatherDataWs2902a_Temperature', range.starttime, range.endtime, signal, true),
        fetchHistoryRange('AmbientWeatherWS2902A_IndoorSensor_Temperature', range.starttime, range.endtime, signal, true),
        fetchHistorySafe('AmbientWeatherWS2902A_IndoorSensor_Temperature', 6, signal),
      ]),
      ([outdoorDay, indoorDay, indoorSixHours]) => {
        indoorSpark = indoorSixHours;
        if (range.starttime !== localDayHistoryRange(new Date()).starttime) return;
        temperatureHistoryDay = range.starttime;
        outdoorTodayHistory = outdoorDay;
        indoorTodayHistory = indoorDay;
      },
    );
  }
  async function refreshBattSpark() {
    return batteryRefresh.run(signal => fetchHistorySafe('BMS_SOC', 6, signal), data => { battSpark = data; });
  }
  async function refreshBaroSpark() {
    return pressureRefresh.run(
      signal => fetchHistorySafe(pressure.item, 6, signal),
      data => { baroSpark = data; },
    );
  }

  async function refreshBitcoinHistory() {
    const now = Date.now();
    const currentHour = Math.floor(now / 3_600_000) * 3_600_000;
    const startMs = currentHour - 23 * 3_600_000;
    return bitcoinRefresh.run(
      async (signal) => ({
        startMs,
        endMs: now,
        points: await fetchHistoryRange(
          'BTC_USD_Price',
          new Date(startMs).toISOString(),
          new Date(now).toISOString(),
          signal,
        ),
      }),
      ({ startMs: nextStartMs, endMs: nextEndMs, points }) => {
        btcHistoryStartMs = nextStartMs;
        btcHistoryEndMs = nextEndMs;
        btcHistory = points;
      },
    );
  }

  async function refreshWindGustMaxToday() {
    const range = localDayHistoryRange(new Date());
    if (!range) return;
    return gustRefresh.run(
      signal => fetchHistoryRange('AmbientWeatherWS2902A_WindGust', range.starttime, range.endtime, signal, true),
      data => {
        if (range.starttime !== localDayHistoryRange(new Date()).starttime) return;
        windGustMaxToday = maxHistoryValue(data);
      },
    );
  }

  const SPARK_REFRESH_MS = 300000; // 5 minutes
  const WALL_CLOCK_REFRESH_MS = 5000; // expire station fields even while the UI is idle
  let sparkRefreshTimer;
  let wallClockTimer;

  function reconcileDayClock() {
    const oldDay = localDayHistoryRange(new Date(wallClock))?.starttime;
    wallClock = Date.now();
    const newDay = localDayHistoryRange(new Date(wallClock))?.starttime;
    if (newDay && newDay !== oldDay) {
      temperatureHistoryDay = null;
      outdoorTodayHistory = [];
      indoorTodayHistory = [];
      loadToday = null;
      windGustMaxToday = null;
      refreshTemperatureHistory();
      refreshLoadToday();
      refreshWindGustMaxToday();
    }
  }

  function handleDayVisibility() {
    if (document.visibilityState === 'visible') reconcileDayClock();
  }

  function refreshHomeHistory() {
    if (!$clientReady) return;
    refreshOutdoorSpark();
    refreshTemperatureHistory();
    refreshBattSpark();
    refreshBaroSpark();
    refreshBitcoinHistory();
    refreshLoadToday();
    refreshWindGustMaxToday();
  }

  // Startup can take longer than the helper's short retry window. Start
  // history only after the shared client and initial snapshot are ready.
  $effect(() => {
    if ($clientReady) untrack(refreshHomeHistory);
  });

  onMount(() => {
    wallClock = Date.now();

    wallClockTimer = setInterval(reconcileDayClock, WALL_CLOCK_REFRESH_MS);
    document.addEventListener('visibilitychange', handleDayVisibility);

    sparkRefreshTimer = setInterval(refreshHomeHistory, SPARK_REFRESH_MS);
  });

  onDestroy(() => {
    outdoorRefresh.destroy();
    batteryRefresh.destroy();
    pressureRefresh.destroy();
    temperatureRefresh.destroy();
    bitcoinRefresh.destroy();
    loadRefresh.destroy();
    gustRefresh.destroy();
    if (sparkRefreshTimer) clearInterval(sparkRefreshTimer);
    if (wallClockTimer) clearInterval(wallClockTimer);
    document.removeEventListener('visibilitychange', handleDayVisibility);
  });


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


  function prettifyMoon(name) {
    if (!name || name === 'NULL' || name === 'UNDEF') return '—';
    return String(name)
      .replace(/_/g, ' ')
      .toLowerCase()
      .replace(/\b\w/g, (c) => c.toUpperCase());
  }

  function onKeyActivate(e, fn) {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      fn();
    }
  }

  const gwSchedule = $derived(greywaterSchedule({ south: $items.SouthOutlet_Outlet2_Switch,
    east: $items.East_Bed_Socket_Outlet_2_Power, status: $items.SouthOutlet_AutoStatus,
    // Fresh SSE data can arrive between periodic clock ticks. Validate against
    // current wall time, retaining the tick dependency for expiry while idle.
    now: Math.max(wallClock, Date.now()) }));
  const gwStatus = $derived(greywaterState(gwSchedule.running ? 'ON' : gwSchedule.known ? 'OFF' : null));
  const gwAccessibleLabel = $derived(`Greywater status ${gwSchedule.label.toLowerCase()}. ${gwSchedule.next}. ${gwSchedule.detail}`);
  const gwLastAgo = $derived(relativeAgeText($items.SouthOutlet_LastAutoRun, wallClock));


  function numFmt(n, unit = '', digits = 0) {
    return n === null || n === undefined ? '—' : n.toFixed(digits) + unit;
  }
  function signedFmt(n, unit = '', digits = 0) {
    if (n === null || n === undefined) return '—';
    const r = Number(Math.abs(n).toFixed(digits));
    const sign = n >= 0 ? '+' : '−';
    return `${sign}${r.toFixed(digits)}${unit}`;
  }

  const pvWatts = $derived(num($items.MPPT60_PV_Power));
  const loadWatts = $derived(num($items.ConextGateway_ACPowerValue));
  const battWatts = $derived.by(() => {
    const native = num($items.DCData_Native_Power);
    if (native !== null) return native;
    const c = num($items.DCData_Current);
    const v = num($items.DCData_Voltage);
    return c === null || v === null ? null : c * v;
  });
  const battFlow = $derived(batteryPowerFlowPresentation(battWatts));
  const netWatts = $derived(pvWatts === null || loadWatts === null ? null : pvWatts - loadWatts);
  const netColor = $derived(netStateColor(netWatts));

  const pvToday = $derived(num($items.MPPT60_EnergyFromPV_Today));
  const netToday = $derived(pvToday === null || loadToday === null ? null : pvToday - loadToday);
  const netTodayColor = $derived(netStateColor(netToday));
  const powerFlowLabel = $derived(`Power: solar ${numFmt(pvWatts, ' W')}; battery ${battFlow.text}; load ${numFmt(loadWatts, ' W')}; net ${signedFmt(netWatts, ' W')}.`);
  const dailyEnergyLabel = $derived(`Today: ${numFmt(pvToday, ' kWh', 1)} in · ${loadToday === null ? '—' : `~${numFmt(loadToday, ' kWh', 1)}`} used · ${netToday === null ? '—' : `~${signedFmt(netToday, ' kWh', 1)}`} net. Load and daily net are estimates from held power-history states, refreshed every five minutes; not a source-health measurement.`);


  const outdoorTemp = $derived(num(stationItems.AmbientWeatherWS2902A_WeatherDataWs2902a_Temperature));
  const astroContext = $derived({ states:$items, evidence:$itemUpdateEvidence, now:Math.max(wallClock, Date.now()),
    connected:$connection === 'live', sunOnline:$thingStatuses['astro:sun:local']?.status === 'ONLINE',
    moonOnline:$thingStatuses['astro:moon:local']?.status === 'ONLINE' });
  const outdoorConditionIcon = $derived(selectOutdoorConditionIcon($items.SkyConditionIcon, {
    ...nativeCurrentSkyContext(astroContext),
  }));
  const outdoorIconColor = $derived(outdoorTemperatureIconColor(outdoorTemp));
  const uvIndex = $derived(num(stationItems.AmbientWeatherWS2902A_UVIndex));
  const uvColor = $derived(uvIndexColor(uvIndex));
  const indoorTemp = $derived(num(stationItems.AmbientWeatherWS2902A_IndoorSensor_Temperature));
  const outdoorToday = $derived(historyExtremaForDay(outdoorTodayHistory, temperatureHistoryDay, wallClock, outdoorTemp));
  const indoorToday = $derived(historyExtremaForDay(indoorTodayHistory, temperatureHistoryDay, wallClock, indoorTemp));
  const indoorIconColor = $derived(indoorTemperatureIconColor(indoorTemp));

  const currentSoc = $derived(freshCurrentSoc($items, Math.max(wallClock, Date.now())));
  let lastSocReading = $state(null);
  $effect(() => {
    lastSocReading = retainSocReading(lastSocReading, $items, Math.max(wallClock, Date.now()));
  });
  const soc = $derived(currentSoc ?? lastSocReading?.soc ?? null);
  const socHeld = $derived(currentSoc === null && lastSocReading !== null);
  const shownBattSpark = $derived(freshSocSparkline(battSpark, $items.BMS_SOC_Evidence_JSON, wallClock, currentSoc));
  const socColor = $derived(socBands(soc));
  const batteryStatusIcon = $derived(selectBatteryIcon($items.BatteryIcon));
  const batteryChartLabel = $derived(
    soc === null ? 'Open Battery chart; current SoC unavailable' : `Open Battery chart; ${socHeld ? "last known" : "current"} SoC ${Math.round(soc)}%`
  );
  const battIndicator = $derived(
    batteryDirectionState($items.BatteryChargingStatus, $items.DCData_Current)
  );
  const chargerStatus = $derived.by(() => {
    const status = String($items.ChargerStatus ?? '').trim();
    return status && !['NULL', 'UNDEF'].includes(status.toUpperCase()) ? status : 'unavailable';
  });
  const battRuntimeEmpty = $derived(runtimeText(num($items.BMS_TimeToDischarge_Smoothed)));
  const battRuntimeFull = $derived(runtimeText(num($items.BMS_TimeToFull_Smoothed)));

  const windDeg = $derived(num(stationItems.AmbientWeatherWS2902A_WindDirection));
  const windSpeedR = $derived.by(() => {
    const n = num(stationItems.AmbientWeatherWS2902A_WindSpeed);
    return n === null ? null : Math.round(n);
  });
  const windGustR = $derived.by(() => {
    const n = num(stationItems.AmbientWeatherWS2902A_WindGust);
    return n === null ? null : Math.round(n);
  });
  const windGustColor = $derived(windSpeedColor(windGustR));
  const windMaxColor = $derived(windSpeedColor(windGustMaxToday));
  const windAccent = $derived(windSpeedColor(windSpeedR));

  const station = $derived(stationPresentation($items, {nowMs:Math.max(wallClock,Date.now())}));
  const stationItems = $derived(station.mode === 'legacy' ? $items : {...$items,...station.current});
  const pressure = $derived(pressureProduct(station, $items));
  const rainDayInches = $derived(station.mode === 'legacy' ? num(stationItems.AmbientWeatherWS2902A_RainFallDay) : (station.rain.day ?? station.rain.recordedDay));
  const rainWeekInches = $derived(station.mode === 'legacy' ? num(stationItems.AmbientWeatherWS2902A_RainFallWeek) : (station.rain.week ?? station.rain.recordedWeek));
  const rainDayGallons = $derived(harvestedGallons(rainDayInches));
  const rainWeekGallons = $derived(harvestedGallons(rainWeekInches));
  const rainIconColor = $derived(rainStateColor(rainDayInches ?? station.rain.partialDay));
  const rainRateLabel = $derived(rainRateChip(station.mode === 'legacy' ? stationItems.AmbientWeatherWS2902A_RainFallHourlyRate : station.rain.rate));
  const rainValue = $derived(
    rainDayInches === null || rainDayGallons === null
      ? '—'
      : `${rainDayInches.toFixed(2)}″ / ${rainDayGallons.toLocaleString('en-US')} gal`
  );
  const rainFooter = $derived(
    rainWeekInches === null || rainWeekGallons === null
      ? 'Week —'
      : `Week ${rainWeekInches.toFixed(2)}″ / ${rainWeekGallons.toLocaleString('en-US')} gal`
  );

  const curtailKwh = $derived(liveEnergyForecast?.curtailment24hKwh ?? null);
  const curtailActive = $derived(curtailKwh !== null && curtailKwh > 0);
  const curtailText = $derived(curtailKwh === null ? '—' : `${curtailKwh.toFixed(1)} kWh`);
  const curtailColor = $derived(curtailmentColor(curtailKwh));
  const solarColor = $derived(solarPvColor(pvWatts));

  const pressureStatus = $derived.by(() => {
    const result = pressurePresentation(station.mode === 'legacy' ? stationItems.AmbientWeatherWS2902A_PressureTrend : station.pressure.trend);
    return station.mode === 'legacy' ? result : {...result,label:station.pressure.trendLabel};
  });

  const zonesList = $derived.by(() => {
    const room = num(stationItems.AmbientWeatherWS2902A_IndoorSensor_Temperature);
    const mk = (label, name) => {
      const t = num(stationItems[name]);
      const delta = t === null || room === null ? null : Math.round((t - room) * 10) / 10;
      return { label, temp: t, delta };
    };
    return [
      mk('Hallway', 'AmbientWeatherWS2902A_IndoorSensor_Temperature'),
      mk('N.Wall', 'AmbientWeatherWS2902A_WH31E_193_Temperature'),
      mk('S.Glass', 'Shelly_HT1_Indoor_Temperature'),
      { label: 'Bedroom', temp: $connection === 'live' ? officeHallwayTemperature($items.Weather_Temperature_Evidence_JSON, Math.max(wallClock, Date.now())) : null,
        delta: null },
    ];
  });

  const forecastDetail = $derived(SHARED_STATE_ENABLED ? selectSharedWeather($operationalHouseholdState, {nowMs: wallClock}) : parseForecast10Day($items.Forecast_10Day_JSON, { nowMs: wallClock }));
  const solarTodayForecast = $derived(SHARED_STATE_ENABLED ? null : todayPvForecastKwh(forecastDetail, { nowMs: wallClock }));
  const legacyForecast = $derived(SHARED_STATE_ENABLED ? [] : parseLegacyDailyForecast($items.Forecast_Daily_JSON));
  const forecastDays = $derived(
    forecastDetail.status === 'stale' || (forecastDetail.status !== 'ready' && !forecastDetail.legacyFallbackAllowed) ? []
      : forecastDetail.days.length > 0
        ? forecastDaysFromToday(forecastDetail, { nowMs: wallClock }) : legacyForecast
  );

  function selectForecastDay(day) {
    openWeatherDetail({ date: day.date, label: day.label });
  }

  // ---- Bitcoin card (mirrors Indoor's slot under Battery) ------------------
  const BTC_ACCENT = '#f7931a';
  const btcPriceN = $derived(num($items.BTC_USD_Price));
  const btcFeed = $derived(bitcoinReceiptState($items.BTC_Output_Receipt_JSON, btcPriceN, Math.max(wallClock, Date.now())));
  const btcPriceText = $derived(btcPriceN === null ? '—' : `$${Math.round(btcPriceN).toLocaleString()}`);
  const btcPct = $derived(num($items.BTC_Price_24h_PercentChange));
  const btcPctText = $derived(btcPct === null ? '—' : `${btcPct >= 0 ? '+' : ''}${btcPct.toFixed(2)}%`);
  const btcPctColor = $derived(bitcoinStateColor(btcPct));

  const terrainSun = $derived(parseTerrainDaylight($terrainDaylightRaw,{nowMs:$terrainDaylightClock}));
  const sunRiseText = $derived(siteTimeLabel(terrainSun?.firstSunAt));
  const sunSetText = $derived(siteTimeLabel(terrainSun?.lastSunAt));
  const moonText = $derived(prettifyMoon($items.Moon_MoonPhaseName));
  const daylight = $derived(terrainDaylightText(terrainSun));
  const daylightTitle = $derived(`Estimated direct sunlight above local terrain, at five-minute resolution. Astronomical daylight: ${nativeDaylightText(astroContext)}. Terrain is a map estimate.`);

  // ---- Click-to-chart handlers ----------------------------------------------
  function openOutdoorChart() {
    openChart({
      title: 'Outdoor Temp',
      series: [
        {
          name: 'AmbientWeatherWS2902A_WeatherDataWs2902a_Temperature',
          color: colors.temperature,
          label: 'Outdoor',
          markers: ['min', 'max'],
          markerUnit: '°',
        },
        { name: 'Forecast_Temp', color: colors.forecast, label: 'Forecast' },
      ],
      hours: 24,
    });
  }
  function openIndoorChart() {
    openChart({
      title: 'Indoor Temp',
      series: [{ name: 'AmbientWeatherWS2902A_IndoorSensor_Temperature', color: colors.temperature, label: 'Indoor' }],
      hours: 24,
    });
  }
  function openBatteryChart() {
    openChart({
      title: 'Battery SoC',
      series: [{
        name: 'BMS_SOC',
        color: socColor,
        label: 'SoC',
        markers: ['min', 'max'],
        markerUnit: '%',
      }],
      hours: 24,
    });
  }
  function openWindChart() {
    openChart({
      title: 'Wind',
      series: [
        { name: 'AmbientWeatherWS2902A_WindSpeed', color: colors.wind, label: 'Speed' },
        { name: 'AmbientWeatherWS2902A_WindGust', color: colors.forecast, label: 'Gust' },
      ],
      hours: 24,
    });
  }
  function openRainChart() {
    openChart({
      title: 'Rain',
      series: [{ name: 'AmbientWeatherWS2902A_RainFallDay', color: colors.rain, label: 'Recorded rain/day' }],
      hours: 24,
    });
  }
  function openSolarChart() {
    openChart({
      title: 'Solar PV',
      series: [{ name: 'MPPT60_PV_Power', color: colors.solar, label: 'PV Power' }],
      hours: 24,
    });
  }
  function openBaroChart() {
    openChart({
      title: pressure.chartTitle,
      series: [
        {
          name: pressure.item,
          color: colors.label,
          label: pressure.chartTitle,
        },
      ],
      hours: 24,
    });
  }
  function openBitcoinChart() {
    openChart({
      title: 'Bitcoin (USD)',
      series: [{ name: 'BTC_USD_Price', color: BTC_ACCENT, label: 'BTC/USD' }],
      presentation: 'candlestick',
      hours: 24,
    });
  }
</script>

<div data-bundle-id={SHARED_STATE_ENABLED ? $operationalHouseholdState?.forecast?.bundle_id : undefined} data-weather-id={SHARED_STATE_ENABLED ? $operationalHouseholdState?.forecast?.weather?.weather_id : undefined} class="home-grid">
  <div class="cell powerflow-cell">
      <Tile label="Power Flow" accent={colors.solar} hideLabel fill clip centerBody padding="0.55rem 0.65rem">
        <div class="powerflow-body">
          <div class="powerflow-clock"><Clock large showDate={false} /></div>
          <div class="powerflow-metrics" role="region" tabindex="0" aria-label="Power and daily energy" use:fitEnergyLine={[powerFlowLabel, dailyEnergyLabel]}>
            <div class="pf-energy-line">
              <div class="pf-line1" role="group" aria-label={powerFlowLabel} title={powerFlowLabel}>
                <span class="pf-seg" style="color: {colors.solar}">&#9728; {numFmt(pvWatts, ' W')}</span>
                <span class="pf-seg" style="color: {battFlow.color}">&#128267; {battFlow.text} {battFlow.glyph}</span>
                <span class="pf-seg pf-load">&#127968; {numFmt(loadWatts, ' W')}</span>
                <span class="pf-net" style="color: {netColor}">net {signedFmt(netWatts, ' W')}</span>
              </div>
              <div class="pf-line2" role="group" aria-label={dailyEnergyLabel} title={dailyEnergyLabel}>
                <span class="pf-label">Today:</span>
                <span class="pf-daily">{numFmt(pvToday, ' kWh', 1)} in</span>
                <span class="pf-daily">{loadToday === null ? '—' : `~${numFmt(loadToday, ' kWh', 1)}`} used</span>
                <span class="pf-daily" style="color: {netTodayColor}">{netToday === null ? '—' : `~${signedFmt(netToday, ' kWh', 1)}`} net</span>
              </div>
            </div>
          </div>
        </div>
      </Tile>
  </div>

  <div class="cell goat-cell">
    <GoatFeedingsCard
      feedings={$items.GoatFeedingsToday}
      motorState={$items.Goat_Plugs_Outlet2_Switch}
    />
  </div>

  <div class="cell greywater-cell">
    <Tile label="Greywater" accessibleLabel={gwAccessibleLabel} accent={colors.water} hideLabel fill clip centerBody padding="0.55rem 0.65rem">
      <div class="greywater-body">
        <span class="gw-icon" style="color: {gwStatus.color}">
          <OhIcon icon="iconify:mdi:fountain" size="1.35rem" />
        </span>
        <div class="gw-text">
          <div class="gw-state" style="color: {gwStatus.color}">{gwSchedule.label}</div>
          <div class="gw-next" title={`${gwSchedule.detail} Last automatic run ${gwLastAgo}`}>{gwSchedule.next}</div>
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
            <span class="big-temp">{fmt(stationItems.AmbientWeatherWS2902A_WeatherDataWs2902a_Temperature, '°')}</span>
            <div class="outdoor-chips">
              <span class="uv-chip" style="color: {uvColor}">UV {fmt(stationItems.AmbientWeatherWS2902A_UVIndex)}</span>
              {#if rainRateLabel}
                <span class="rain-rate-chip" style="color: {colors.rain}; border-color: {colors.rain}">{rainRateLabel}</span>
              {/if}
            </div>
          </div>
          <div class="outdoor-meta">
            <div class="outdoor-sub">
              feels like {fmt(stationItems.AmbientWeatherWS2902A_ApparentTemperature, '°')}
              &middot; {fmt(stationItems.AmbientWeatherWS2902A_WeatherDataWs2902a_RelativeHumidity, '%')} RH
            </div>
            <div class="outdoor-hilo">
              H {fmt(outdoorToday.high, '°')} / L {fmt(outdoorToday.low, '°')}
            </div>
          </div>
        </div>
        <div class="outdoor-spark"><Sparkline data={outdoorSpark} color={outdoorIconColor} lineWidth={2} heldUntil={wallClock} /></div>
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
            <div class="indoor-temp">{fmt(stationItems.AmbientWeatherWS2902A_IndoorSensor_Temperature, '°')}</div>
          </div>
          <div class="indoor-meta">
            <div class="indoor-hum">{fmt(stationItems.AmbientWeatherWS2902A_IndoorSensor_RelativeHumidity, '%')} RH</div>
            <div class="indoor-hilo">H {fmt(indoorToday.high, '°')} / L {fmt(indoorToday.low, '°')}</div>
          </div>
        </div>
        <div class="indoor-spark">
          <Sparkline data={indoorSpark} color={indoorIconColor} lineWidth={2} heldUntil={wallClock} />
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
          <div class="battery-arc" title={socHeld ? `Last valid SoC received ${new Date(lastSocReading.recordedAt).toLocaleString()}; awaiting a valid update` : undefined}>
            <Arc value={soc} color={socColor} label="" sublabel={fmt($items.DCData_Current, ' A', 1)} />
          </div>
          <div class="battery-meta">
            <div class="batt-status">
              <span class="batt-icon" class:charging={battIndicator.text === 'charging'} style="color: {socColor}">
                <OhIcon icon={batteryStatusIcon} size="1.35rem" />
              </span>
              <span class="batt-indicator" title="Solar charger status" style="color: {battIndicator.color}">{battIndicator.glyph} {chargerStatus}</span>
            </div>
            <span class="batt-runtime batt-runtime-empty"><strong>Empty</strong> {battRuntimeEmpty}</span>
            <span class="batt-runtime batt-runtime-full"><strong>Full</strong> {battRuntimeFull}</span>
          </div>
        </div>
        <div class="battery-spark"><Sparkline data={shownBattSpark.data} color={socColor} lineWidth={2} curveSmooth={0.25} preserveSamples={true} heldUntil={shownBattSpark.heldUntil} heldLineType="solid" /></div>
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
          <BitcoinCandles points={btcHistory} startMs={btcHistoryStartMs} endMs={btcHistoryEndMs} />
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
          <CompassRose degrees={windDeg} speed={windSpeedR} gust={windGustR} showGust={false} accent={windAccent} />
        </div>
        <div class="wind-meta">
          <span class="wind-gust" style="color: {windGustColor}">gust {windGustR === null ? '—' : windGustR}</span>
          <span class="wind-separator" aria-hidden="true">·</span>
          <span class="wind-max" style="color: {windMaxColor}">max {windGustMaxToday === null ? '—' : Math.round(windGustMaxToday)} mph</span>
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
            {fmt(pressure.value, '', 2)} <span class="unit">inHg</span>
          </div>
        </div>
        <div class="baro-spark"><Sparkline data={baroSpark} color={colors.label} lineWidth={2} smoothingAlpha={0.12} heldUntil={wallClock} /></div>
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
          <span class="sm-icon"><OhIcon icon={$items.SunPhaseIcon} size="1em" /></span>
          <span class="sm-times" title={daylightTitle}>&uarr;{sunRiseText} &darr;{sunSetText}</span>
        </div>
        <div class="sm-row">
          <span class="sm-icon"><OhIcon icon={$items.MoonPhaseicon} size="1em" /></span>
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
          <div class="solar-main">{fmt($items.MPPT60_EnergyFromPV_Today, '', 1)}<span class="unit"> kWh</span></div>
        </div>
        <div class="solar-sub">{liveEnergyForecast?.potentialRemainingTodayKwh != null ? `${liveEnergyForecast.potentialRemainingTodayKwh.toFixed(1)} kWh potential left` : solarTodayForecast === null ? 'PV forecast unavailable' : `of ${fmt(solarTodayForecast, '', 1)} predicted`}</div>
        <div class="solar-current" style="color: {solarColor}">{fmt($items.MPPT60_PV_Power, ' W', 0)} now</div>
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
            <span class="zone-temp">{z.temp === null ? '—' : Math.round(z.temp) + '°'}</span>
            <span class="zone-delta" class:up={z.delta > 0} class:down={z.delta < 0}
              >{z.delta === null ? '—' : z.delta > 0 ? '▲' : z.delta < 0 ? '▼' : '—'}</span
            >
          </div>
        {/each}
      </div>
    </Tile>
  </div>

  <div class="cell forecast-cell">
    <Tile label="Forecast" accent={colors.forecast} hideLabel fill clip centerBody padding="var(--home-forecast-padding, 0.55rem 0.65rem)">
      <DailyForecast days={forecastDays} variant="home" showPv={!SHARED_STATE_ENABLED} onselect={selectForecastDay} />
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
