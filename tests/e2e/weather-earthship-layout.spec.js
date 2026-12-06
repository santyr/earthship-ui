import { expect, test } from './fixture-test.js';
import { createServer } from './fixture-server.js';
import { readFileSync } from 'node:fs';
import { installPreparedStream, publishPreparedScope } from './prepared-stream-fixture.js';
import { modalChartDefinition, prepareModalHistory } from '../../src/server/presentation/modalHistory.js';
import { stationStatusPresentation } from '../../src/server/presentation/stationStatus.js';

import { prepareForecastWithDetails } from '../../src/server/presentation/forecastDetails.js';
import { createOutdoorExtremaProducer, OUTDOOR_TEMPERATURE_ITEM } from '../../src/server/presentation/outdoorExtrema.js';
import { createHistoryReader } from '../../src/server/presentation/historyReader.js';
import { createPresentationSnapshots } from '../../src/server/presentation/snapshots.js';
import { prepareHomeLive } from '../../src/server/presentation/homeLive.js';
import { prepareThermalModel } from '../../src/server/presentation/thermalModel.js';
import { createLastWeatherForecast } from '../../src/server/presentation/lastWeatherForecast.js';
import { prepareProfiledEnergy } from '../../src/server/presentation/profiledEnergy.js';


const validShadow = JSON.parse(readFileSync(new URL('../fixtures/thermal-shadow-v1-available.json', import.meta.url), 'utf8'));

const TARGETS = [
  { name: 'm9-1340x800', width: 1340, height: 800 },
  { name: 'laptop-1280x720', width: 1280, height: 720 },
];

const HOUR_MS = 60 * 60_000;

function thermalShadowFixture(nowMs = Date.now()) {
  const payload = structuredClone(validShadow);
  const generatedAtMs = Math.floor(nowMs / HOUR_MS) * HOUR_MS;
  payload.generatedAt = new Date(generatedAtMs).toISOString();
  payload.model.createdAt = new Date(generatedAtMs - HOUR_MS).toISOString();
  payload.model.trainedThrough = new Date(generatedAtMs - 2 * HOUR_MS).toISOString();
  payload.forecast.hallwayLowAt = new Date(generatedAtMs).toISOString();
  payload.forecast.hallwayHighAt = new Date(generatedAtMs + HOUR_MS).toISOString();
  payload.forecast.trajectory[0].at = new Date(generatedAtMs).toISOString();
  payload.forecast.trajectory[1].at = new Date(generatedAtMs + HOUR_MS).toISOString();
  payload.forecast.observed[0].at = new Date(generatedAtMs - 5 * 60_000).toISOString();
  payload.schedule.baseline = {
    ventOpenAt: new Date(generatedAtMs + 8 * HOUR_MS).toISOString(),
    ventCloseAt: new Date(generatedAtMs + 16 * HOUR_MS).toISOString(),
  };
  payload.schedule.candidate = {
    ventOpenAt: new Date(generatedAtMs + 9 * HOUR_MS).toISOString(),
    ventCloseAt: new Date(generatedAtMs + 15 * HOUR_MS).toISOString(),
  };
  payload.schedule.effect = { morningMassDeltaF: -1.2, hallwayPeakDeltaF: -0.8 };
  payload.reasons = ['candidate evaluated against the learned baseline'];
  return payload;
}

