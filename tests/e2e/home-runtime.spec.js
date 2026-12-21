import { prepareHomeLive } from '../../src/server/presentation/homeLive.js';
import { prepareClock } from '../../src/server/presentation/clock.js';
import { prepareAstronomy } from '../../src/server/presentation/astronomy.js';
import { prepareBitcoinChart } from '../../src/server/presentation/bitcoinChart.js';
import { modalChartDefinition, prepareModalHistory } from '../../src/server/presentation/modalHistory.js';
import { liveHistoryPresentation, prepareLiveHistoryBase } from '../../src/server/presentation/liveHistorySparkline.js';
import { advanceGoatFeederTracker, createGoatFeederTracker, formatGoatFeedings } from '../../src/lib/ui/homeCardState.js';
import { stationStatusPresentation } from '../../src/server/presentation/stationStatus.js';
import { createTelemetryAlertPresentation } from '../../src/server/presentation/telemetryAlerts.js';
import { prepareBatteryCard } from '../../src/server/presentation/batteryCard.js';
import { prepareHistoryChart } from '../../src/server/presentation/historyChart.js';
import { createHistoryReader } from '../../src/server/presentation/historyReader.js';
import { createHomeHistoryOwner, HOME_HISTORY_ITEMS } from '../../src/server/presentation/homeHistory.js';
import { expect, test } from './fixture-test.js';
import { energyForecastFixture } from '../fixtures/energyForecast.js';
import { createServer } from './fixture-server.js';
import { readFile } from 'node:fs/promises';
import { installPreparedStream, publishPreparedScope } from './prepared-stream-fixture.js';
import { prepareEnergyForecast } from '../../src/server/presentation/energyForecast.js';
import { prepareForecastWithDetails } from '../../src/server/presentation/forecastDetails.js';
import { prepareBitcoinCard } from '../../src/server/presentation/bitcoinCard.js';

const TARGETS = [
  { name: 'm9-1340x800', width: 1340, height: 800 },
  { name: 'laptop-1280x720', width: 1280, height: 720 },
];

const BASE_STATES = {
  AmbientWeatherWS2902A_ApparentTemperature: '71.8',
  AmbientWeatherWS2902A_UVIndex: '0',
  AmbientWeatherWS2902A_IndoorSensor_RelativeHumidity: '35',
  AmbientWeatherWS2902A_IndoorSensor_Temperature: '70.2',
  AmbientWeatherWS2902A_PressureTrend: 'steady',
  AmbientWeatherWS2902A_RainFallDay: '9.99',
  AmbientWeatherWS2902A_RainFallEvent: '0.42',
  AmbientWeatherWS2902A_RainFallHourlyRate: '0',
  AmbientWeatherWS2902A_RainFallMonth: '4.90',
  AmbientWeatherWS2902A_RainFallWeek: '1.72',
  AmbientWeatherWS2902A_WeatherDataWs2902a_PressureRelative: '30.12',
  AmbientWeatherWS2902A_WeatherDataWs2902a_RelativeHumidity: '37',
  AmbientWeatherWS2902A_WeatherDataWs2902a_Temperature: '73.4',
  AmbientWeatherWS2902A_WindDirection: '0',
  AmbientWeatherWS2902A_WindGust: '18',
  AmbientWeatherWS2902A_WindSpeed: '11',
  BatteryChargingStatus: 'OFF',
  BatteryIcon: 'iconify:mdi:battery-60',
  BMS_Comms_Status: 'OK',
  BMS_DevicePresent: '1',
  BMS_SOC: '62',
  BMS_TimeToDischarge_Smoothed: '640',
  BMS_TimeToFull_Smoothed: '1040',
  BTC_Price_24h_PercentChange: '-1.25',
  BTC_USD_Price: '118532',
  ConextGateway_ACPowerValue: '112',
  Current_US_AQI: '42',
  DCData_Current: '-4.2',
  DCData_Native_Power: '-120',
  DCData_Voltage: '52',
  East_Bed_Socket_Outlet_2_Power: 'OFF',
  Forecast_AQI: '501',
  Forecast_Daily_JSON: JSON.stringify(Array.from({ length: 7 }, (_, index) => ({
    d: index === 0 ? 'Today' : `Day ${index + 1}`,
    hi: 79 + index,
    lo: 49 + index,
    pv: 5.2 + index / 2,
    w: index % 3,
  }))),
  GoatFeedingsToday: '2',
  Goat_Plugs_Outlet2_Switch: 'ON',
  IndoorTemp_24h_High: '72',
  IndoorTemp_24h_Low: '67',
  MoonPhaseicon: 'iconify:mdi:moon-waxing-crescent',
  Moon_MoonPhaseName: 'Waxing crescent',
  MPPT60_EnergyFromPV_Today: '5.2',
  MPPT60_PV_Power: '40',
  OutdoorTemp_24h_High: '79',
  OutdoorTemp_24h_Low: '51',
  Predicted_Curtailment_Hours: '0',
  Predicted_PV_Today_kWh: '7.1',
  Predicted_SoC_Trough_Tomorrow: '58',
  SkyConditionIcon: 'iconify:bi:sun-fill',
  SouthOutlet_LastAutoRun: '2026-07-18T12:00:00Z',
  SouthOutlet_Outlet2_Switch: 'OFF',
  SunPhaseIcon: 'iconify:mdi:white-balance-sunny',
  Sun_Rise_Start: '2026-07-18T05:58:00-06:00',
  Sun_Set_End: '2026-07-18T20:18:00-06:00',
  Thermal_Advisory: 'none',
};

let server;
let baseURL;

test.beforeAll(async () => {
  server = await createServer({
    root: process.cwd(),
    logLevel: 'error',
    server: { port: 0, strictPort: false },
  });
  await server.listen();
  baseURL = server.resolvedUrls.local[0];
});

test.afterAll(async () => {
  await server?.close();
});

function socReceipt(at, soc = 62) {
  return JSON.stringify({ version: 1, streamEpoch: '123e4567-e89b-42d3-a456-426614174000',
    recordedAt: at, status: 'valid', reason: 'ok', observedAt: at - 1000,
    scaleObservedAt: at - 1000, validUntil: at + 119000, soc });
}

function datedPredictionReceipt(now, thermalAdvisory = 'none|No thermal action needed') {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'America/Denver', year: 'numeric', month: '2-digit', day: '2-digit',
  }).formatToParts(now);
  const date = Object.fromEntries(parts.map(({ type, value }) => [type, value]));
  return JSON.stringify({ version: 1, predictionDay: `${date.year}-${date.month}-${date.day}`,
    issuedAt: new Date(now - 10_000).toISOString(), pvTodayKwh: 3.3,
    curtailmentHoursToday: 1.5, overnightTroughSocPct: 59, thermalAdvisory });
}

function layoutStation(states, nowMs) {
  const iso = at => new Date(at).toISOString();
  const receivedAt = iso(nowMs - 1000);
  const validUntil = iso(nowMs + 90000);
  const pressure = 'WeatherStation_PressureAbsoluteV2';
  const total = 'AmbientWeatherWS2902A_RainFallTotal';
  const values = { ...states, [pressure]: 30.12, [total]: 100,
    AmbientWeatherWS2902A_WindDirectionDegrees: states.AmbientWeatherWS2902A_WindDirection };
  const fields = Object.fromEntries(Object.entries(values)
    .filter(([name, value]) => (name.startsWith('AmbientWeatherWS2902A_') || name === pressure) && Number.isFinite(Number(value)))
    .map(([name, value]) => [name, { value: Number(value), status: 'fresh',
      role: name.includes('IndoorSensor') || name === pressure ? 'indoor' : 'outdoor', receivedAt, validUntil }]));
  function rain(value, unit, duration) {
    const number = Number(value);
    return Number.isFinite(number) ? { value: number, lower: number, upper: number, unit,
      start: iso(nowMs - duration), end: iso(nowMs), periodValidUntil: iso(nowMs + 3600000) } : undefined;
  }
  const trend = states.AmbientWeatherWS2902A_PressureTrend;
  const report = {
    schema: 'earthship-station-ingestion/v2', generatedAt: iso(nowMs), fields,
    flat: { ...Object.fromEntries(Object.entries(fields).map(([name, field]) => [name, field.value])), WeatherStation_PressureTrendV2: trend },
    sensors: { outdoor: { status: 'fresh' }, indoor: { status: 'fresh' } },
    pressure: trend === 'falling' ? { identity: 'station_absolute',
      method: 'three_hour_boundary_bracket_change_0.01inHg/v1', supportSeconds: 10800,
      changeBoundsInHg: [-0.05, -0.04] } : null,
    rain: { schema: 'earthship-station-rain-products/v2', status: 'fresh', products: {
      day: rain(states.AmbientWeatherWS2902A_RainFallDay, 'in', 3600000),
      week: rain(states.AmbientWeatherWS2902A_RainFallWeek, 'in', 86400000),
      rate_10min: rain(states.AmbientWeatherWS2902A_RainFallHourlyRate, 'in/h', 600000),
    } },
  };
  return stationStatusPresentation(JSON.stringify(report), { nowMs, auxiliary: states });
}

