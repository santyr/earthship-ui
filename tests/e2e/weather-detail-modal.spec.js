import { expect, test } from './fixture-test.js';
import { createServer } from './fixture-server.js';
import { installPreparedStream, publishPreparedScope } from './prepared-stream-fixture.js';
import { prepareForecastWithDetails } from '../../src/server/presentation/forecastDetails.js';
import { prepareTerrainDaylight } from '../../src/server/presentation/terrain.js';
import { prepareAstronomy } from '../../src/server/presentation/astronomy.js';

const TARGETS = [
  { name: 'm9-1340x800', width: 1340, height: 800 },
  { name: 'laptop-1280x720', width: 1280, height: 720 },
];

function forecastDetail() {
  return JSON.stringify({
    version: 1,
    generatedAt: '2026-07-18T12:00:00-06:00',
    timezone: 'America/Denver',
    days: Array.from({ length: 10 }, (_, dayIndex) => {
      const date = `2026-07-${String(18 + dayIndex).padStart(2, '0')}`;
      return {
        date,
        label: dayIndex === 0 ? 'Today' : `Day ${dayIndex + 1}`,
        summary: {
          highF: 78 + dayIndex,
          lowF: 48 + dayIndex,
          precipPct: dayIndex * 7,
          weatherCode: dayIndex % 4,
          pvKwh: 5.2 + dayIndex / 2,
        },
        hours: Array.from({ length: 12 }, (_, index) => {
          const hour = index + 7;
          return ({
            at: `${date}T${String(hour).padStart(2, '0')}:00:00-06:00`,
            tempF: 50 + hour + dayIndex,
            precipPct: (hour * 5) % 100,
            radiationWm2: hour >= 6 && hour <= 19 ? (hour - 5) * 65 : 0,
            windMph: 4 + (hour % 9),
            weatherCode: (hour + dayIndex) % 4,
          });
        }),
      };
    }),
  });
}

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

async function openFixture(page, route, target, {detail = forecastDetail(), terrain = null, nowMs = Date.parse('2026-07-18T13:00:00-06:00')} = {}) {
  const consoleErrors = [];
  const pageErrors = [];
  page.on('console', (message) => {
    if (message.type() !== 'error') return;
    // The common fixture deliberately returns 503 for these optional reports.
    // Keep unexpected asset failures and JavaScript console errors observable.
    const pathname = new URL(message.location().url || '/', baseURL).pathname;
    const unavailableReport = ['/api/household-advice-presentation', '/api/charts/v1/inline'].includes(pathname);
    if (unavailableReport && message.text() === 'Failed to load resource: the server responded with a status of 503 (Service Unavailable)') return;
    consoleErrors.push({ message: message.text(), url: message.location().url });
  });
  page.on('pageerror', (error) => pageErrors.push(error.message));

  await page.setViewportSize({ width: target.width, height: target.height });
  const forecast = prepareForecastWithDetails({core:{detailRaw:detail,acquiredAt:nowMs}}, {sharedStateEnabled:false,nowMs});
  await installPreparedStream(page,{
    ...forecast.scopes, 'forecast-daily':forecast.data, 'forecast-hourly':forecast.hourlyData,
    'terrain-daylight':prepareTerrainDaylight(JSON.stringify(terrain),{nowMs})?.data??null,
    astronomy:prepareAstronomy({states:{},evidence:{},sunOnline:false,moonOnline:false,connected:false},{nowMs})?.data??null,
  });
  await page.goto(`${baseURL}#/${route}`, { waitUntil: 'domcontentloaded' });
  await page.locator(`.${route}-grid`).waitFor();
  return { consoleErrors, pageErrors };
}