const ITEMS = [
  { name: 'Current_US_AQI', state: 'NULL', type: 'Number' },
  { name: 'Forecast_AQI', state: 'REFRESH', type: 'String' },
  {
    name: 'Forecast_Hourly_JSON',
    state: JSON.stringify(Array.from({ length: 14 }, (_, index) => ({
      h: `${index + 8}:00`,
      t: 62 + index,
      p: index * 3,
      r: index * 20,
      w: 1,
    }))),
    type: 'String',
  },
  {
    name: 'Forecast_Daily_JSON',
    state: JSON.stringify(Array.from({ length: 7 }, (_, index) => ({
      d: index === 0 ? 'Today' : `Day ${index + 1}`,
      hi: 72 + index,
      lo: 42 + index,
      p: index * 8,
      pv: 4.5 + index,
      w: 1,
    }))),
    type: 'String',
  },
  { name: 'SkyConditionIcon', state: 'sunny', type: 'String' },
  { name: 'AmbientWeatherWS2902A_WeatherDataWs2902a_Temperature', state: '68.2', type: 'Number' },
  { name: 'AmbientWeatherWS2902A_ApparentTemperature', state: '67.1', type: 'Number' },
  { name: 'OutdoorTemp_24h_High', state: '74', type: 'Number' },
  { name: 'OutdoorTemp_24h_Low', state: '41', type: 'Number' },
  { name: 'AmbientWeatherWS2902A_WeatherDataWs2902a_RelativeHumidity', state: '31', type: 'Number' },
  { name: 'AmbientWeatherWS2902A_WindSpeed', state: '12', type: 'Number' },
  { name: 'AmbientWeatherWS2902A_WindGust', state: '27', type: 'Number' },
  { name: 'AmbientWeatherWS2902A_RainFallDay', state: '0.12', type: 'Number' },
  { name: 'AmbientWeatherWS2902A_RainFallEvent', state: '0.18', type: 'Number' },
  { name: 'AmbientWeatherWS2902A_RainFallWeek', state: '1.72', type: 'Number' },
  { name: 'AmbientWeatherWS2902A_RainFallMonth', state: '3.41', type: 'Number' },
  { name: 'AmbientWeatherWS2902A_WeatherDataWs2902a_PressureRelative', state: '30.12', type: 'Number' },
  { name: 'AmbientWeatherWS2902A_PressureTrend', state: 'Steady', type: 'String' },
  { name: 'Shelly_HT1_Indoor_Temperature', state: '71.5', type: 'Number' },
  { name: 'AmbientWeatherWS2902A_IndoorSensor_Temperature', state: '69.1', type: 'Number' },
  { name: 'AmbientWeatherWS2902A_WH31E_193_Temperature', state: '66.8', type: 'Number' },
  { name: 'Shelly_HT1_Atmospheric_Humidity', state: '28', type: 'Number' },
  { name: 'AmbientWeatherWS2902A_IndoorSensor_RelativeHumidity', state: '33', type: 'Number' },
  { name: 'AmbientWeatherWS2902A_WH31E_193_RelativeHumidity', state: '38', type: 'Number' },
  { name: 'IndoorTemp_24h_High', state: '71', type: 'Number' },
  { name: 'IndoorTemp_24h_Low', state: '68', type: 'Number' },
  { name: 'Thermal_Advisory', state: 'vent|Open south windows before the afternoon peak', type: 'String' },
  { name: 'Forecast_Tomorrow_High', state: '76', type: 'Number' },
  { name: 'Forecast_Tomorrow_Low', state: '45', type: 'Number' },
  { name: 'SouthOutlet_Outlet2_Switch', state: 'OFF', type: 'Switch' },
  { name: 'East_Bed_Socket_Outlet_2_Power', state: 'OFF', type: 'Switch' },
  {
    name: 'SouthOutlet_AutoStatus',
    state: 'reason=soil moisture recovery cycle delayed,fallbackInMin=127',
    type: 'String',
  },
  { name: 'SouthOutlet_LastAutoRun', state: '2026-07-18T12:00:00Z', type: 'DateTime' },
];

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

async function openFixture(page, route, target) {
  await page.setViewportSize({ width: target.width, height: target.height });
  await page.goto(`${baseURL}#/${route}`, { waitUntil: 'domcontentloaded' });
  await page.locator(`.${route}-grid`).waitFor();
}