async function openHomeFixture(page, target, { states = {}, staleSeconds = 90, pvWatts = 410, batteryWatts = 150 } = {}) {
  let nowMs = Date.parse('2026-09-10T14:00:00-06:00');
  const activeStates = homeReadings(nowMs, pvWatts, batteryWatts, states);
  const historyRequests = [];
  const unexpectedExternalRequests = [];
  const pageErrors = [];
  let retainedSoc = null;
  let tracker = createGoatFeederTracker();
  let activationCue = null;
  const projectAlerts = createTelemetryAlertPresentation();
  page.on('pageerror', error => pageErrors.push(error.message));
  page.on('request', request => {
    if (!['127.0.0.1', 'localhost'].includes(new URL(request.url()).hostname)) unexpectedExternalRequests.push(request.url());
  });
  const pointRows = (values, start = nowMs - 3 * 3600000, end = nowMs) => values.map((value, index) =>
    ({ time: start + Math.floor((end - start) * index / values.length), state: String(value) }));
  function prepare() {
    const station = layoutStation(activeStates, nowMs);
    const history = {
      outdoor: { highLabel: '80°', lowLabel: '53°' },
      indoor: { highLabel: '74°', lowLabel: '64°' },
      gustLabel: '18', gustColor: '#ff9800',
      energy: { pvValueLabel: '5.2', loadLabel: '~8.0 kWh', netLabel: '~−2.8 kWh',
        accessibleLabel: 'Today: 5.2 kWh in · ~8.0 kWh used · ~−2.8 kWh net.' },
    };
    const discharge = Number(activeStates.BMS_TimeToDischarge_Smoothed);
    const charge = Number(activeStates.BMS_TimeToFull_Smoothed);
    activeStates.BMS_Runtime_Evaluation_JSON = JSON.stringify({ version: 1, evaluatedAt: nowMs,
      discharge: { basis: 'now', minutes: Number.isFinite(discharge) ? discharge : null },
      charge: { estimator: Number.isFinite(charge) ? 'native_register' : null,
        minutes: Number.isFinite(charge) ? charge : null },
    });
    const { data, retainedSoc: next } = prepareHomeLive(activeStates, nowMs, { previousSoc: retainedSoc,
      batteryRows: pointRows([59, 60, 62]) });
    retainedSoc = next;
    const spark = values => liveHistoryPresentation(prepareLiveHistoryBase(pointRows(values), null, nowMs), nowMs);
    const evidence = Object.fromEntries([OUTDOOR, INDOOR].map(name =>
      [name, { state: activeStates[name], lastKnown: nowMs - 1000, available: true }]));
    const astronomy = prepareAstronomy({ states: activeStates, evidence: {}, sunOnline: false, moonOnline: false, connected: true }, { nowMs }).data;
    // Exercise the layout with deliberately long prepared copy even though
    // normal astronomy only accepts its registered phase names.
    if (activeStates.Moon_MoonPhaseName.length > 24) {
      astronomy.moonLabel = 'Waxing Gibbous Approaching The Full Moon';
    }
    const feedingText = formatGoatFeedings(activeStates.GoatFeedingsToday);
    return {
      'station-status': station.data, zones: { rows: station.zones.rows },
      'home-metrics': { ...data, history },
      'home-sparklines': { history: { outdoorSpark: spark([53, 70, 80]), indoorSpark: spark([64, 70, 74]), pressureSpark: spark([30.1, 30.15, 30.12]) } },
      'connection-status': staleSeconds < 1 ? { label: 'openHAB connection: stale', text: 'stale', color: '#eab308' }
        : { label: 'openHAB connection: live', text: 'live', color: '#22c55e' },
      'telemetry-alerts': projectAlerts({ states: activeStates, evidence, acquisition: { BMS_SOC_Evidence_JSON: nowMs } }, { nowMs }).data,
      'bitcoin-card': prepareBitcoinCard(activeStates, nowMs).data,
      'goat-feedings': { feedingText, accessibleLabel: 'Goat feedings: ' + feedingText, activationCue },
      astronomy, clock: prepareClock(nowMs).data,
    };
  }
  await page.route('**/api/charts/v1/**', route => {
    const url = new URL(route.request().url());
    const chart = url.searchParams.get('chart');
    const hours = Number(url.searchParams.get('hours'));
    const width = Number(url.searchParams.get('width'));
    const kind = url.pathname.split('/').at(-1);
    const endMs = nowMs;
    const startMs = endMs - hours * 3600000;
    const bitcoin = chart === 'home-bitcoin' || chart === 'bitcoin';
    const bitcoinRows = () => {
      const quarter = 15 * 60000;
      return Array.from({ length: hours * 4 }, (_, index) => {
        const hour = Math.floor(index / 4);
        const patterns = [[0, 20, 60, 80], [80, 60, 20, 0], [30, 60, 0, 30]];
        return { time: startMs + index * quarter,
          state: String(118000 + hour * 100 + (hours === 4 ? 5000 : 0) + patterns[hour % 3][index % 4]) };
      });
    };
    historyRequests.push({ name: bitcoin ? 'BTC_USD_Price' : chart, chart, hours, startMs, endMs, url: url.toString() });
    let data;
    if (kind === 'inline' && bitcoin) {
      data = { ...prepareBitcoinChart({ rows: bitcoinRows(), hours, nowMs, compact: true }), state: 'ready' };
    } else if (kind === 'modal') {
      const definition = modalChartDefinition(chart);
      const pointsPerSeries = definition.series.map(() => bitcoin ? bitcoinRows() : pointRows([53, 68, 80, 72], startMs, endMs));
      data = prepareModalHistory({ chart, hours, width, nowMs, result: { state: 'ready', pointsPerSeries, errors: [] } });
    } else return route.fallback();
    return route.fulfill({ headers: { 'X-Earthship-Chart-Lease-Ms': '30000' },
      json: { schema: `earthship-${kind}-history/v1`, chart, hours, width, displayId: 'a'.repeat(64), data } });
  });
  async function emitState(name, value) {
    nowMs += 1;
    activeStates[name] = value;
    if (name === 'Goat_Plugs_Outlet2_Switch') {
      const next = advanceGoatFeederTracker(tracker, value);
      tracker = next.tracker;
      if (next.activated) activationCue = 'fixture:1';
    }
    for (const [scope, data] of Object.entries(prepare())) await publishPreparedScope(page, scope, data);
  }
  tracker = advanceGoatFeederTracker(tracker, activeStates.Goat_Plugs_Outlet2_Switch).tracker;
  await openPreparedHome(page, prepare(), target);
  await expect(page.locator('.outdoor-spark svg')).toBeVisible();
  return { historyRequests, pageErrors, unexpectedExternalRequests, emitState, now: () => nowMs };
}

const OUTDOOR = 'AmbientWeatherWS2902A_WeatherDataWs2902a_Temperature';
const INDOOR = 'AmbientWeatherWS2902A_IndoorSensor_Temperature';
const DAY_START = Date.parse('2026-09-10T00:00:00-06:00');
const NEXT_DAY_START = Date.parse('2026-09-11T00:00:00-06:00');
const LOAD = 'ConextGateway_ACPowerValue';
const GUST = 'AmbientWeatherWS2902A_WindGust';

test('ordinary overcast and stale sky icons render without full offline collection downloads', async ({ page }) => {
  const fullRequests = [];
  await page.route(/iconify-json.*(?:mdi|bi).*icons/, (route) => {
    fullRequests.push(route.request().url());
    return route.abort();
  });
  await page.setViewportSize({ width: TARGETS[0].width, height: TARGETS[0].height });
  await installPreparedStream(page, { astronomy: { skyIcon: 'iconify:bi:clouds-fill' } });
  await page.goto(baseURL + '#/home');
  const collections = Object.fromEntries(await Promise.all(['mdi', 'bi'].map(async (prefix) =>
    [prefix, JSON.parse(await readFile(`src/lib/ui/icons/${prefix}-common.json`, 'utf8'))])));
  for (const name of ['bi:clouds-fill', 'mdi:cloud-alert', 'mdi:help-circle', 'mdi:weather-sunset']) {
    await publishPreparedScope(page, 'astronomy', { skyIcon: `iconify:${name}` });
    const [prefix, key] = name.split(':');
    const path = /\bd="([^"]+)"/.exec(collections[prefix].icons[key].body)[1];
    await expect(page.locator('.cond-icon svg path').first()).toHaveAttribute('d', path);
  }
  expect(fullRequests).toEqual([]);
});

async function openPreparedHome(page, scopes, target = TARGETS[0]) {
  await page.setViewportSize({ width: target.width, height: target.height });
  await installPreparedStream(page, scopes);
  await page.goto(baseURL + '#/home', { waitUntil: 'domcontentloaded' });
}

test('Home displays the prepared curtailment forecast and withdraws it on expiry', async ({ page }) => {
  const raw = JSON.stringify(energyForecastFixture('2026-09-24T06:59:00-06:00'));
  const prepared = nowMs => prepareEnergyForecast(raw, { sharedStateEnabled: false, nowMs })?.data ?? null;
  await openPreparedHome(page, { 'energy-forecast': prepared(Date.parse('2026-09-24T07:00:00-06:00')) });
  await expect(page.locator('.curtail-lamp')).toContainText('curtail 3.0 kWh · 24h');
  await expect(page.locator('.curtail-lamp .lamp-dot')).toHaveClass(/active/);
  await publishPreparedScope(page, 'energy-forecast', prepared(Date.parse('2026-09-24T07:15:00-06:00')));
  await expect(page.locator('.curtail-lamp')).toContainText('curtail — · 24h');
  await expect(page.locator('.curtail-lamp .lamp-dot')).not.toHaveClass(/active/);
});

test('Solar comparison follows the dated forecast across local midnight', async ({ page }) => {
  const detailRaw = JSON.stringify({
    version: 1,
    generatedAt: '2026-09-23T23:20:00-06:00',
    timezone: 'America/Denver',
    days: [
      { date: '2026-09-23', summary: { highF: null, lowF: null, precipPct: null, weatherCode: null, pvKwh: 3.42 }, hours: [] },
      { date: '2026-09-24', summary: { highF: null, lowF: null, precipPct: null, weatherCode: null, pvKwh: 3.3 }, hours: [] },
    ],
  });
  const prepared = nowMs => prepareForecastWithDetails({ core: { detailRaw, acquiredAt: nowMs } }, { sharedStateEnabled: false, nowMs }).data;
  await openPreparedHome(page, { 'forecast-daily': prepared(Date.parse('2026-09-23T23:59:10-06:00')) });
  await expect(page.locator('.solar-sub')).toHaveText('of 3.4 predicted');
  await expect(page.locator('.forecast-cell [data-forecast-day]').first()).toHaveAttribute('data-forecast-day', '2026-09-23');
  await publishPreparedScope(page, 'forecast-daily', prepared(Date.parse('2026-09-24T00:00:10-06:00')));
  await expect(page.locator('.solar-sub')).toHaveText('of 3.3 predicted');
  await expect(page.locator('.forecast-cell [data-forecast-day]').first()).toHaveAttribute('data-forecast-day', '2026-09-24');
  await expect(page.locator('.forecast-cell .day-label').first()).toHaveText('Today');
});

test('Home does not present a stale detail or undated legacy forecast as current', async ({ page }) => {
  const detailRaw = JSON.stringify({
    version: 1, generatedAt: '2026-09-24T12:00:00-06:00', timezone: 'America/Denver',
    days: [{ date: '2026-09-24', summary: { highF: 80, lowF: 50,
      precipPct: 0, weatherCode: 1, pvKwh: 3.3 }, hours: [] }],
  });
  const nowMs = Date.parse('2026-09-24T17:01:00-06:00');
  const { data } = prepareForecastWithDetails({ core: { detailRaw, acquiredAt: nowMs } }, { sharedStateEnabled: false, nowMs });
  await openPreparedHome(page, { 'forecast-daily': data });
  await expect(page.locator('.forecast-cell .forecast-empty')).toHaveText('Forecast unavailable');
  await expect(page.locator('.forecast-cell [data-forecast-day]')).toHaveCount(0);
});

test('Bitcoin receipt warning expires and recovers without a price change', async ({ page }) => {
  const origin = Date.parse('2026-09-20T14:00:00-06:00');
  let displayed = '118532';
  let receipt;
  const prepared = now => prepareBitcoinCard({ BTC_USD_Price: displayed, BTC_Output_Receipt_JSON: receipt }, now).data;
  await page.setViewportSize({ width: TARGETS[0].width, height: TARGETS[0].height });
  await installPreparedStream(page, { 'bitcoin-card': prepared(origin) });
  await page.goto(baseURL + '#/home');
  const warning = page.locator('.btc-feed-status');
  await expect(warning).toHaveText('Feed unknown');

  const publish = now => publishPreparedScope(page, 'bitcoin-card', prepared(now));
  const receive = (receivedAt, price) => {
    receipt = JSON.stringify({ version: 1, field: 'bitcoin.usd', receivedAt, price });
    return publish(receivedAt);
  };
  await receive(origin, 118532);
  await expect(warning).toHaveCount(0);
  await expect(page.locator('.btc-price')).toHaveText('$118,532');
  await publish(origin + 120000);
  await expect(warning).toHaveText('Feed stale');
  const fits = await warning.evaluate(el => {
    const a = el.getBoundingClientRect(), b = el.parentElement.getBoundingClientRect();
    return a.left >= b.left && a.right <= b.right + 0.5 && a.bottom <= b.bottom;
  });
  expect(fits).toBe(true);
  await receive(origin + 120000, 118532);
  await expect(warning).toHaveCount(0);
  await receive(origin + 120001, null);
  await expect(warning).toHaveText('Feed error');
  await receive(origin + 120002, 118533);
  await expect(warning).toHaveText('Price syncing');
  displayed = '118533';
  await publish(origin + 120003);
  await expect(warning).toHaveCount(0);
  await expect(page.locator('.btc-price')).toHaveText('$118,533');
});

async function openPreparedHomeHistory(page, initialAt, fixtureRows, { target, station = null } = {}) {
  let at = Date.parse(initialAt);
  const historyRequests = [];
  const reader = createHistoryReader({
    upstream: 'http://fixture.invalid',
    items: HOME_HISTORY_ITEMS,
    now: () => at,
    fetchImpl: async input => {
      const url = new URL(input);
      const name = decodeURIComponent(url.pathname.split('/').at(-1));
      const startMs = Date.parse(url.searchParams.get('starttime'));
      const endMs = Date.parse(url.searchParams.get('endtime'));
      const request = { name, startMs, endMs, url };
      historyRequests.push(request);
      const rows = await fixtureRows(request);
      return rows === null ? new Response(null, { status: 503 }) : Response.json({data: rows ?? []});
    },
  });
  const owner = createHomeHistoryOwner({ reader, now: () => at });
  const display = () => {
    const { outdoorSpark, indoorSpark, pressureSpark, ...metrics } =
      owner.prepare(station, at, BASE_STATES.MPPT60_EnergyFromPV_Today).data;
    return {
      'home-metrics': { history: metrics },
      'home-sparklines': { history: { outdoorSpark, indoorSpark, pressureSpark } },
    };
  };
  const initial = owner.refresh(station);
  await openPreparedHome(page, display(), target);
  await page.locator('.home-grid').waitFor();
  return {
    initial, historyRequests,
    refresh(time) {
      at = Date.parse(time);
      return owner.refresh(station);
    },
    setStation(value) { station = value; },
    async publish(homeMetrics = {}) {
      const scopes = display();
      Object.assign(scopes['home-metrics'], homeMetrics);
      for (const [scope, data] of Object.entries(scopes)) await publishPreparedScope(page, scope, data);
    },
    close() { owner.close(); reader.close(); },
  };
}