for (const target of TARGETS) {
  for (const route of ['home', 'weather']) {
    test(`${route} opens bounded twelve-hour weather detail at ${target.name}`, async ({ page }) => {
      await page.clock.install({ time: new Date('2026-07-18T13:00:00-06:00') });
      const errors = await openFixture(page, route, target);
      const buttons = page.locator('[data-forecast-day]');
      await expect(buttons).toHaveCount(10);
      const opener = buttons.nth(1);
      await opener.click();

      const dialog = page.getByRole('dialog', { name: /forecast/i });
      await expect(dialog).toBeVisible();
      await expect(dialog.locator('[data-testid="weather-detail-hour"]')).toHaveCount(12);
      expect(await dialog.locator('[data-testid="weather-detail-hour"] .hour-time').allTextContents()).toEqual([
        '7 AM', '8 AM', '9 AM', '10 AM', '11 AM', '12 PM',
        '1 PM', '2 PM', '3 PM', '4 PM', '5 PM', '6 PM',
      ]);
      await expect(dialog.locator('.weather-detail-chart svg')).toBeVisible();

      const bounds = await dialog.evaluate((element) => {
        const rect = element.getBoundingClientRect();
        return {
          left: rect.left,
          top: rect.top,
          right: rect.right,
          bottom: rect.bottom,
          scrollWidth: element.scrollWidth,
          clientWidth: element.clientWidth,
          scrollHeight: element.scrollHeight,
          clientHeight: element.clientHeight,
        };
      });
      expect(bounds.left).toBeGreaterThanOrEqual(0);
      expect(bounds.top).toBeGreaterThanOrEqual(0);
      expect(bounds.right).toBeLessThanOrEqual(target.width);
      expect(bounds.bottom).toBeLessThanOrEqual(target.height);
      expect(bounds.scrollWidth).toBeLessThanOrEqual(bounds.clientWidth);
      expect(bounds.scrollHeight).toBeLessThanOrEqual(bounds.clientHeight);

      await page.keyboard.press('Escape');
      await expect(dialog).toBeHidden();
      await expect(opener).toBeFocused();
      expect(errors.consoleErrors).toEqual([]);
      expect(errors.pageErrors).toEqual([]);
    });
  }
}

for (const target of TARGETS) {
  for (const route of ['home', 'weather']) {
    test(`${route} summarizes predominant daily sky instead of any daily rain at ${target.name}`, async ({page}) => {
      await page.clock.install({time:new Date('2026-07-18T13:00:00-06:00')});
      const mutations=[];page.on('request',request=>{if(!['GET','HEAD'].includes(request.method()))mutations.push(request.url());});
      const detail=JSON.parse(forecastDetail());
      for(const [index,day] of detail.days.entries()) {
        day.summary={...day.summary,weatherCode:null,cloudPct:90,precipPct:null,precipSumIn:0.12};
        day.hours=Array.from({length:24},(_,h)=>({at:`${day.date}T${String(h).padStart(2,'0')}:00:00-06:00`,isDay:h>=8&&h<18,tempF:65,precipPct:null,precipIn:0,radiationWm2:300,windMph:3,weatherCode:null,cloudPct:100}));
        for(let h=8;h<18;h++) {
          day.hours[h].cloudPct=index===1?(h<14?5:95):index===2?45:95;
          if(index===1&&h===16)day.hours[h].precipIn=0.05;
          if(index===2&&h>=15)day.hours[h].precipIn=0.4/25.4;
          if(index===3&&h<14)day.hours[h].precipIn=0.3/25.4;
        }
      }
      const errors=await openFixture(page,route,target,{detail:JSON.stringify(detail)});
      const days=page.locator('[data-forecast-day]');await expect(days).toHaveCount(10);
      await expect(days.nth(1).locator('.day-icon')).toHaveAttribute('title',/^Mostly sunny/);
      await expect(days.nth(2).locator('.day-icon')).toHaveAttribute('title',/^Partly cloudy/);
      await expect(days.nth(3).locator('.day-icon')).toHaveAttribute('title',/^Precipitation through most daylight/);
      for(const index of [1,2,3]) {await expect(days.nth(index).locator('.day-icon svg')).toBeVisible();await expect(days.nth(index)).toContainText('0.12″');}
      await days.nth(2).click();
      const dialog=page.getByRole('dialog',{name:/forecast/i});await expect(dialog).toBeVisible();
      await expect(dialog.locator('.weather-detail-summary')).toContainText('Partly cloudy');
      await page.keyboard.press('Escape');await expect(dialog).toBeHidden();
      expect(errors.pageErrors).toEqual([]);expect(errors.consoleErrors).toEqual([]);expect(mutations).toEqual([]);
      expect(await page.evaluate(()=>document.documentElement.scrollHeight<=innerHeight+2&&document.documentElement.scrollWidth<=innerWidth+2)).toBe(true);
    });
  }
}