test('station v2 pressure shows absolute identity and withholds a cold steady trend', async ({page}) => {
  const now=Date.now(), name='WeatherStation_PressureAbsoluteV2';
  const report={schema:'earthship-station-ingestion/v2',generatedAt:new Date(now).toISOString(),
    flat:{[name]:23.89,WeatherStation_PressureTrendV2:'steady'},
    fields:{[name]:{value:23.89,receivedAt:new Date(now).toISOString(),validUntil:new Date(now+120000).toISOString(),role:'indoor',status:'fresh'}},
    pressure:{identity:'station_absolute',method:'three_hour_boundary_bracket_change_0.01inHg/v1',supportSeconds:720},
    rain:{schema:'earthship-station-rain-products/v2',status:'fresh',products:{}}};
  const { data } = stationStatusPresentation(JSON.stringify(report), { nowMs: now });
  await installPreparedStream(page, { 'station-status': data });
  await openFixture(page, 'weather', TARGETS[0]);
  await expect(page.locator('.pressure-cell')).toContainText('23.89');
  await expect(page.locator('.pressure-cell')).toContainText('Station pressure');
  await expect(page.locator('.pressure-cell')).toContainText('3h trend unavailable');
  await expect(page.locator('.pressure-cell')).not.toContainText('steady');
  await expect(page.locator('.rain-cell')).not.toContainText('0.12');
  await expect(page.locator('.current-cell .cur-temp')).not.toContainText('68');
  await page.goto(`${baseURL}#/home`,{waitUntil:'domcontentloaded'});
  await expect(page.locator('.baro-cell')).toContainText('23.89');
  await expect(page.locator('.baro-cell')).toContainText('3h trend unavailable');
  const expired = stationStatusPresentation(JSON.stringify(report), { nowMs: now + 120001 });
  await publishPreparedScope(page, 'station-status', expired.data);
  await expect(page.locator('.baro-cell')).not.toContainText('23.89');
  await expect(page.locator('.baro-cell')).not.toContainText('30.12');
});

for (const target of TARGETS) {
  for (const mode of ['legacy', 'v2', 'malformed-v2', 'stale-v2']) {
    test(`pressure product identity ${mode} opens matching Weather and Home charts at ${target.name}`, async ({ page }) => {
      const now = Date.now();
      await page.clock.install({ time: new Date(now) });
      const legacy = mode === 'legacy';
      const item = legacy ? 'AmbientWeatherWS2902A_WeatherDataWs2902a_PressureRelative' : 'WeatherStation_PressureAbsoluteV2';
      const title = legacy ? 'Relative pressure (legacy)' : 'Station pressure (absolute)';
      const label = legacy ? 'Relative pressure' : 'Station pressure';
      const report = { schema: 'earthship-station-ingestion/v2',
        generatedAt: new Date(now - (mode === 'stale-v2' ? 91000 : 0)).toISOString(),
        flat: { WeatherStation_PressureAbsoluteV2: 23.89 },
        fields: { WeatherStation_PressureAbsoluteV2: { value: 23.89, receivedAt: new Date(now).toISOString(),
          validUntil: new Date(now + 120000).toISOString(), role: 'indoor', status: 'fresh' } } };
      const raw = legacy ? null : mode === 'malformed-v2' ? '{broken' : JSON.stringify(report);
      const {data} = stationStatusPresentation(raw, {nowMs:now,reportPresent:!legacy});
      await installPreparedStream(page, {'station-status':data});
      const historyItems = [];
      await page.route('**/api/charts/v1/modal?*', route => {
        const params = new URL(route.request().url()).searchParams;
        const chart = params.get('chart'), hours = Number(params.get('hours')), width = Number(params.get('width'));
        expect(chart).toBe('pressure');
        const definition = modalChartDefinition(chart, {pressure:data.pressure,nowMs:now});
        const state = definition.series[0].name === 'WeatherStation_PressureAbsoluteV2' ? '23.89' : '30.12';
        historyItems.push(definition.series[0].name);
        const pointsPerSeries = [[{time:now-120000,state},{time:now-60000,state}]];
        const presentation = prepareModalHistory({chart,hours,width,nowMs:now,pressure:data.pressure,
          result:{state:'ready',pointsPerSeries,errors:[]}});
        return route.fulfill({headers:{'X-Earthship-Chart-Lease-Ms':'30000'},
          json:{schema:'earthship-modal-history/v1',chart,hours,width,displayId:'a'.repeat(64),data:presentation}});
      });
      await openFixture(page, 'weather', target);
      for (const route of ['weather', 'home']) {
        if (route === 'home') await page.goto(`${baseURL}#/home`, { waitUntil: 'domcontentloaded' });
        const tile = page.locator(route === 'weather' ? '.pressure-cell' : '.baro-cell');
        if (route === 'weather') await expect(tile.locator('.tile-label')).toHaveText(label);
        else await expect(tile.locator('.tile')).toHaveAttribute('aria-label', label);
        await expect(tile).toHaveAttribute('title', title);
        if (mode === 'v2') await expect(tile).toContainText('23.89');
        else {
          await expect(tile).toContainText('—');
          await expect(tile).not.toContainText('30.12');
          await expect(tile).not.toContainText('23.89');
        }
        await tile.click();
        const dialog = page.getByRole('dialog', { name: title, exact: true });
        await expect(dialog).toBeVisible();
        await expect(dialog).toHaveAccessibleDescription(new RegExp(`Most recent ${title.replace(/[()]/g,'\\$&')}`));
        expect(historyItems.at(-1)).toBe(item);
        await dialog.getByRole('button', { name: 'Close chart' }).click();
      }
    });
  }
}