test.describe('Home daily gust ownership', () => {
  test('includes midnight carry and excludes end look-ahead', async ({ page }) => {
    const runtime = await openPreparedHomeHistory(page, '2026-09-10T02:00:00-06:00',
      ({ name, startMs, endMs }) => name === GUST ? [
        { time: startMs, state: '25' }, { time: startMs + 60_000, state: '10' },
        { time: endMs, state: '999' },
      ] : []);
    try {
      await runtime.initial;
      await runtime.publish();
      await expect(page.locator('.wind-max')).toHaveText('max 25 mph');
    } finally { runtime.close(); }
  });
  test('clears yesterday maximum until new-day history arrives', async ({ page }) => {
    let release;
    const pending = new Promise(resolve => { release = resolve; });
    const runtime = await openPreparedHomeHistory(page, '2026-09-10T23:59:10-06:00',
      async ({ name, startMs }) => {
        if (name !== GUST) return [];
        if (startMs === NEXT_DAY_START) await pending;
        return [{ time: startMs, state: startMs === DAY_START ? '40' : '10' }];
      });
    try {
      await runtime.initial;
      await runtime.publish();
      await expect(page.locator('.wind-max')).toHaveText('max 40 mph');
      const refresh = runtime.refresh('2026-09-11T00:00:10-06:00');
      await runtime.publish();
      await expect(page.locator('.wind-max')).toHaveText('max — mph');
      release();
      await refresh;
      await runtime.publish();
      await expect(page.locator('.wind-max')).toHaveText('max 10 mph');
    } finally { release(); runtime.close(); }
  });
  test('rejects a late old-day gust response', async ({ page }) => {
    let release, signalOldRead;
    const pending = new Promise(resolve => { release = resolve; });
    const oldReadStarted = new Promise(resolve => { signalOldRead = resolve; });
    const runtime = await openPreparedHomeHistory(page, '2026-09-10T23:59:10-06:00',
      async ({ name, startMs }) => {
        if (name !== GUST) return [];
        if (startMs === DAY_START) { signalOldRead(); await pending; }
        return [{ time: startMs, state: startMs === DAY_START ? '40' : '10' }];
      });
    try {
      await oldReadStarted;
      await runtime.refresh('2026-09-11T00:00:10-06:00');
      await runtime.publish();
      await expect(page.locator('.wind-max')).toHaveText('max 10 mph');
      release();
      await runtime.initial;
      await runtime.publish();
      await expect(page.locator('.wind-max')).toHaveText('max 10 mph');
    } finally { release(); runtime.close(); }
  });
  test('shows unavailable when the new-day request fails', async ({ page }) => {
    const runtime = await openPreparedHomeHistory(page, '2026-09-10T23:59:10-06:00',
      ({ name, startMs }) => name !== GUST ? [] : startMs === NEXT_DAY_START ? null : [{ time: startMs, state: '40' }]);
    try {
      await runtime.initial;
      await runtime.publish();
      await expect(page.locator('.wind-max')).toHaveText('max 40 mph');
      await runtime.refresh('2026-09-11T00:00:10-06:00');
      await runtime.publish();
      await expect(page.locator('.wind-max')).toHaveText('max — mph');
    } finally { runtime.close(); }
  });
});

test.describe('Home daily load estimate', () => {
  test('includes constant carry and tail, excluding end look-ahead', async ({ page }) => {
    const runtime = await openPreparedHomeHistory(page, '2026-09-10T02:00:00-06:00',
      ({ name, startMs, endMs }) => name === LOAD ?
        [{ time: startMs, state: '1000' }, { time: endMs, state: '999999' }] : []);
    try {
      await runtime.initial;
      await runtime.publish();
      await expect(page.locator('.pf-line2')).toHaveAccessibleName(/~2\.0 kWh used/);
      await expect(page.locator('.pf-line2')).toHaveAccessibleName(/~\+3\.2 kWh net/);
    } finally { runtime.close(); }
  });
  for (const failure of ['missing carry', 'request failure']) {
    test(`shows unavailable for ${failure}`, async ({ page }) => {
      const runtime = await openPreparedHomeHistory(page, '2026-09-10T02:00:00-06:00',
        ({ name, startMs }) => name !== LOAD ? [] : failure === 'request failure' ? null :
          [{ time: startMs + 60_000, state: '1000' }]);
      try {
        await runtime.initial;
        await runtime.publish();
        await expect(page.locator('.pf-line2')).toHaveAccessibleName(/— used/);
        await expect(page.locator('.pf-line2')).toHaveAccessibleName(/— net/);
      } finally { runtime.close(); }
    });
  }
  test('clears yesterday total while new-day history is pending', async ({ page }) => {
    let release;
    const pending = new Promise(resolve => { release = resolve; });
    const runtime = await openPreparedHomeHistory(page, '2026-09-10T23:59:10-06:00',
      async ({ name, startMs }) => {
        if (name !== LOAD) return [];
        if (startMs === NEXT_DAY_START) await pending;
        return [{ time: startMs, state: '1000' }];
      });
    try {
      await runtime.initial;
      await runtime.publish();
      await expect(page.locator('.pf-line2')).toHaveAccessibleName(/~24\.0 kWh used/);
      const refresh = runtime.refresh('2026-09-11T00:00:10-06:00');
      await runtime.publish();
      await expect(page.locator('.pf-line2')).toHaveAccessibleName(/— used/);
      release();
      await refresh;
      await runtime.publish();
      await expect(page.locator('.pf-line2')).toHaveAccessibleName(/~0\.0 kWh used/);
    } finally { release(); runtime.close(); }
  });
  test('does not let a late old-day response overwrite the new day', async ({ page }) => {
    let release, signalOldRead;
    const pending = new Promise(resolve => { release = resolve; });
    const oldReadStarted = new Promise(resolve => { signalOldRead = resolve; });
    const runtime = await openPreparedHomeHistory(page, '2026-09-10T23:59:10-06:00',
      async ({ name, startMs }) => {
        if (name !== LOAD) return [];
        if (startMs === DAY_START) { signalOldRead(); await pending; }
        return [{ time: startMs, state: '1000' }];
      });
    try {
      await oldReadStarted;
      await runtime.refresh('2026-09-11T00:00:10-06:00');
      await runtime.publish();
      await expect(page.locator('.pf-line2')).toHaveAccessibleName(/~0\.0 kWh used/);
      release();
      await runtime.initial;
      await runtime.publish();
      await expect(page.locator('.pf-line2')).toHaveAccessibleName(/~0\.0 kWh used/);
    } finally { release(); runtime.close(); }
  });
});

for (const target of TARGETS) {
  test(`sparklines preserve elapsed-time spacing on ${target.name}`, async ({ page }) => {
    const runtime = await openPreparedHomeHistory(page, '2026-09-10T08:00:00-06:00',
      ({ name, startMs }) => [OUTDOOR, INDOOR].includes(name)
        ? [0, 60_000, 3_600_000].map((offset, index) => ({
          time: startMs + offset, state: String(65 + index),
        })) : [], { target });
    try {
      await runtime.initial;
      await runtime.publish();
      await expect(page.locator('.indoor-spark svg')).toBeVisible();
      await expect.poll(async () => page.evaluate(async () => {
        const { echarts } = await import('/src/lib/charts/echarts.js');
        return ['.outdoor-spark .sparkline', '.indoor-spark .sparkline'].map((selector) => {
          const chart = echarts.getInstanceByDom(document.querySelector(selector));
          return chart?.getOption().series[0].data.length ?? 0;
        });
      })).toEqual([3, 3]);
      const charts = await page.evaluate(async () => {
        const { echarts } = await import('/src/lib/charts/echarts.js');
        return ['.outdoor-spark .sparkline', '.indoor-spark .sparkline'].map((selector) => {
          const el = document.querySelector(selector);
          const chart = echarts.getInstanceByDom(el);
          const option = chart.getOption();
          const points = option.series[0].data;
          const pixels = points.map(([time]) => chart.convertToPixel({ xAxisIndex: 0 }, time));
          return {
            axis: option.xAxis[0].type,
            times: points.map(([time]) => time),
            ratio: (pixels[1] - pixels[0]) / (pixels[2] - pixels[0]),
            width: el.clientWidth,
            height: el.clientHeight,
            hiddenAxis: !option.xAxis[0].show,
          };
        });
      });
      for (const chart of charts) {
        expect(chart.axis).toBe('value');
        expect(chart.times).toHaveLength(3);
        expect(chart.times[1] - chart.times[0]).toBe(60_000);
        expect(chart.times[2] - chart.times[0]).toBe(3_600_000);
        expect(chart.ratio).toBeCloseTo(1 / 60, 6);
        expect(chart.width).toBeGreaterThan(100);
        expect(chart.height).toBeGreaterThan(20);
        expect(chart.hiddenAxis).toBe(true);
      }
    } finally { runtime.close(); }
  });
}

test('Home holds temperature only from a fresh station receipt', async ({ page }) => {
  const initialAt = '2026-09-10T08:00:00-06:00';
  const nowMs = Date.parse(initialAt);
  const receiptAt = nowMs - 30_000;
  const runtime = await openPreparedHomeHistory(page, initialAt, ({ name, startMs, endMs, url }) =>
    [OUTDOOR, INDOOR].includes(name) && endMs - startMs === 6 * 3_600_000 && url.searchParams.get('boundary') === 'true'
      ? [{ time: startMs, state: '70' }, { time: endMs, state: '99' }] : []);
  const series = () => page.evaluate(async () => {
    const { echarts } = await import('/src/lib/charts/echarts.js');
    return ['.outdoor-spark .sparkline', '.indoor-spark .sparkline'].map(selector =>
      echarts.getInstanceByDom(document.querySelector(selector))?.getOption().series
        .map(line => ({ rows: line.data, style: line.lineStyle.type })));
  });
  try {
    await runtime.initial;
    await runtime.publish();
    await expect.poll(async () => (await series()).map(rows => rows?.[0].rows.length)).toEqual([1, 1]);
    for (const lines of await series()) {
      expect(lines[0].rows[0][1]).toBe(70);
      expect(lines.slice(1).flatMap(line => line.rows)).toEqual([]);
    }

    const reading = { fresh: true, value: 70, receivedAt: receiptAt, expiresAt: nowMs + 90_000 };
    runtime.setStation({ status: 'available', validUntil: new Date(reading.expiresAt).toISOString(),
      source: { readings: { [OUTDOOR]: reading, [INDOOR]: reading } } });
    await runtime.publish();
    await expect.poll(async () => (await series()).map(rows => rows?.[1]?.rows.length)).toEqual([2, 2]);
    for (const lines of await series()) {
      expect(lines[0].rows.at(-1)).toEqual([receiptAt, 70]);
      expect(lines[1]).toEqual({ rows: [[receiptAt, 70], [nowMs, 70]], style: 'dashed' });
    }
    expect(runtime.historyRequests.some(({ name, startMs, endMs, url }) =>
      [OUTDOOR, INDOOR].includes(name) && endMs - startMs === 6 * 3_600_000 &&
      url.searchParams.get('boundary') === 'true')).toBe(true);
  } finally { runtime.close(); }
});