for (const target of TARGETS) {
  test(`Home displays terrain direct sun and expires it at local midnight at ${target.name}`,async({page})=>{
    await page.clock.install({time:new Date('2026-07-18T13:00:00-06:00')});
    const report={schema:'earthship-terrain-daylight/v1',method:'native-five-minute-terrain-endpoint-mask/v1',day:'2026-07-18',timezone:'America/Denver',calculatedAt:'2026-07-18T18:00:00Z',dayStartAt:'2026-07-18T06:00:00Z',validUntil:'2026-07-19T06:00:00Z',geometryAvailableAt:'2026-07-17T18:00:00Z',geometrySha256:'a'.repeat(64),horizonSha256:'b'.repeat(64),sourceRuntimeSha256:'c'.repeat(64),daySeconds:86400,terrainSunlightSeconds:32400,unobstructedSunlightSeconds:39600,firstSunAt:'2026-07-18T14:00:00Z',lastSunAt:'2026-07-18T23:00:00Z',resolutionSeconds:300,confidence:'unvalidated_map_estimate',physical_calibration_qualified:false,automatic_actuation:false};
    const errors=await openFixture(page,'home',target,{terrain:report});
    const sunlight=page.getByTestId('terrain-daylight');
    await expect(sunlight).toHaveText('direct sun ~9h 0m');
    await expect(sunlight).toHaveAttribute('title',/local terrain.*five-minute resolution.*Astronomical daylight/);
    await expect(page.locator('.sm-times')).toHaveText('↑8:00a ↓5:00p');
    const midnight = Date.parse(report.validUntil);
    await publishPreparedScope(page,'terrain-daylight',prepareTerrainDaylight(JSON.stringify(report),{nowMs:midnight})?.data??null);
    await expect(sunlight).toHaveText('direct sun —');
    await expect(page.locator('.sm-times')).toHaveText('↑— ↓—');
    expect(errors.pageErrors).toEqual([]);expect(errors.consoleErrors).toEqual([]);
    expect(await page.evaluate(()=>document.documentElement.scrollHeight<=innerHeight+2&&document.documentElement.scrollWidth<=innerWidth+2)).toBe(true);
  });
}

for (const target of TARGETS) {
  test(`keeps a missing forecast hour as a labeled chart gap at ${target.name}`, async ({ page }) => {
    await page.clock.install({ time: new Date('2026-07-19T06:30:00-06:00') });
    const detail = JSON.parse(forecastDetail());
    detail.generatedAt = '2026-07-19T06:30:00-06:00';
    const day = detail.days[1];
    day.hours.push({ ...day.hours[0], at: '2026-07-19T19:00:00-06:00', tempF: 99 });
    day.hours.splice(3, 1); // Missing 10 AM must not pull 7 PM into the window.
    const errors = await openFixture(page, 'weather', target, {detail:JSON.stringify(detail),nowMs:Date.parse(detail.generatedAt)});
    await page.locator('[data-forecast-day="2026-07-19"]').click();
    const dialog = page.getByRole('dialog', { name: /Today forecast/i });
    await expect(dialog).toBeVisible();
    await expect(dialog.getByRole('status')).toContainText('11 of 12 hours available');
    await expect(page.locator('#weather-detail-modal-description')).toContainText('11 of 12 hourly periods shown');
    await expect(dialog.getByTestId('weather-detail-hour')).toHaveCount(11);
    await expect(dialog.getByTestId('weather-detail-gap')).toHaveAttribute('aria-label', '10 AM, Forecast unavailable');
    await expect(dialog.getByTestId('weather-detail-gap')).toContainText('10 AM');
    expect(await dialog.locator('.hour-time').allTextContents()).toEqual([
      '7 AM','8 AM','9 AM','10 AM','11 AM','12 PM','1 PM','2 PM','3 PM','4 PM','5 PM','6 PM',
    ]);
    await expect(dialog.locator('.weather-detail-chart svg')).toBeVisible();
    const chart = await page.evaluate(async () => {
      const { getEcharts } = await import('/src/lib/charts/loadEcharts.js');
      const echarts = await getEcharts();
      const option = echarts.getInstanceByDom(document.querySelector('.weather-detail-chart')).getOption();
      const temperature = option.series.find(series => series.name === 'Temperature');
      const strip = echarts.getInstanceByDom(document.querySelector('.hs-chart')).getOption();
      const stripTemperature = strip.series.find(series => series.name === 'Temp');
      return { labels: option.xAxis[0].data, values: temperature.data, connectNulls: temperature.connectNulls,
        stripLabels: strip.xAxis[0].data, stripValues: stripTemperature.data, stripConnectNulls: stripTemperature.connectNulls };
    });
    expect(chart.labels).toHaveLength(12);
    expect(chart.values).toEqual([58,59,60,null,62,63,64,65,66,67,68,69]);
    expect(chart.connectNulls).toBe(false);
    expect(chart.stripLabels).toHaveLength(14);
    expect(chart.stripValues).toEqual([null,58,59,60,null,62,63,64,65,66,67,68,69,99]);
    expect(chart.stripConnectNulls).toBe(false);
    const bounds = await dialog.boundingBox();
    expect(bounds.x).toBeGreaterThanOrEqual(0);
    expect(bounds.y).toBeGreaterThanOrEqual(0);
    expect(bounds.x + bounds.width).toBeLessThanOrEqual(target.width);
    expect(bounds.y + bounds.height).toBeLessThanOrEqual(target.height);
    expect(errors.pageErrors).toEqual([]);
    expect(errors.consoleErrors).toEqual([]);
  });
}