async function expectRouteBounded(page, route) {
  const result = await page.evaluate((routeName) => {
    const grid = document.querySelector(`.${routeName}-grid`);
    const screen = document.querySelector('main.screen');
    const bounds = (element) => {
      const rect = element.getBoundingClientRect();
      return {
        left: rect.left,
        top: rect.top,
        right: rect.right,
        bottom: rect.bottom,
      };
    };
    return {
      document: {
        clientWidth: document.documentElement.clientWidth,
        clientHeight: document.documentElement.clientHeight,
        scrollWidth: document.documentElement.scrollWidth,
        scrollHeight: document.documentElement.scrollHeight,
      },
      screen: {
        ...bounds(screen),
        clientWidth: screen.clientWidth,
        clientHeight: screen.clientHeight,
        scrollWidth: screen.scrollWidth,
        scrollHeight: screen.scrollHeight,
      },
      grid: {
        ...bounds(grid),
        clientWidth: grid.clientWidth,
        clientHeight: grid.clientHeight,
        scrollWidth: grid.scrollWidth,
        scrollHeight: grid.scrollHeight,
        overflowX: getComputedStyle(grid).overflowX,
        overflowY: getComputedStyle(grid).overflowY,
      },
      cells: [...grid.querySelectorAll(':scope > .cell')].map((cell) => ({
        classes: cell.className,
        ...bounds(cell),
        clientWidth: cell.clientWidth,
        clientHeight: cell.clientHeight,
        scrollWidth: cell.scrollWidth,
        scrollHeight: cell.scrollHeight,
      })),
      tiles: [...grid.querySelectorAll('.tile')].map((tile) => ({
        label: tile.querySelector('.tile-label')?.textContent || '',
        ...bounds(tile),
        clientWidth: tile.clientWidth,
        clientHeight: tile.clientHeight,
        scrollWidth: tile.scrollWidth,
        scrollHeight: tile.scrollHeight,
      })),
      navigation: (() => {
        const nav = document.querySelector('nav.rail');
        return {
          ...bounds(nav),
          clientWidth: nav.clientWidth,
          clientHeight: nav.clientHeight,
          scrollWidth: nav.scrollWidth,
          scrollHeight: nav.scrollHeight,
          items: [...nav.querySelectorAll('.rail-item')].map(bounds),
        };
      })(),
    };
  }, route);

  expect(result.document.scrollWidth).toBeLessThanOrEqual(result.document.clientWidth);
  expect(result.document.scrollHeight).toBeLessThanOrEqual(result.document.clientHeight);
  expect(result.screen.scrollWidth).toBeLessThanOrEqual(result.screen.clientWidth);
  expect(result.screen.scrollHeight).toBeLessThanOrEqual(result.screen.clientHeight);
  expect(result.grid.overflowX).toBe('hidden');
  expect(result.grid.overflowY).toBe('hidden');
  expect(result.grid.scrollWidth).toBeLessThanOrEqual(result.grid.clientWidth);
  expect(result.grid.scrollHeight).toBeLessThanOrEqual(result.grid.clientHeight);

  for (const cell of result.cells) {
    expect(cell.left).toBeGreaterThanOrEqual(result.grid.left - 0.5);
    expect(cell.top).toBeGreaterThanOrEqual(result.grid.top - 0.5);
    expect(cell.right).toBeLessThanOrEqual(result.grid.right + 0.5);
    expect(cell.bottom).toBeLessThanOrEqual(result.grid.bottom + 0.5);
    expect(cell.scrollWidth, cell.classes).toBeLessThanOrEqual(cell.clientWidth);
    expect(cell.scrollHeight, cell.classes).toBeLessThanOrEqual(cell.clientHeight);
  }

  for (const tile of result.tiles) {
    expect(tile.left, tile.label).toBeGreaterThanOrEqual(result.grid.left - 0.5);
    expect(tile.top, tile.label).toBeGreaterThanOrEqual(result.grid.top - 0.5);
    expect(tile.right, tile.label).toBeLessThanOrEqual(result.grid.right + 0.5);
    expect(tile.bottom, tile.label).toBeLessThanOrEqual(result.grid.bottom + 0.5);
    expect(tile.scrollWidth, tile.label).toBeLessThanOrEqual(tile.clientWidth);
    expect(tile.scrollHeight, tile.label).toBeLessThanOrEqual(tile.clientHeight);
  }

  expect(result.navigation.left).toBeGreaterThanOrEqual(0);
  expect(result.navigation.top).toBeGreaterThanOrEqual(0);
  expect(result.navigation.right).toBeLessThanOrEqual(result.document.clientWidth);
  expect(result.navigation.bottom).toBeLessThanOrEqual(result.document.clientHeight);
  expect(result.navigation.scrollWidth).toBeLessThanOrEqual(result.navigation.clientWidth);
  expect(result.navigation.scrollHeight).toBeLessThanOrEqual(result.navigation.clientHeight);
  for (const item of result.navigation.items) {
    expect(item.left).toBeGreaterThanOrEqual(result.navigation.left - 0.5);
    expect(item.top).toBeGreaterThanOrEqual(result.navigation.top - 0.5);
    expect(item.right).toBeLessThanOrEqual(result.navigation.right + 0.5);
    expect(item.bottom).toBeLessThanOrEqual(result.navigation.bottom + 0.5);
  }
}