test.describe('Home local-day temperature history ownership', () => {
  const oldDay = '2026-09-10T23:59:10-06:00';
  const newDay = '2026-09-11T00:00:10-06:00';
  const temperatureItems = [OUTDOOR, INDOOR];
  const currentStation = outdoor => ({
    status: 'available', validUntil: '2026-09-11T00:05:00-06:00',
    data: { station: { current: { [OUTDOOR]: outdoor, [INDOOR]: 70.2 } } },
  });
  const dailyRow = ({ name, startMs }) => {
    if (!temperatureItems.includes(name) || ![DAY_START, NEXT_DAY_START].includes(startMs)) return [];
    const value = startMs === DAY_START ? (name === OUTDOOR ? 95 : 85) : (name === OUTDOOR ? 55 : 66);
    return [{ time: startMs, state: String(value) }];
  };
  const extrema = async (page, outdoor, indoor) => {
    await expect(page.locator('.outdoor-hilo')).toHaveText(outdoor);
    await expect(page.locator('.indoor-hilo')).toHaveText(indoor);
  };

  test('includes native start states, clips end states, and bounds daily and sparkline requests', async ({ page }) => {
    const runtime = await openPreparedHomeHistory(page, oldDay, ({ name, startMs, endMs }) => {
      if (!temperatureItems.includes(name) || startMs !== DAY_START) return [];
      const [high, low] = name === OUTDOOR ? [95, 50] : [85, 60];
      return [
        { time: startMs, state: String(high) },
        { time: startMs + 60_000, state: String(low) },
        { time: endMs, state: '999' },
      ];
    });
    try {
      await runtime.initial;
      await runtime.publish();
      await extrema(page, 'H 95° / L 50°', 'H 85° / L 60°');
      expect(await page.locator('body').evaluate(body => body.scrollWidth <= body.clientWidth)).toBe(true);
      const boundary = runtime.historyRequests.filter(({ url }) => url.searchParams.get('boundary') === 'true');
      expect(boundary.map(({ name }) => name).sort()).toEqual([
        INDOOR, INDOOR, OUTDOOR, OUTDOOR, LOAD, GUST, 'WeatherStation_PressureAbsoluteV2',
      ].sort());
      expect(runtime.historyRequests.every(({ startMs, endMs }) => endMs - startMs <= 86400000)).toBe(true);
    } finally { runtime.close(); }
  });

  test('clears yesterday extrema while new-day history is pending', async ({ page }) => {
    let release;
    const pending = new Promise(resolve => { release = resolve; });
    const runtime = await openPreparedHomeHistory(page, oldDay, async request => {
      if (temperatureItems.includes(request.name) && request.startMs === NEXT_DAY_START) await pending;
      return dailyRow(request);
    }, { station: currentStation(73.4) });
    try {
      await runtime.initial;
      await runtime.publish();
      await extrema(page, 'H 95° / L 73°', 'H 85° / L 70°');
      const refresh = runtime.refresh(newDay);
      await runtime.publish();
      await extrema(page, 'H 73° / L 73°', 'H 70° / L 70°');
      release();
      await refresh;
      await runtime.publish();
      await extrema(page, 'H 73° / L 55°', 'H 70° / L 66°');
    } finally { release(); runtime.close(); }
  });

  test('rejects a pre-midnight response resolved after midnight', async ({ page }) => {
    let release, signalOldRead;
    const pending = new Promise(resolve => { release = resolve; });
    const started = new Promise(resolve => { signalOldRead = resolve; });
    const runtime = await openPreparedHomeHistory(page, oldDay, async request => {
      if (request.name === OUTDOOR && request.startMs === DAY_START) {
        signalOldRead();
        await pending;
      }
      return dailyRow(request);
    }, { station: currentStation(73.4) });
    try {
      await started;
      await runtime.refresh(newDay);
      await runtime.publish();
      await extrema(page, 'H 73° / L 55°', 'H 70° / L 66°');
      release();
      await runtime.initial;
      await runtime.publish();
      await extrema(page, 'H 73° / L 55°', 'H 70° / L 66°');
    } finally { release(); runtime.close(); }
  });

  test('keeps current-only and unavailable extrema when the new-day history request fails', async ({ page }) => {
    const runtime = await openPreparedHomeHistory(page, oldDay, request =>
      temperatureItems.includes(request.name) && request.startMs === NEXT_DAY_START ? null : dailyRow(request),
    { station: currentStation(null) });
    try {
      await runtime.initial;
      await runtime.publish();
      await extrema(page, 'H 95° / L 95°', 'H 85° / L 70°');
      await runtime.refresh(newDay);
      await runtime.publish();
      await extrema(page, 'H — / L —', 'H 70° / L 70°');
    } finally { runtime.close(); }
  });

  test('releases Home history subscriptions when hidden and after navigation', async ({ page }) => {
    await openPreparedHome(page, { 'home-metrics': {}, 'home-sparklines': {} });
    const scopes = () => page.evaluate(() => window.fixturePresentationScopes());
    await expect.poll(scopes).toEqual(expect.arrayContaining(['home-metrics', 'home-sparklines']));
    const visibility = hidden => page.evaluate(value => {
      Object.defineProperty(document, 'hidden', { configurable: true, value });
      document.dispatchEvent(new Event('visibilitychange'));
    }, hidden);
    await visibility(true);
    await expect.poll(scopes).toEqual([]);
    await visibility(false);
    await expect.poll(scopes).toEqual(expect.arrayContaining(['home-metrics', 'home-sparklines']));
    await page.goto(baseURL + '#/controls');
    await expect(page.locator('.controls-grid')).toBeVisible();
    await expect.poll(async () => (await scopes()).filter(scope => scope.startsWith('home-'))).toEqual([]);
  });
});

async function homeGeometry(page) {
  return page.evaluate(() => {
    const box = (element) => {
      const rect = element.getBoundingClientRect();
      return {
        left: rect.left,
        top: rect.top,
        right: rect.right,
        bottom: rect.bottom,
        width: rect.width,
        height: rect.height,
      };
    };
    const extent = (element) => ({
      ...box(element),
      clientWidth: element.clientWidth,
      clientHeight: element.clientHeight,
      scrollWidth: element.scrollWidth,
      scrollHeight: element.scrollHeight,
    });
    const grid = document.querySelector('.home-grid');
    const screen = document.querySelector('main.screen');
    const shell = document.querySelector('[data-bounded-shell]');
    const outdoorSvg = document.querySelector('.outdoor-spark svg');
    const compass = document.querySelector('.compass-square');
    const windMeta = document.querySelector('.wind-meta');
    const rainValue = document.querySelector('.rain-cell .value');
    const rainFooter = document.querySelector('.rain-cell .footer');
    const indoor = document.querySelector('.indoor-temp');
    const indoorMeta = document.querySelector('.indoor-meta');
    const northCardinal = [...document.querySelectorAll('.dir-label')].find((label) => label.textContent === 'N');
    const windNeedle = document.querySelector('.compass-needle');
    const sunMoon = document.querySelector('.sm-row');
    const powerFlowLine = document.querySelector('.pf-line1');
    const goatIcon = document.querySelector('.goat-feed-icon, .goat-activation-icon');
    const goatText = document.querySelector('.goat-feeding-text');
    return {
      document: {
        clientWidth: document.documentElement.clientWidth,
        clientHeight: document.documentElement.clientHeight,
        scrollWidth: document.documentElement.scrollWidth,
        scrollHeight: document.documentElement.scrollHeight,
      },
      body: {
        clientWidth: document.body.clientWidth,
        clientHeight: document.body.clientHeight,
        scrollWidth: document.body.scrollWidth,
        scrollHeight: document.body.scrollHeight,
      },
      shell: box(shell),
      screen: {
        ...box(screen),
        clientWidth: screen.clientWidth,
        clientHeight: screen.clientHeight,
        scrollWidth: screen.scrollWidth,
        scrollHeight: screen.scrollHeight,
      },
      grid: {
        ...box(grid),
        rowGap: parseFloat(getComputedStyle(grid).rowGap),
        clientWidth: grid.clientWidth,
        clientHeight: grid.clientHeight,
        scrollWidth: grid.scrollWidth,
        scrollHeight: grid.scrollHeight,
      },
      cells: [...grid.querySelectorAll(':scope > .cell')].map((cell) => ({
        classes: cell.className,
        ...box(cell),
        clientWidth: cell.clientWidth,
        clientHeight: cell.clientHeight,
        scrollWidth: cell.scrollWidth,
        scrollHeight: cell.scrollHeight,
        tile: extent(cell.querySelector('.tile')),
        tileBody: extent(cell.querySelector('.tile-body')),
      })),
      primaryCards: Object.fromEntries(
        ['outdoor', 'indoor', 'battery', 'bitcoin'].map((name) => [
          name,
          box(document.querySelector(`.${name}-cell`)),
        ])
      ),
      rightCards: Object.fromEntries(
        ['wind', 'baro', 'rain', 'sunmoon', 'solar', 'zones'].map((name) => [
          name,
          box(document.querySelector(`.${name}-cell`)),
        ])
      ),
      outdoorSvg: box(outdoorSvg),
      outdoorHost: box(document.querySelector('.outdoor-spark')),
      outdoor: {
        icon: box(document.querySelector('.cond-icon')),
        temp: box(document.querySelector('.big-temp')),
        chips: box(document.querySelector('.outdoor-chips')),
        chipItems: [...document.querySelectorAll('.outdoor-chips > span')].map(box),
        sub: box(document.querySelector('.outdoor-sub')),
        hilo: box(document.querySelector('.outdoor-hilo')),
        spark: box(document.querySelector('.outdoor-spark')),
      },
      indoor: {
        reading: box(document.querySelector('.indoor-reading')),
        icon: box(document.querySelector('.indoor-icon')),
        temp: box(document.querySelector('.indoor-temp')),
        meta: box(document.querySelector('.indoor-meta')),
        humidity: box(document.querySelector('.indoor-hum')),
        hilo: box(document.querySelector('.indoor-hilo')),
        spark: box(document.querySelector('.indoor-spark')),
      },
      rain: {
        stat: box(document.querySelector('.rain-cell .stat')),
        icon: box(document.querySelector('.rain-cell .state-icon')),
        value: box(rainValue),
        footer: box(rainFooter),
        layout: {
          statDisplay: getComputedStyle(document.querySelector('.rain-cell .stat')).display,
          statAlign: getComputedStyle(document.querySelector('.rain-cell .stat')).alignItems,
          statDirection: getComputedStyle(document.querySelector('.rain-cell .stat')).flexDirection,
          iconDisplay: getComputedStyle(document.querySelector('.rain-cell .state-icon')).display,
          valueWhiteSpace: getComputedStyle(rainValue).whiteSpace,
        },
      },
      battery: {
        top: box(document.querySelector('.battery-top')),
        arc: box(document.querySelector('.battery-arc')),
        center: box(document.querySelector('.battery-arc .arc-center')),
        value: box(document.querySelector('.battery-arc .arc-value')),
        meta: box(document.querySelector('.battery-meta')),
        status: box(document.querySelector('.batt-status')),
        icon: box(document.querySelector('.batt-icon')),
        indicator: box(document.querySelector('.batt-indicator')),
        empty: box(document.querySelector('.batt-runtime-empty')),
        full: box(document.querySelector('.batt-runtime-full')),
        spark: box(document.querySelector('.battery-spark')),
      },
      bitcoin: {
        top: box(document.querySelector('.btc-top')),
        chart: box(document.querySelector('.btc-candles')),
      },
      baro: {
        head: box(document.querySelector('.baro-head')),
        icon: box(document.querySelector('.baro-status-icon')),
        value: box(document.querySelector('.baro-value')),
        spark: box(document.querySelector('.baro-spark')),
        trend: box(document.querySelector('.baro-trend')),
      },
      solar: {
        head: box(document.querySelector('.solar-head')),
        icon: box(document.querySelector('.solar-icon')),
        main: box(document.querySelector('.solar-main')),
        sub: box(document.querySelector('.solar-sub')),
        current: box(document.querySelector('.solar-current')),
        curtail: box(document.querySelector('.curtail-lamp')),
      },
      greywater: {
        icon: box(document.querySelector('.gw-icon')),
        text: box(document.querySelector('.gw-text')),
      },
      windNeedleCount: document.querySelectorAll('.compass-needle').length,
      powerFlow: {
        line: extent(powerFlowLine),
      },
      goat: {
        icon: box(goatIcon),
        text: box(goatText),
      },
      windHubCount: document.querySelectorAll('.compass-hub').length,
      windCardinalCount: document.querySelectorAll('.dir-label').length,
      windCardinals: [...document.querySelectorAll('.dir-label')].map((label) => ({ label: label.textContent, ...box(label) })),
      northCardinal: box(northCardinal),
      windNeedle: windNeedle ? box(windNeedle) : null,
      compass: box(compass),
      compassHost: box(document.querySelector('.compass-cap')),
      windMeta: box(windMeta),
      colors: {
        outdoor: getComputedStyle(document.querySelector('.big-temp')).color,
        indoor: getComputedStyle(indoor).color,
      },
      fonts: {
        outdoor: parseFloat(getComputedStyle(document.querySelector('.big-temp')).fontSize),
        indoor: parseFloat(getComputedStyle(indoor).fontSize),
        indoorHumidity: parseFloat(getComputedStyle(document.querySelector('.indoor-hum')).fontSize),
        indoorHilo: parseFloat(getComputedStyle(document.querySelector('.indoor-hilo')).fontSize),
        compassCardinal: parseFloat(getComputedStyle(document.querySelector('.dir-label')).fontSize),
        compassCardinalWeight: getComputedStyle(document.querySelector('.dir-label')).fontWeight,
        rainValue: parseFloat(getComputedStyle(rainValue).fontSize),
        rainFooter: parseFloat(getComputedStyle(rainFooter).fontSize),
        sunMoon: parseFloat(getComputedStyle(sunMoon).fontSize),
        socValue: parseFloat(getComputedStyle(document.querySelector('.battery-arc .arc-value')).fontSize),
      },
      visibleLabels: grid.querySelectorAll('.tile-label').length,
      headerHeight: document.querySelector('header.header').getBoundingClientRect().height,
      centeredBodies: grid.querySelectorAll('[data-tile-center-body]').length,
    };
  });
}