test('Weather current high and low use today, not the rolling 24-hour Items', async ({ page }) => {
  const nowMs=Date.parse('2026-12-06T19:00:00Z');
  const now=()=>nowMs;
  const reader=createHistoryReader({upstream:'http://fixture.invalid',items:[OUTDOOR_TEMPERATURE_ITEM],now,
    fetchImpl:async request=>{
      const url=new URL(request);
      expect(url.pathname).toBe('/rest/persistence/items/'+OUTDOOR_TEMPERATURE_ITEM);
      expect(url.searchParams.get('boundary')).toBe('true');
      const start=Date.parse(url.searchParams.get('starttime')),end=Date.parse(url.searchParams.get('endtime'));
      expect(start).toBe(Date.parse('2026-12-06T07:00:00Z'));
      return Response.json({data:[
        {time:start-60000,state:'41'},
        {time:start,state:'61.5'},
        {time:start+Math.floor((end-start)/2),state:'70.5'},
      ]});
    }});
  const snapshots=createPresentationSnapshots({now});
  const producer=createOutdoorExtremaProducer({reader,snapshots,now});
  try {
    await producer.start();
    const {data}=JSON.parse(snapshots.read('outdoor-extrema'));
    await installPreparedStream(page,{'outdoor-extrema':data});
    await openFixture(page,'weather',TARGETS[0]);
    await expect(page.locator('.current-cell .cur-hilo')).toHaveText(/H 71°.*L 62°/);
  } finally {
    producer.close();
    reader.close();
    snapshots.close();
  }
});