function expectBounded(geometry, target) {
  expect(geometry.document.scrollWidth).toBeLessThanOrEqual(geometry.document.clientWidth);
  expect(geometry.document.scrollHeight).toBeLessThanOrEqual(geometry.document.clientHeight);
  expect(geometry.body.scrollWidth).toBeLessThanOrEqual(geometry.body.clientWidth);
  expect(geometry.body.scrollHeight).toBeLessThanOrEqual(geometry.body.clientHeight);
  expect(geometry.shell.width).toBe(target.width);
  expect(geometry.shell.height).toBe(target.height);
  expect(geometry.screen.scrollWidth).toBeLessThanOrEqual(geometry.screen.clientWidth);
  expect(geometry.screen.scrollHeight).toBeLessThanOrEqual(geometry.screen.clientHeight);
  expect(geometry.grid.scrollWidth).toBeLessThanOrEqual(geometry.grid.clientWidth);
  expect(geometry.grid.scrollHeight).toBeLessThanOrEqual(geometry.grid.clientHeight);
  for (const cell of geometry.cells) {
    expect(cell.left, cell.classes).toBeGreaterThanOrEqual(geometry.grid.left - 0.5);
    expect(cell.top, cell.classes).toBeGreaterThanOrEqual(geometry.grid.top - 0.5);
    expect(cell.right, cell.classes).toBeLessThanOrEqual(geometry.grid.right + 0.5);
    expect(cell.bottom, cell.classes).toBeLessThanOrEqual(geometry.grid.bottom + 0.5);
    expect(cell.scrollWidth, cell.classes).toBeLessThanOrEqual(cell.clientWidth);
    expect(cell.scrollHeight, cell.classes).toBeLessThanOrEqual(cell.clientHeight);
    expect(cell.tile.scrollWidth, `${cell.classes} tile`).toBeLessThanOrEqual(cell.tile.clientWidth);
    expect(cell.tile.scrollHeight, `${cell.classes} tile`).toBeLessThanOrEqual(cell.tile.clientHeight);
    expect(cell.tileBody.scrollWidth, `${cell.classes} body`).toBeLessThanOrEqual(cell.tileBody.clientWidth);
    expect(cell.tileBody.scrollHeight, `${cell.classes} body`).toBeLessThanOrEqual(cell.tileBody.clientHeight);
  }
}

function expectEqualPrimaryCards(geometry) {
  const cards = Object.values(geometry.primaryCards);
  const widths = cards.map(({ width }) => width);
  const heights = cards.map(({ height }) => height);
  expect(Math.max(...widths) - Math.min(...widths)).toBeLessThanOrEqual(1);
  expect(Math.max(...heights) - Math.min(...heights)).toBeLessThanOrEqual(1);
}

function expectAlignedRightPairs(geometry) {
  const { wind, baro, rain, sunmoon, solar, zones } = geometry.rightCards;
  expect(geometry.grid.rowGap).toBeGreaterThan(0);
  for (const [left, right] of [[wind, baro], [rain, sunmoon], [solar, zones]]) {
    expect(Math.abs(left.top - right.top)).toBeLessThanOrEqual(1);
    expect(Math.abs(left.bottom - right.bottom)).toBeLessThanOrEqual(1);
    expect(Math.abs(left.height - right.height)).toBeLessThanOrEqual(1);
  }
  for (const column of [[wind, rain, solar], [baro, sunmoon, zones]]) {
    const lefts = column.map(({ left }) => left);
    const rights = column.map(({ right }) => right);
    expect(Math.max(...lefts) - Math.min(...lefts)).toBeLessThanOrEqual(1);
    expect(Math.max(...rights) - Math.min(...rights)).toBeLessThanOrEqual(1);
  }
  for (const [above, below, label] of [
    [wind, rain, 'Wind to Rain'],
    [baro, sunmoon, 'Baro to Sun/Moon'],
    [rain, solar, 'Rain to Solar'],
    [sunmoon, zones, 'Sun/Moon to Zones'],
  ]) {
    const verticalDistance = below.top - above.bottom;
    expect(Math.abs(verticalDistance - geometry.grid.rowGap), label + " row gap")
      .toBeLessThanOrEqual(1);
  }
}

function expectSocValueContained(geometry, fontSize = 23.2) {
  const { center, value } = geometry.battery;
  expect(value.left).toBeGreaterThanOrEqual(center.left - 0.5);
  expect(value.top).toBeGreaterThanOrEqual(center.top - 0.5);
  expect(value.right).toBeLessThanOrEqual(center.right + 0.5);
  expect(value.bottom).toBeLessThanOrEqual(center.bottom + 0.5);
  // The SVG track has a 40 unit radius and an 8 unit stroke in a 100 unit viewBox.
  expect(value.width).toBeLessThan(center.width * 0.72);
  expect(geometry.fonts.socValue).toBeCloseTo(fontSize, 1);
}

function expectPrimaryChartHeights(geometry) {
  expect(geometry.outdoor.spark.height).toBeGreaterThanOrEqual(50);
  expect(geometry.indoor.spark.height).toBeGreaterThanOrEqual(50);
  expect(geometry.battery.spark.height).toBeGreaterThanOrEqual(50);
  expect(geometry.bitcoin.chart.height).toBeGreaterThanOrEqual(50);
}


function expectHomeCardSeparation(geometry) {
  const { outdoor, indoor, rain, battery, baro, solar, greywater, goat, powerFlow } = geometry;
  expect(powerFlow.line.width).toBeGreaterThan(0);
  expect(powerFlow.line.scrollWidth).toBeLessThanOrEqual(powerFlow.line.clientWidth);
  expect(goat.icon.right).toBeLessThanOrEqual(goat.text.left + 0.5);
  expect(outdoor.icon.right).toBeLessThanOrEqual(outdoor.temp.left + 0.5);
  expect(outdoor.temp.right).toBeLessThanOrEqual(outdoor.chips.left + 0.5);
  expect(outdoor.temp.bottom).toBeLessThanOrEqual(outdoor.sub.top + 0.5);
  expect(outdoor.chips.bottom).toBeLessThanOrEqual(outdoor.sub.top + 0.5);
  expect(outdoor.sub.right).toBeLessThanOrEqual(outdoor.hilo.left + 0.5);
  expect(outdoor.hilo.bottom).toBeLessThanOrEqual(outdoor.spark.top + 0.5);
  expect(indoor.icon.right).toBeLessThanOrEqual(indoor.temp.left + 0.5);
  expect(indoor.temp.right).toBeLessThanOrEqual(indoor.meta.left + 0.5);
  expect(indoor.humidity.bottom).toBeLessThanOrEqual(indoor.hilo.top + 0.5);
  expect(indoor.reading.bottom).toBeLessThanOrEqual(indoor.spark.top + 0.5);
  expect(indoor.meta.bottom).toBeLessThanOrEqual(indoor.spark.top + 0.5);
  for (let index = 1; index < outdoor.chipItems.length; index += 1) {
    expect(outdoor.chipItems[index - 1].bottom).toBeLessThanOrEqual(outdoor.chipItems[index].top + 0.5);
  }
  expect(rain.icon.bottom).toBeLessThanOrEqual(rain.value.top + 0.5);
  expect(rain.stat.bottom).toBeLessThanOrEqual(rain.footer.top + 0.5);
  expect(rain.layout).toEqual({
    statDisplay: 'flex',
    statAlign: 'center',
    statDirection: 'column',
    iconDisplay: 'flex',
    valueWhiteSpace: 'normal',
  });
  expect(battery.arc.right).toBeLessThanOrEqual(battery.meta.left + 0.5);
  expect(battery.icon.right).toBeLessThanOrEqual(battery.indicator.left + 0.5);
  expect(battery.status.bottom).toBeLessThanOrEqual(battery.empty.top + 0.5);
  expect(battery.empty.bottom).toBeLessThanOrEqual(battery.full.top + 0.5);
  expect(battery.top.bottom).toBeLessThanOrEqual(battery.spark.top + 0.5);
  expect(baro.icon.right).toBeLessThanOrEqual(baro.value.left + 0.5);
  expect(baro.head.bottom).toBeLessThanOrEqual(baro.spark.top + 0.5);
  expect(baro.spark.bottom).toBeLessThanOrEqual(baro.trend.top + 0.5);
  expect(solar.icon.right).toBeLessThanOrEqual(solar.main.left + 0.5);
  expect(solar.head.bottom).toBeLessThanOrEqual(solar.sub.top + 0.5);
  expect(solar.sub.bottom).toBeLessThanOrEqual(solar.current.top + 0.5);
  expect(solar.current.bottom).toBeLessThanOrEqual(solar.curtail.top + 0.5);
  expect(greywater.icon.right).toBeLessThanOrEqual(greywater.text.left + 0.5);
}