for (const target of TARGETS) {
  test(`Weather is fully bounded at ${target.name}`, async ({ page }, testInfo) => {
    const nowMs=Date.now();
    const states=Object.fromEntries(ITEMS.map(item=>[item.name,item.state]));
    const forecast=prepareForecastWithDetails({core:{acquiredAt:nowMs,legacyRaw:states.Forecast_Daily_JSON,hourlyRaw:states.Forecast_Hourly_JSON}},
      {nowMs,sharedStateEnabled:false});
    await installPreparedStream(page,{'forecast-daily':forecast.data,'forecast-hourly':forecast.hourlyData});
    await openFixture(page, 'weather', target);
    await expect(page.getByText('Modeled US AQI')).toHaveCount(0);
    await expectRouteBounded(page, 'weather');
    await expect(page.locator('.hs-chart svg, .hs-chart canvas')).toBeVisible();

    const hourlyBounds = await page.evaluate(() => {
      const bounds = (element) => {
        const rect = element.getBoundingClientRect();
        return { left: rect.left, top: rect.top, right: rect.right, bottom: rect.bottom, width: rect.width, height: rect.height };
      };
      const chart = document.querySelector('.hs-chart');
      const rendered = chart.querySelector('svg');
      const visibleCount = (selector) => [...rendered.querySelectorAll(selector)].filter((element) => {
        const rect = element.getBoundingClientRect();
        return rect.width > 0 && rect.height > 0;
      }).length;
      return {
        cell: bounds(document.querySelector('.hourly-cell')),
        chart: bounds(chart),
        rendered: bounds(rendered),
        inlineFallbackHeight: Number.parseFloat(chart.style.height),
        iconColumns: document.querySelectorAll('.hs-icons .hs-icon-col').length,
        visibleLabels: visibleCount('text'),
        visiblePaths: visibleCount('path'),
      };
    });
    expect(hourlyBounds.inlineFallbackHeight).toBeGreaterThan(0);
    expect(hourlyBounds.iconColumns).toBe(14);
    expect(hourlyBounds.visibleLabels).toBeGreaterThanOrEqual(14);
    expect(hourlyBounds.visiblePaths).toBeGreaterThanOrEqual(14);
    expect(hourlyBounds.chart.height).toBeGreaterThan(64);
    expect(hourlyBounds.rendered.width).toBeGreaterThan(100);
    expect(hourlyBounds.rendered.height).toBeGreaterThan(64);
    expect(hourlyBounds.chart.left).toBeGreaterThanOrEqual(hourlyBounds.cell.left);
    expect(hourlyBounds.chart.top).toBeGreaterThanOrEqual(hourlyBounds.cell.top);
    expect(hourlyBounds.chart.right).toBeLessThanOrEqual(hourlyBounds.cell.right);
    expect(hourlyBounds.chart.bottom).toBeLessThanOrEqual(hourlyBounds.cell.bottom);

    const currentBounds = await page.evaluate(() => {
      const cell = document.querySelector('.current-cell').getBoundingClientRect();
      const content = document.querySelector('.cur-main').getBoundingClientRect();
      return { cellBottom: cell.bottom, contentBottom: content.bottom };
    });
    expect(currentBounds.contentBottom).toBeLessThanOrEqual(currentBounds.cellBottom);
    await page.screenshot({ path: testInfo.outputPath('weather.png') });
  });

  test(`Earthship is bounded and ordered north-to-south at ${target.name}`, async ({ page }, testInfo) => {
    const nowMs=Date.now();
    const states=Object.fromEntries(ITEMS.map(item=>[item.name,item.state]));
    states.SouthOutlet_AutoStatus=`reason=idle,scheduleVersion=1,evaluatedAt=${new Date(nowMs).toISOString()},scheduling=conditional,nextPump=east,nextEligibleAt=${new Date(nowMs+45*60000).toISOString()}`;
    const {data:{earthship,greywater}}=prepareHomeLive(states,nowMs);
    const thermal=prepareThermalModel(JSON.stringify(thermalShadowFixture(nowMs)),{sharedStateEnabled:false,nowMs});
    await installPreparedStream(page,{'earthship-live':{earthship,greywater},'thermal-model':thermal.data});
    await openFixture(page, 'earthship', target);
    await expectRouteBounded(page, 'earthship');
    await expect(page.locator('.greywater-cell .gw-next')).toContainText('Earliest East');
    const nextPumpFits = await page.locator('.greywater-cell .gw-next').evaluate(
      (node) => node.scrollWidth <= node.clientWidth,
    );
    expect(nextPumpFits).toBe(true);
    await expect(page.locator('.earthship-grid .tile-label')).toHaveText([
      'Thermal Advisory',
      'Thermal Model',
      'Passive Thermal Loop',
      'Thermal Mass',
      'Thermal Buffering',
      'Greywater Circulation',
      'Zone Humidity',
    ]);
    await expect(page.getByText('SHADOW', { exact: true })).toBeVisible();
    await expect(page.getByText('Baseline vent assumption · not observed')).toBeVisible();
    await expect(page.getByText('Candidate vent window')).toBeVisible();
    await expect(page.locator('nav.rail')).toBeVisible();
    await expect(page.locator('nav.rail .label')).toHaveText([
      'Home', 'Energy', 'Weather', 'Earthship', 'Shades', 'Controls',
    ]);
    await page.locator('.thermal-model-cell summary').click();
    await expect(page.locator('.thermal-model-cell .thermal-model-plot')).toBeVisible();
    const modelBounds = await page.evaluate(() => {
      const box = (element) => {
        const rect = element.getBoundingClientRect();
        return { left: rect.left, top: rect.top, right: rect.right, bottom: rect.bottom };
      };
      const cell = document.querySelector('.thermal-model-cell');
      const card = cell.querySelector('.thermal-model-card');
      const tile = cell.querySelector('.tile');
      const details = cell.querySelector('details');
      const plot = cell.querySelector('.thermal-model-plot');
      return {
        cell: box(cell),
        card: box(card),
        details: box(details),
        plot: box(plot),
        cardScrollWidth: card.scrollWidth,
        cardClientWidth: card.clientWidth,
        cardScrollHeight: card.scrollHeight,
        cardClientHeight: card.clientHeight,
        detailsScrollWidth: details.scrollWidth,
        detailsClientWidth: details.clientWidth,
        detailsScrollHeight: details.scrollHeight,
        detailsClientHeight: details.clientHeight,
        tileScrollWidth: tile.scrollWidth,
        tileClientWidth: tile.clientWidth,
        tileScrollHeight: tile.scrollHeight,
        tileClientHeight: tile.clientHeight,
      };
    });
    for (const element of [modelBounds.card, modelBounds.details, modelBounds.plot]) {
      expect(element.left).toBeGreaterThanOrEqual(modelBounds.cell.left);
      expect(element.top).toBeGreaterThanOrEqual(modelBounds.cell.top);
      expect(element.right).toBeLessThanOrEqual(modelBounds.cell.right);
      expect(element.bottom).toBeLessThanOrEqual(modelBounds.cell.bottom);
    }
    expect(modelBounds.cardScrollWidth).toBeLessThanOrEqual(modelBounds.cardClientWidth);
    expect(modelBounds.cardScrollHeight).toBeLessThanOrEqual(modelBounds.cardClientHeight);
    expect(modelBounds.detailsScrollWidth).toBeLessThanOrEqual(modelBounds.detailsClientWidth);
    expect(modelBounds.detailsScrollHeight).toBeLessThanOrEqual(modelBounds.detailsClientHeight);
    expect(modelBounds.tileScrollWidth).toBeLessThanOrEqual(modelBounds.tileClientWidth);
    expect(modelBounds.tileScrollHeight).toBeLessThanOrEqual(modelBounds.tileClientHeight);
    await expectRouteBounded(page, 'earthship');
    await expect(page.locator('.loop-svg .zone-label')).toHaveText([
      'North Mass',
      'Room Air',
      'South Wall',
      'Outdoor',
    ]);
    await expect(page.locator('.loop-svg .zone-temp')).toHaveText([
      '67°',
      '69°',
      '72°',
      '68°',
    ]);
    const loopBounds = await page.evaluate(() => {
      const bounds = (element) => {
        const rect = element.getBoundingClientRect();
        return { left: rect.left, top: rect.top, right: rect.right, bottom: rect.bottom };
      };
      return {
        cell: bounds(document.querySelector('.loop-cell')),
        svg: bounds(document.querySelector('.loop-svg')),
        zones: [...document.querySelectorAll('.loop-svg .zone-group')].map(bounds),
      };
    });
    expect(loopBounds.svg.left).toBeGreaterThanOrEqual(loopBounds.cell.left);
    expect(loopBounds.svg.top).toBeGreaterThanOrEqual(loopBounds.cell.top);
    expect(loopBounds.svg.right).toBeLessThanOrEqual(loopBounds.cell.right);
    expect(loopBounds.svg.bottom).toBeLessThanOrEqual(loopBounds.cell.bottom);
    for (const zone of loopBounds.zones) {
      expect(zone.left).toBeGreaterThanOrEqual(loopBounds.svg.left);
      expect(zone.top).toBeGreaterThanOrEqual(loopBounds.svg.top);
      expect(zone.right).toBeLessThanOrEqual(loopBounds.svg.right);
      expect(zone.bottom).toBeLessThanOrEqual(loopBounds.svg.bottom);
    }
    await expect(page.locator('.humidity-label')).toHaveText([
      'North Mass',
      'Room Air',
      'South Wall',
    ]);
    await page.screenshot({ path: testInfo.outputPath('earthship.png') });
  });
}