async function expectExtremaMarkerGeometry(dialog) {
  const tolerance = 1;
  const chartBox = await dialog.locator('.chart-canvas').boundingBox();
  const markerPresentationBox = async (name) => {
    const markerText = dialog.locator('text').filter({ hasText: name });
    await expect(markerText).toHaveCount(1);
    const geometry = await markerText.evaluate((text) => {
      const rectOf = (element) => {
        const rect = element.getBoundingClientRect();
        return {
          x: rect.x,
          y: rect.y,
          width: rect.width,
          height: rect.height,
        };
      };
      const textBox = rectOf(text);
      const textCenter = {
        x: textBox.x + textBox.width / 2,
        y: textBox.y + textBox.height / 2,
      };
      const symbols = [...text.closest('svg').querySelectorAll('path')]
        .map((path) => {
          const box = rectOf(path);
          const center = {
            x: box.x + box.width / 2,
            y: box.y + box.height / 2,
          };
          return {
            box,
            fill: path.getAttribute('fill'),
            centerDistance: Math.hypot(center.x - textCenter.x, center.y - textCenter.y),
            containsTextCenter: textCenter.x >= box.x
              && textCenter.x <= box.x + box.width
              && textCenter.y >= box.y
              && textCenter.y <= box.y + box.height,
          };
        })
        .filter(({ box, fill, containsTextCenter }) => (
          fill && fill !== 'none'
          && box.width > 0 && box.width <= 64
          && box.height > 0 && box.height <= 64
          && containsTextCenter
        ));
      return { textBox, symbols };
    });

    expect(geometry.symbols, `${name} marker symbol candidates`).toHaveLength(1);
    const symbol = geometry.symbols[0];
    expect(symbol.centerDistance, `${name} marker symbol distance`).toBeLessThanOrEqual(16);
    const x = Math.min(geometry.textBox.x, symbol.box.x);
    const y = Math.min(geometry.textBox.y, symbol.box.y);
    const right = Math.max(
      geometry.textBox.x + geometry.textBox.width,
      symbol.box.x + symbol.box.width,
    );
    const bottom = Math.max(
      geometry.textBox.y + geometry.textBox.height,
      symbol.box.y + symbol.box.height,
    );
    return { x, y, width: right - x, height: bottom - y };
  };
  const highBox = await markerPresentationBox('High');
  const lowBox = await markerPresentationBox('Low');

  expect(chartBox).not.toBeNull();
  expect(highBox).not.toBeNull();
  expect(lowBox).not.toBeNull();

  for (const [name, markerBox] of [['High', highBox], ['Low', lowBox]]) {
    expect(markerBox.x, `${name} complete marker left edge`)
      .toBeGreaterThanOrEqual(chartBox.x - tolerance);
    expect(markerBox.y, `${name} complete marker top edge`)
      .toBeGreaterThanOrEqual(chartBox.y - tolerance);
    expect(markerBox.x + markerBox.width, `${name} complete marker right edge`)
      .toBeLessThanOrEqual(chartBox.x + chartBox.width + tolerance);
    expect(markerBox.y + markerBox.height, `${name} complete marker bottom edge`)
      .toBeLessThanOrEqual(chartBox.y + chartBox.height + tolerance);
  }

  const overlapWidth = Math.min(
    highBox.x + highBox.width,
    lowBox.x + lowBox.width,
  ) - Math.max(highBox.x, lowBox.x);
  const overlapHeight = Math.min(
    highBox.y + highBox.height,
    lowBox.y + lowBox.height,
  ) - Math.max(highBox.y, lowBox.y);
  expect(
    overlapWidth > tolerance && overlapHeight > tolerance,
    `High/Low marker groups overlap by ${overlapWidth} x ${overlapHeight}px`,
  ).toBe(false);
}

for (const target of TARGETS) {
  test(`Home settled layout is bounded and usable at ${target.name}`, async ({ page }, testInfo) => {
    const runtime = await openHomeFixture(page, target);
    const geometry = await homeGeometry(page);

    expectBounded(geometry, target);
    expectEqualPrimaryCards(geometry);
    expectAlignedRightPairs(geometry);
    expectSocValueContained(geometry);
    expectPrimaryChartHeights(geometry);
    expectHomeCardSeparation(geometry);
    expect(geometry.visibleLabels).toBe(0);
    expect(geometry.centeredBodies).toBe(14);
    expect(geometry.headerHeight).toBe(44);
    expect(geometry.colors.outdoor).toBe('rgb(255, 255, 255)');
    expect(geometry.colors.indoor).toBe('rgb(255, 255, 255)');
    expect(geometry.fonts.outdoor).toBeCloseTo(64, 1);
    expect(geometry.fonts.indoor).toBeCloseTo(64, 1);
    expect(geometry.fonts.indoorHumidity).toBeCloseTo(16.8, 1);
    expect(geometry.fonts.indoorHilo).toBeCloseTo(16.8, 1);
    expect(geometry.fonts.rainValue).toBeCloseTo(16, 1);
    expect(geometry.fonts.rainFooter).toBeCloseTo(11.52, 1);
    expect(geometry.fonts.sunMoon).toBeGreaterThanOrEqual(13.5);
    expect(geometry.compass.width).toBeGreaterThanOrEqual(80);
    expect(geometry.compass.height).toBe(geometry.compass.width);
    expect(geometry.compass.right).toBeLessThanOrEqual(geometry.compassHost.right + 0.5);
    expect(geometry.compass.bottom).toBeLessThanOrEqual(geometry.compassHost.bottom + 0.5);
    expect(geometry.compass.bottom).toBeLessThanOrEqual(geometry.windMeta.top + 0.5);
    expect(geometry.outdoorSvg.width).toBeGreaterThanOrEqual(160);
    expect(geometry.outdoorSvg.height).toBeGreaterThanOrEqual(35);
    expect(geometry.windCardinalCount).toBe(4);
    expect(geometry.fonts.compassCardinal).toBeCloseTo(13, 1);
    expect(geometry.fonts.compassCardinalWeight).toBe('800');
    expect(geometry.outdoorSvg.right).toBeLessThanOrEqual(geometry.outdoorHost.right + 0.5);
    expect(geometry.outdoorSvg.bottom).toBeLessThanOrEqual(geometry.outdoorHost.bottom + 0.5);

    expect(geometry.outdoor.chipItems).toHaveLength(1);
    expect(geometry.windNeedleCount).toBe(1);
    expect(geometry.windHubCount).toBe(1);
    for (const cardinal of geometry.windCardinals) {
      expect(cardinal.left, cardinal.label).toBeGreaterThanOrEqual(geometry.compass.left - 0.5);
      expect(cardinal.top, cardinal.label).toBeGreaterThanOrEqual(geometry.compass.top - 0.5);
      expect(cardinal.right, cardinal.label).toBeLessThanOrEqual(geometry.compass.right + 0.5);
      expect(cardinal.bottom, cardinal.label).toBeLessThanOrEqual(geometry.compass.bottom + 0.5);
    }
    expect(geometry.windNeedle.top - geometry.northCardinal.bottom).toBeGreaterThanOrEqual(1);
    await expect(page.getByRole('group', { name: 'Power Flow', exact: true })).toBeAttached();
    await expect(page.getByRole('group', { name: 'Goat feedings: 2 feedings today', exact: true })).toBeVisible();
    await expect(page.locator('.goat-activation-icon')).toHaveCount(0);
    // This fixture has no native season Items or freshness evidence.
    await expect(page.locator('.sm-season')).toHaveText('Season unavailable');
    await expect(page.locator('.outdoor-spark svg path[stroke="#4caf50"]').first()).toBeVisible();
    await expect(page.locator('.indoor-spark svg')).toBeVisible();
    await expect(page.locator('.outdoor-hilo')).toHaveText('H 80° / L 53°');
    await expect(page.locator('.indoor-hilo')).toHaveText('H 74° / L 64°');
    expect(geometry.indoor.spark.width).toBeGreaterThan(0);

    await runtime.emitState('Goat_Plugs_Outlet2_Switch', 'OFF');
    await runtime.emitState('Goat_Plugs_Outlet2_Switch', 'ON');
    await expect(page.locator('.goat-activation-icon')).toHaveText('🐐');
    await runtime.emitState('GoatFeedingsToday', '3');
    await expect(page.getByRole('group', { name: 'Goat feedings: 3 feedings today', exact: true })).toBeVisible();

    await runtime.emitState('AmbientWeatherWS2902A_WeatherDataWs2902a_Temperature', '86');
    await expect(page.locator('.cond-icon svg')).toHaveCSS('color', 'rgb(244, 67, 54)');
    await expect(page.locator('.outdoor-spark svg path[stroke="#f44336"]').first()).toBeVisible();
    await expect(page.getByRole('group', { name: 'Indoor', exact: true })).toBeAttached();
    await expect(page.getByRole('group', { name: 'Rain', exact: true })).toBeAttached();
    await expect(page.locator('.aqi-chip')).toHaveCount(0);
    await expect(page.locator('.compass-heading')).toHaveText('N · 0°');
    await expect(page.locator('.wind-meta')).toHaveText('gust 18 · max 18 mph');
    await expect(
      page.getByRole('img', { name: 'Wind direction N, 0 degrees, speed 11 mph', exact: true })
    ).toBeVisible();
    await expect(page.getByText('AQI 501', { exact: true })).toHaveCount(0);
    await expect(page.getByText('UV 0', { exact: true })).toHaveCSS('color', 'rgb(76, 175, 80)');
    await expect(page.locator('.rain-rate-chip')).toHaveCount(0);
    await expect(page.getByRole('group', { name: /^Greywater status idle\./i })).toBeAttached();
    await expect(page.locator('.gw-icon')).toHaveCSS('color', 'rgb(139, 147, 161)');
    await expect(page.locator('.compass-needle')).toHaveAttribute('fill', '#4caf50');
    await expect(page.locator('.compass-hub')).toHaveAttribute('fill', '#4caf50');
    await expect(page.locator('.wind-gust')).toHaveCSS('color', 'rgb(255, 152, 0)');
    await expect(page.locator('.wind-max')).toHaveCSS('color', 'rgb(255, 152, 0)');
    await expect(page.locator('.battery-arc .arc-value')).toHaveText('62%');
    await expect(page.locator('.batt-icon')).toHaveCSS('color', 'rgb(34, 197, 94)');
    await expect(page.locator('.batt-indicator')).toHaveCSS('color', 'rgb(34, 197, 94)');
    await expect(page.locator('.batt-runtime-empty')).toHaveText('Empty 10 h 40 m');
    await expect(page.locator('.batt-runtime-full')).toHaveText('Full 17 h 20 m');
    await runtime.emitState('BMS_SOC', '100');
    await expect(page.locator('.battery-arc .arc-value')).toHaveText('62%');
    for (const [soc, label] of [[99.5, '99.5%'], [99.99, '<100%']]) {
      await runtime.emitState('BMS_SOC_Evidence_JSON', socReceipt(runtime.now(), soc));
      await expect(page.locator('.battery-arc .arc-value')).toHaveText(label);
      expectSocValueContained(await homeGeometry(page), 16);
    }
    await runtime.emitState('BMS_SOC_Evidence_JSON', socReceipt(runtime.now(), 100));
    await expect(page.locator('.battery-arc .arc-value')).toHaveText('100%');
    await runtime.emitState('Schneider_ChargerStatus_LastUpdate', new Date(runtime.now()).toISOString());
    await runtime.emitState('ChargerStatus', 'Charge Fault');
    const stage = page.locator('.batt-indicator .charger-stage');
    await expect(stage).toHaveText('Charge Fault');
    await expect(stage).toHaveCSS('color', 'rgb(239, 68, 68)');
    await expect(page.locator('.batt-indicator')).toHaveCSS('color', 'rgb(34, 197, 94)');
    await runtime.emitState('ChargerStatus', 'Float');
    await expect(stage).toHaveCSS('color', 'rgb(199, 207, 217)');
    const maximumSocGeometry = await homeGeometry(page);
    expectSocValueContained(maximumSocGeometry, 18.4);
    await expect(page.locator('.rain-cell .state-icon')).toHaveCSS('color', 'rgb(59, 130, 246)');
    await expect(page.locator('.rain-cell .value')).toHaveText('9.99″ / 17,427 gal');
    await expect(page.locator('.rain-cell .footer')).toHaveText('Week 1.72″ / 3,000 gal');
    await expect(page.locator('.baro-status-icon')).toHaveCSS('color', 'rgb(139, 147, 161)');
    await expect(page.locator('.baro-trend')).toHaveCSS('color', 'rgb(139, 147, 161)');
    await expect(page.locator('.solar-icon')).toHaveCSS('color', 'rgb(255, 193, 7)');
    await expectSolarReading(page, '410 W now', 'rgb(255, 193, 7)', 'net −166 W');
    await expect(page.locator('.curtail-lamp')).toHaveCSS('color', 'rgb(139, 147, 161)');
    const liveConditionMarkup = await page.locator('.cond-icon').innerHTML();
    expect(liveConditionMarkup).not.toBe('');
    await expect(page.locator('.btc-icon svg')).toBeVisible();
    await expect(page.locator('.btc-icon')).toHaveCSS('color', 'rgb(239, 68, 68)');
    await expect(page.locator('.btc-pct')).toHaveCSS('color', 'rgb(239, 68, 68)');
    await expect(page.locator('.btc-candles svg')).toBeVisible();
    const btcCandleFills = await page.locator('.btc-candles svg path').evaluateAll((paths) => (
      paths.map((path) => path.getAttribute('fill')).filter(Boolean)
    ));
    expect(btcCandleFills).toContain('#22c55e');
    expect(btcCandleFills).toContain('#ef4444');
    expect(btcCandleFills).toContain('#f7931a');
    const bitcoinLayout = await page.locator('.bitcoin-body').evaluate((body) => {
      const box = (element) => {
        const rect = element.getBoundingClientRect();
        return {
          left: rect.left,
          top: rect.top,
          right: rect.right,
          bottom: rect.bottom,
          width: rect.width,
          height: rect.height,
        };
      };
      return {
        price: box(body.querySelector('.btc-price')),
        change: box(body.querySelector('.btc-pct')),
        candles: box(body.querySelector('.btc-candles')),
      };
    });
    expect(bitcoinLayout.candles.width).toBeGreaterThan(0);
    expect(bitcoinLayout.candles.height).toBeGreaterThan(0);
    expect(bitcoinLayout.candles.top).toBeGreaterThanOrEqual(
      Math.max(bitcoinLayout.price.bottom, bitcoinLayout.change.bottom) - 0.5,
    );

    const bitcoinHistoryRequests = () => runtime.historyRequests.filter(
      ({ name }) => name === 'BTC_USD_Price',
    );
    await expect.poll(() => bitcoinHistoryRequests().length).toBeGreaterThan(0);
    const bitcoin = page.getByRole('button', { name: 'Open Bitcoin history chart' });
    await bitcoin.focus();
    await bitcoin.press('Enter');
    const bitcoinDialog = page.getByRole('dialog', { name: 'Bitcoin (USD)' });
    await expect(bitcoinDialog.getByRole('heading', { name: 'Bitcoin (USD)' })).toBeVisible();
    await expect(bitcoinDialog.locator('.chart-canvas svg')).toBeVisible();
    await expect(bitcoinDialog).toContainText(/Latest candle: open \$/);
    const description = bitcoinDialog.locator('#history-chart-modal-description');
    await expect(description).toContainText(/24h selected\. History loaded\. Latest candle: open \x24/);
    const initialDescription = await description.textContent();
    const initialOhlc = initialDescription?.match(/Latest candle: .*/)?.[0];
    expect(initialOhlc).toBeTruthy();
    const initialModalRequest = bitcoinHistoryRequests().at(-1);
    expect(initialModalRequest).toBeTruthy();
    const requestCountBeforeFourHours = bitcoinHistoryRequests().length;
    await bitcoinDialog.getByRole('button', { name: '4h', exact: true }).click();
    await expect(bitcoinDialog.getByRole('button', { name: '4h', exact: true })).toHaveAttribute('aria-pressed', 'true');
    await expect.poll(() => bitcoinHistoryRequests().length).toBe(requestCountBeforeFourHours + 1);
    const fourHourRequest = bitcoinHistoryRequests().at(-1);
    expect(fourHourRequest).toBeTruthy();
    const { startMs: initialStartMs, endMs: initialEndMs } = initialModalRequest;
    const { startMs: fourHourStartMs, endMs: fourHourEndMs } = fourHourRequest;
    expect(initialEndMs - initialStartMs).toBe(24 * 60 * 60 * 1_000);
    expect(fourHourEndMs - fourHourStartMs).toBe(4 * 60 * 60 * 1_000);
    expect(fourHourStartMs).toBeGreaterThan(initialStartMs);
    expect(fourHourEndMs).toBeGreaterThanOrEqual(initialEndMs);
    await expect(bitcoinDialog.locator('.chart-canvas svg')).toBeVisible();
    await expect(description).toContainText(/4h selected\. History loaded\. Latest candle: open \x24/);
    const fourHourOhlc = (await description.textContent())?.match(/Latest candle: .*/)?.[0];
    expect(fourHourOhlc).toBeTruthy();
    expect(fourHourOhlc).not.toBe(initialOhlc);
    await page.getByRole('button', { name: 'Close chart' }).click();
    await expect(bitcoin).toBeFocused();
    await bitcoin.click();
    await expect(page.getByRole('dialog').getByRole('heading', { name: 'Bitcoin (USD)' })).toBeVisible();
    await page.getByRole('button', { name: 'Close chart' }).click();

    await page.getByRole('button', { name: 'Open Outdoor temperature chart' }).click();
    let dialog = page.getByRole('dialog', { name: 'Outdoor Temp' });
    await expect(dialog.locator('svg')).toBeVisible();
    await expect(dialog.locator('text').filter({ hasText: 'High' })).toHaveCount(1);
    await expect(dialog.locator('text').filter({ hasText: 'Low' })).toHaveCount(1);
    await expectExtremaMarkerGeometry(dialog);
    await page.screenshot({ path: testInfo.outputPath('outdoor-extrema.png') });
    await page.getByRole('button', { name: 'Close chart' }).click();

    await page.getByRole('button', { name: /Open Battery chart/ }).click();
    dialog = page.getByRole('dialog', { name: 'Battery SoC' });
    await expect(dialog.locator('svg')).toBeVisible();
    await expect(dialog.locator('text').filter({ hasText: 'High' })).toHaveCount(1);
    await expect(dialog.locator('text').filter({ hasText: 'Low' })).toHaveCount(1);
    await expectExtremaMarkerGeometry(dialog);
    await page.screenshot({ path: testInfo.outputPath('battery-extrema.png') });
    await page.getByRole('button', { name: 'Close chart' }).click();

    expect(runtime.pageErrors).toEqual([]);
    expect(runtime.unexpectedExternalRequests).toEqual([]);
    await page.screenshot({ path: testInfo.outputPath('home-settled.png') });
    const sublabel = page.locator('.battery-arc .arc-sublabel');
    await expect(sublabel).toHaveText('2.9 A');
    await runtime.emitState('BMS_Runtime_Input_Evidence_JSON', currentReading(runtime.now() - 90000, 2));
    await expect(sublabel).toHaveText('—');
    await runtime.emitState('DCData_Current', '8.3');
    await expect(sublabel).toHaveText('—');
    await expect(page.locator('.batt-indicator')).toContainText('▲');
    await runtime.emitState('BMS_Runtime_Input_Evidence_JSON', currentReading(runtime.now(), 3));
    await expect(sublabel).toHaveText('2.9 A');
    await runtime.emitState('SkyConditionIcon', 'UNDEF');
    await page.locator('.home-grid').waitFor();
    await expect(page.locator('.cond-icon svg')).toBeVisible();
    const fallbackConditionMarkup = await page.locator('.cond-icon').innerHTML();
    expect(fallbackConditionMarkup).not.toBe(liveConditionMarkup);
    expect(runtime.pageErrors).toEqual([]);
    expect(runtime.unexpectedExternalRequests).toEqual([]);
  });

  test(`Home contains long, unavailable, and stale states at ${target.name}`, async ({ page }, testInfo) => {
    const runtime = await openHomeFixture(page, target, {
      staleSeconds: 0.02, pvWatts: 650, batteryWatts: null,
      states: {
        AmbientWeatherWS2902A_RainFallDay: 'UNDEF',
        AmbientWeatherWS2902A_RainFallHourlyRate: '0.126',
        AmbientWeatherWS2902A_RainFallWeek: 'NULL',
        AmbientWeatherWS2902A_UVIndex: 'UNDEF',
        AmbientWeatherWS2902A_PressureTrend: 'falling',
        AmbientWeatherWS2902A_WindDirection: 'UNDEF',
        BatteryChargingStatus: 'NULL',
        BatteryIcon: 'NULL',
        BMS_SOC: 'UNDEF',
        BMS_SOC_Evidence_JSON: 'UNDEF',
        BMS_TimeToDischarge_Smoothed: 'UNDEF',
        BMS_TimeToFull_Smoothed: 'UNDEF',
        BTC_Price_24h_PercentChange: 'NULL',
        Current_US_AQI: 'NULL',
        DCData_Current: 'UNDEF',
        DCData_Native_Power: 'UNDEF',
        MPPT60_PV_Power: '80',
        Predicted_Curtailment_Hours: '2',
        SkyConditionIcon: 'UNDEF',
        SouthOutlet_Outlet2_Switch: 'NULL',
        Moon_MoonPhaseName: 'Waxing gibbous approaching the full moon',
        Thermal_Advisory: 'close_up_tomorrow|Close every south opening before tomorrow morning to retain thermal mass',
        Forecast_Prediction_Receipt_JSON: datedPredictionReceipt(Date.now(),
          'close_up_tomorrow|Close every south opening before tomorrow morning to retain thermal mass'),
      },
    });

    await expect(page.getByRole('img', { name: 'openHAB connection: stale' })).toBeVisible();
    await expect(page.locator('[data-header-alert-winner]')).toHaveCount(0);
    await expect(page.getByRole('group', { name: 'Power Flow', exact: true })).toBeAttached();
    await expect(page.getByRole('group', { name: 'Advisory', exact: true })).toHaveCount(0);
    await expect(page.locator('.btc-icon')).toHaveCSS('color', 'rgb(247, 147, 26)');
    await expect(page.locator('.btc-pct')).toHaveCSS('color', 'rgb(247, 147, 26)');
    await expect(
      page.getByRole('img', { name: 'Wind direction unavailable, speed 11 mph', exact: true })
    ).toBeVisible();
    await expect(page.locator('.compass-heading')).toHaveText('DIR —');
    await expect(page.locator('.wind-meta')).toHaveText('gust 18 · max 18 mph');
    await expect(page.getByRole('group', { name: /^Greywater status unavailable\./i })).toBeAttached();
    await expect(page.locator('.gw-icon')).toHaveCSS('color', 'rgb(139, 147, 161)');
    await expect(page.getByText('UV —', { exact: true })).toHaveCSS('color', 'rgb(139, 147, 161)');
    await expect(page.locator('.rain-rate-chip')).toHaveText('RAIN 0.13 in/h');
    await expect(page.locator('.rain-rate-chip')).toHaveCSS('color', 'rgb(59, 130, 246)');
    await expect(page.locator('.rain-rate-chip')).toHaveCSS('border-top-color', 'rgb(59, 130, 246)');
    await expect(page.locator('.cond-icon svg')).toBeVisible();
    await expect(page.locator('.compass-needle')).toHaveCount(0);
    await expect(page.locator('.compass-hub')).toHaveCount(0);
    await expect(page.locator('.battery-arc .arc-value')).toHaveText('—');
    await expect(page.locator('.battery-arc [data-arc-value]')).toHaveCount(0);
    await expect(page.locator('.batt-indicator')).toHaveText('— unavailable');
    await expect(page.locator('.batt-indicator')).toHaveCSS('color', 'rgb(139, 147, 161)');
    await expect(page.locator('.batt-icon')).toHaveCSS('color', 'rgb(107, 114, 128)');
    await expect(page.locator('.batt-icon')).not.toHaveClass(/charging/);
    await expect(page.locator('.batt-runtime-empty')).toHaveText('Empty —');
    await expect(page.locator('.batt-runtime-full')).toHaveText('Full —');
    await expect(page.locator('.rain-cell .value')).toHaveText('—');
    await expect(page.locator('.rain-cell .footer')).toHaveText('Week —');
    await expect(page.locator('.rain-cell .state-icon')).toHaveCSS('color', 'rgb(139, 147, 161)');
    await expect(page.locator('.baro-status-icon')).toHaveCSS('color', 'rgb(255, 87, 34)');
    await expect(page.locator('.baro-trend')).toHaveCSS('color', 'rgb(255, 87, 34)');
    await expect(page.locator('.solar-icon')).toHaveCSS('color', 'rgb(255, 152, 0)');
    await expectSolarReading(page, '650 W now', 'rgb(255, 152, 0)', 'net +74 W');
    // A retained legacy prediction must not color a missing current forecast.
    await expect(page.locator('.curtail-lamp')).toContainText('curtail — · 24h');
    await expect(page.locator('.curtail-lamp')).toHaveCSS('color', 'rgb(139, 147, 161)');
    await expect(page.locator('.sm-moon')).toHaveAttribute(
      'title',
      'Waxing Gibbous Approaching The Full Moon'
    );
    await expect(page.locator('.sm-moon')).toHaveCSS('text-overflow', 'ellipsis');
    const geometry = await homeGeometry(page);
    expectBounded(geometry, target);
    expectEqualPrimaryCards(geometry);
    expectAlignedRightPairs(geometry);
    expectSocValueContained(geometry);
    expectPrimaryChartHeights(geometry);
    expectHomeCardSeparation(geometry);
    expect(geometry.centeredBodies).toBe(14);
    expect(geometry.outdoor.chipItems).toHaveLength(2);
    expect(geometry.windNeedleCount).toBe(0);
    expect(geometry.windHubCount).toBe(0);
    expect(geometry.fonts.outdoor).toBeCloseTo(64, 1);
    expect(geometry.fonts.indoor).toBeCloseTo(64, 1);
    expect(geometry.windCardinalCount).toBe(4);
    expect(geometry.fonts.compassCardinal).toBeCloseTo(13, 1);
    expect(geometry.fonts.compassCardinalWeight).toBe('800');
    expect(geometry.headerHeight).toBe(44);
    expect(runtime.pageErrors).toEqual([]);
    expect(runtime.unexpectedExternalRequests).toEqual([]);
    await page.screenshot({ path: testInfo.outputPath('home-long-unavailable-stale.png') });
    await expectExpiredSolar(page, runtime);
  });
}