for(const target of TARGETS){
 test('Earthship component PV and storage use matching production method at '+target.name,async({page},testInfo)=>{
  const {componentEnergy,componentPerformance,CALIBRATED_NOW}=await import('../fixtures/calibrated-energy.js');
  await page.clock.install({time:new Date(CALIBRATED_NOW)});
  const viewData=prepareProfiledEnergy({calibrated:JSON.stringify(componentEnergy()),calibratedReport:JSON.stringify(componentPerformance())},
    {nowMs:CALIBRATED_NOW});
  await installPreparedStream(page,{'profiled-energy':viewData.data});
  await openFixture(page,'earthship',target);
  const view=page.locator('.profiled-energy');
  await expect(view).toContainText('14.00 kWh from native solar components');
  await expect(view).toContainText('13 raw fallback source intervals');
  await expect(view).toContainText('Conditional nominal storage');
  await expect(view.getByRole('table',{name:'Calibrated PV and storage forecast accuracy'})).toBeVisible();
  await view.scrollIntoViewIfNeeded();
  const overflow=await view.evaluate(el=>el.scrollWidth>el.clientWidth+1);
  expect(overflow).toBe(false);
  await view.screenshot({path:testInfo.outputPath('component-storage.png')});
 });
}


test('Earthship retains a historical thermal trajectory and withdraws live advice', async ({ page }) => {
  const nowMs = Date.parse('2026-12-06T21:41:00Z');
  const {data} = prepareThermalModel(JSON.stringify(thermalShadowFixture(nowMs)), {sharedStateEnabled:false,nowMs});
  const bundleId = 'synthetic-thermal-bundle';
  const ready = {...data, card:{...data.card,bundleId,actionWithheld:true,ventWindow:null}};
  expect(ready.card.state).toBe('ready');
  const history = createLastWeatherForecast({now:()=>nowMs});
  const provenance = {stateId:'synthetic-state',bundleId,issuedAt:new Date(nowMs-60000).toISOString(),
    sourceValidUntil:new Date(nowMs+60000).toISOString()};
  history.remember([{name:'thermal-model',value:{data:ready,provenance}}]);
  const saved = history.read('thermal-model');
  await installPreparedStream(page,{'thermal-model':ready});
  await openFixture(page,'earthship',TARGETS[0]);
  const card = page.locator('.thermal-model-card');
  await expect(card).toHaveAttribute('data-state','ready');
  await card.locator('summary').click();
  await expect(card.locator('.thermal-model-plot')).toBeVisible();
  await publishPreparedScope(page,'thermal-model',saved.data,'stale');
  await expect(card).toHaveAttribute('data-state','stale');
  await expect(card.getByText(/^Last forecast · issued/)).toBeVisible();
  await expect(card.getByText('Action advice withheld')).toBeVisible();
  await expect(card.getByText('Candidate vent window')).toHaveCount(0);
  await expect(card.locator('.thermal-model-plot')).toBeVisible();
  await publishPreparedScope(page,'thermal-model',ready);
  await expect(card).toHaveAttribute('data-state','ready');
  await expect(card.getByText(/^Last forecast · issued/)).toHaveCount(0);
});