test('upstream freshness reaches the tablet header without value changes', async ({ page }, testInfo) => {
  const origin = Date.parse('2026-12-06T14:00:00Z');
  const projectAlerts = createTelemetryAlertPresentation();
  let items = { ...BASE_STATES, BMS_SOC_Evidence_JSON: socReceipt(origin - 1000) };
  let prior = null;
  const prepare = nowMs => {
    const battery = prepareBatteryCard(items, nowMs, prior);
    prior = battery.retained;
    const evidence = Object.fromEntries([OUTDOOR, INDOOR].map(name =>
      [name, { state: items[name], lastKnown: nowMs - 1000, available: true }]));
    const alerts = projectAlerts({ states: items, evidence, acquisition: { BMS_SOC_Evidence_JSON: nowMs } }, { nowMs });
    return { 'home-metrics': { battery: battery.data }, 'telemetry-alerts': alerts.data };
  };
  async function publish(nowMs, changes = {}) {
    items = { ...items, ...changes };
    for (const [scope, data] of Object.entries(prepare(nowMs))) await publishPreparedScope(page, scope, data);
  }
  await openPreparedHome(page, prepare(origin));
  const winner = page.locator('[data-header-alert-winner]');
  const value = page.locator('.battery-arc .arc-value');
  const held = page.locator('.batt-held');
  await expect(value).toHaveText('62%');
  await expect(winner).toHaveCount(0);

  const expired = origin + 16 * 60000;
  await publish(expired, { BMS_SOC: '62' });
  await expect(value).toHaveText('62%');
  await expect(held).toHaveText('Last known · stale');
  await expect(winner).toHaveCount(0);
  await page.goto(baseURL + '#/energy');
  await expect(winner).toContainText('Battery SoC freshness unavailable');
  await publish(expired + 1000, { BMS_SOC_Evidence_JSON: socReceipt(expired) });
  await expect(winner).toHaveCount(0);
  await page.goto(baseURL + '#/home');
  await expect(value).toHaveText('62%');
  await expect(held).toHaveCount(0);
  await page.goto(baseURL + '#/energy');

  await publish(expired + 2000, { BMS_SOC_Evidence_JSON: 'UNDEF' });
  await expect(winner).toContainText('Battery SoC freshness unavailable');
  await publish(expired + 3000, { BMS_Comms_Status: 'FAULT' });
  await expect(winner).toContainText('BMS communication fault');
  await publish(expired + 4000, { BMS_Comms_Status: 'NULL' });
  await expect(winner).toContainText('freshness unavailable');

  expect(await page.locator('header.header').evaluate(element => element.offsetHeight)).toBe(44);
  await page.screenshot({ path: testInfo.outputPath('upstream-freshness-1340x800.png') });
});

test('Home loads prepared history and measured daily extrema after startup', async ({ page }) => {
  const initialAt = '2026-09-10T08:00:00-06:00';
  const now = Date.parse(initialAt);
  let release;
  const pending = new Promise(resolve => { release = resolve; });
  const runtime = await openPreparedHomeHistory(page, initialAt, async ({ name, startMs, endMs }) => {
    await pending;
    const values = name === OUTDOOR ? [53, 80] : name === INDOOR ? [64, 74] : [29.9, 30.1];
    return values.map((value, i) => ({
      time: startMs + (endMs - startMs) * i / values.length, state: String(value),
    }));
  }, { target: TARGETS[1] });
  try {
    await expect(page.locator('.outdoor-hilo')).toHaveText('H — / L —');
    release();
    await runtime.initial;
    await runtime.publish();
    await expect(page.locator('.outdoor-hilo')).toHaveText('H 80° / L 53°');
    const battery = prepareBatteryCard({ ...BASE_STATES, BMS_SOC_Evidence_JSON: socReceipt(now - 1000) },
      now, null, [{ time: now - 3600000, state: 60 }, { time: now - 1800000, state: 61 }]).data;
    await runtime.publish({ battery });
    for (const selector of ['.outdoor-spark', '.indoor-spark', '.battery-spark', '.baro-spark']) {
      await expect.poll(() => page.evaluate(async selector => {
        const { getEcharts } = await import('/src/lib/charts/loadEcharts.js');
        return (await getEcharts()).getInstanceByDom(document.querySelector(selector + ' .sparkline'))?.getOption()?.series?.[0]?.data?.length ?? 0;
      }, selector)).toBeGreaterThan(1);
    }
  } finally { release(); runtime.close(); }
});

test('Energy charts recover from a transient history failure without a reload', async ({ page }) => {
  const nowMs = Date.parse('2026-12-06T14:00:00Z');
  await page.clock.install({ time: new Date(nowMs) });
  await installPreparedStream(page, {});
  const requests = new Map();
  await page.route('**/api/charts/v1/inline?*', route => {
    const params = new URL(route.request().url()).searchParams;
    const chart = params.get('chart');
    const hours = Number(params.get('hours'));
    const width = Number(params.get('width'));
    const count = (requests.get(chart) ?? 0) + 1;
    requests.set(chart, count);
    if (count === 1) return route.fulfill({ status: 503, json: { status: 'unavailable' } });
    const name = chart === 'energy-battery' ? 'BMS_SOC' : 'MPPT60_PV_Power';
    const data = prepareHistoryChart({ nowMs, widthPx: width, series: [{ name }],
      pointsPerSeries: [[{ time: nowMs - 3600000, state: 50 }, { time: nowMs, state: 53 }]] });
    return route.fulfill({
      headers: { 'X-Earthship-Chart-Lease-Ms': '30000' },
      json: { schema: 'earthship-inline-history/v1', chart, hours, width,
        displayId: 'a'.repeat(64), data: { ...data, state: 'ready' } },
    });
  });
  await page.goto(baseURL + '#/energy', { waitUntil: 'domcontentloaded' });
  for (const container of ['.hero-chart', '.pv-chart']) {
    await expect(page.locator(container + ' .hc-error')).toBeVisible();
  }
  await page.clock.fastForward(5100);
  for (const container of ['.hero-chart', '.pv-chart']) {
    await expect(page.locator(container + ' .hc-canvas svg')).toBeVisible();
  }
  expect(Object.fromEntries(requests)).toEqual({ 'energy-battery': 2, 'energy-solar': 2 });
});

for (const target of TARGETS) {
  test(`Home retains a coherent temperature pair through reconnect and recovery at ${target.name}`, async ({ page }) => {
    const origin = Date.parse('2026-12-06T14:00:00Z');
    function station(outdoor, nowMs, recordedAt = nowMs) {
      const recorded = new Date(recordedAt).toISOString();
      const validUntil = new Date(recordedAt + 90_000).toISOString();
      const fields = {
        [OUTDOOR]: { role: 'outdoor', status: 'fresh', value: outdoor, receivedAt: recorded, validUntil },
        [INDOOR]: { role: 'indoor', status: 'fresh', value: 70.2, receivedAt: recorded, validUntil },
      };
      return stationStatusPresentation(JSON.stringify({
        schema: 'earthship-station-ingestion/v2', generatedAt: recorded,
        sensors: { outdoor: { status: 'fresh' }, indoor: { status: 'fresh' } }, fields,
        flat: { [OUTDOOR]: outdoor, [INDOOR]: 70.2 },
      }), { nowMs }).data;
    }
    await openPreparedHome(page, { 'station-status': station(73.4, origin) }, target);
    const outside = page.locator('.outdoor-main .big-temp');
    const inside = page.locator('.indoor-temp');
    await expect(outside).toHaveText('73°');
    await expect(inside).toHaveText('70°');
    await publishPreparedScope(page, 'station-status', station(70, origin + 1000));
    await expect(outside).toHaveText('70°');

    const setHidden = hidden => page.evaluate(value => {
      Object.defineProperty(document, 'hidden', { configurable: true, value });
      document.dispatchEvent(new Event('visibilitychange'));
    }, hidden);
    await setHidden(true);
    await setHidden(false);
    await expect(outside).toHaveText('70°');
    await page.evaluate(data => window.replayFixturePresentation('station-status', data, 1),
      station(40, origin + 1000));
    await expect(outside).toHaveText('70°');
    await expect(inside).toHaveText('70°');

    await publishPreparedScope(page, 'station-status', station(71, origin + 91_000, origin));
    await expect(outside).toHaveText('—');
    await publishPreparedScope(page, 'station-status', station(71, origin + 92_000));
    await expect(outside).toHaveText('71°');
    await expect(inside).toHaveText('70°');
  });
}

// Keep the change-only numeric Items deliberately different. They cannot
// establish a new sample or renew either native receipt at expiry.
function powerSample(terminal, watts, observedAt, sequence = 1, batteryWatts = null) {
  const solar = terminal === 'pv.input_power_w';
  return JSON.stringify({
    version: 1, streamEpoch: '123e4567-e89b-42d3-a456-426614174000',
    sequence, recordedAt: observedAt,
    ...(solar ? {} : { basis: 'inverter_output' }),
    fields: {
      [terminal]: {
        status: 'valid', reason: 'ok', observedAt, watts,
        validUntil: observedAt + (solar ? 120000 : 30000),
      },
      ...(batteryWatts === null ? {} : {
        'battery.dc_power_w': {
          status: 'valid', reason: 'ok', observedAt, watts: batteryWatts,
          validUntil: observedAt + 120000,
        },
      }),
    },
  });
}

function homeReadings(now, pvWatts, batteryWatts, overrides) {
  return {
    ...BASE_STATES,
    BMS_SOC_Evidence_JSON: socReceipt(now - 1000),
    BMS_Runtime_Input_Evidence_JSON: batteryWatts === null ? 'UNDEF' : currentReading(now - 2000),
    Power_Evidence_JSON: powerSample('pv.input_power_w', pvWatts, now - 2000, 1, batteryWatts),
    Inverter_AC_Evidence_JSON: powerSample('inverter.ac_output_w', 576, now - 1000),
    ...overrides,
  };
}

async function expectSolarReading(page, display, color, net) {
  await expect(page.locator('.solar-current')).toHaveCSS('color', color);
  await expect(page.locator('.solar-current')).toHaveText(display);
  await expect(page.locator('.pf-load')).toContainText('576 W');
  await expect(page.locator('.pf-net')).toHaveText(net);
}

async function expectExpiredSolar(page, runtime) {
  // The server receives an old original while the legacy Item and AC remain available.
  const expired = powerSample('pv.input_power_w', 650, runtime.now() - 120000, 2);
  await runtime.emitState('Power_Evidence_JSON', expired);
  await expectSolarReading(page, '— now', 'rgb(139, 147, 161)', 'net —');
  await expect(page.locator('.solar-icon')).toHaveCSS('color', 'rgb(139, 147, 161)');
  await runtime.emitState('MPPT60_PV_Power', '650');
  await expect(page.locator('.solar-current')).toHaveText('— now');
  await expect(page.locator('.pf-net')).toHaveText('net —');
}

function currentReading(observedAt, sequence = 1) {
  return JSON.stringify({
    version: 1, basis: 'native_runtime_inputs_v1',
    streamEpoch: '44620ce4-b8ca-40c0-90ad-3042b9b631f2', sequence, recordedAt: observedAt,
    fields: { 'battery.dc_current_ca': {
      status: 'valid', reason: 'ok', observedAt, value: 289, validUntil: observedAt + 90000,
    } },
  });
}
