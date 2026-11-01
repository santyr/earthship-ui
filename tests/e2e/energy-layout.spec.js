import { resolve } from 'node:path';
import { readFileSync } from 'node:fs';
import { expect, test } from './fixture-test.js';
import { energyForecastFixture } from '../fixtures/energyForecast.js';
import { createServer } from './fixture-server.js';

import { energyAnalyticsFixture, energyAnalyticsV2Fixture, energyAnalyticsCurrentV3Fixture, energyAnalyticsV4Fixture } from '../fixtures/energyAnalytics.js';

const TARGETS = [
  { name: 'm9-1340x800', width: 1340, height: 800 },
  { name: 'laptop-1280x720', width: 1280, height: 720 },
];

const STATES = {
  BMS_SOC: '89',
  Predicted_SoC_Trough_Tomorrow: '51',
  BMS_Runtime_Basis: 'now',
  BMS_TimeToDischarge_Smoothed: '770',
  MPPT60_EnergyFromPV_Today: '3.2',
  Predicted_PV_Today_kWh: '6.6',
  Forecast_PV_Error_7d: '13',
  Predicted_Curtailment_Hours: '2',
  Forecast_Daily_JSON: JSON.stringify(Array.from({ length: 7 }, (_, index) => ({
    d: index === 0 ? 'Today' : index === 1 ? 'Tomorrow' : `Day ${index + 1}`,
    pv: 6.4 + index / 10,
  }))),
  BMS_Temperature: '77',
  BMS_Charge_Cycles: '2',
  BMS_Capacity_Remaining_Ah: '89',
  BMS_Comms_Status: 'OK',
  BMS_DevicePresent: '1',
  Energy_Analytics_JSON: JSON.stringify(energyAnalyticsFixture()),
};

let server;
let baseURL;

test.beforeAll(async () => {
  server = await createServer({
    cacheDir: resolve('.superpowers/test-cache/task-4-fixtures'),
    configLoader: 'runner',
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

async function openEnergyFixture(page, target, analytics = energyAnalyticsFixture(), states = {}) {
  const historyRequests = [];
  const socObservedAt = (await page.evaluate(() => Date.now())) - 2_000;
  await page.setViewportSize({ width: target.width, height: target.height });
  await page.addInitScript(() => {
    class FixtureEventSource {
      constructor() {
        setTimeout(() => this.onopen?.({ type: 'open' }), 0);
      }
      close() {}
    }
    Object.defineProperty(window, 'EventSource', {
      configurable: true,
      writable: true,
      value: FixtureEventSource,
    });
  });
  await page.route('**/config.json', (route) => route.fulfill({
    json: { openhabUrl: '/fixture-openhab', apiToken: 'fixture-only', staleBannerSeconds: 90 },
  }));
  await page.route('**/fixture-openhab/rest/items?*', (route) => route.fulfill({
    json: Object.entries({ ...STATES,
      BMS_SOC_Evidence_JSON: JSON.stringify({
        version: 1, streamEpoch: '123e4567-e89b-42d3-a456-426614174000',
        recordedAt: socObservedAt + 1_000, status: 'valid', reason: 'ok',
        observedAt: socObservedAt, scaleObservedAt: socObservedAt,
        validUntil: socObservedAt + 120_000, soc: 89,
      }),
      BMS_Aux_Evidence_JSON: JSON.stringify({
        version: 1, basis: 'discover_bms_190_native_aux_v1',
        streamEpoch: '123e4567-e89b-42d3-a456-426614174000', sequence: 1,
        recordedAt: socObservedAt + 1_000,
        fields: {
          'battery.remaining_ah': { status: 'valid', reason: 'ok',
            observedAt: socObservedAt, validUntil: socObservedAt + 120_000, value: 300 },
          'battery.temperature_raw': { status: 'valid', reason: 'ok',
            observedAt: socObservedAt, validUntil: socObservedAt + 120_000, value: 29800 },
        },
      }),
      ...states, Energy_Analytics_JSON: JSON.stringify(analytics) })
      .map(([name, state]) => ({ name, state, type: 'String' })),
  }));
  await page.route('**/fixture-openhab/rest/things', route => route.fulfill({ json: [] }));
  await page.route('**/fixture-openhab/rest/persistence/items/**', async (route) => {
    const url = new URL(route.request().url());
    historyRequests.push(url);
    const now = await page.evaluate(() => Date.now());
    return route.fulfill({
      json: {
        data: Array.from({ length: 48 }, (_, index) => ({
          time: now - (47 - index) * 30 * 60_000,
          state: String(50 + index / 2),
        })),
      },
    });
  });

  await page.goto(`${baseURL}#/energy`, { waitUntil: 'domcontentloaded' });
  await page.locator('.energy-grid').waitFor();
  await page.locator('.hero-chart svg').waitFor({ timeout: 20_000 });
  await page.locator('.pv-chart svg').waitFor({ timeout: 20_000 });
  return historyRequests;
}

test('Energy withholds a held numeric SoC when source evidence is unavailable', async ({ page }) => {
  await openEnergyFixture(page, TARGETS[0], energyAnalyticsFixture(), {
    BMS_SOC: '89', BMS_SOC_Evidence_JSON: 'UNDEF',
  });
  await expect(page.locator('.hero-soc')).toHaveText('SoC —');
});

test('Energy ignores retired PV error values when the current potential is unavailable', async ({ page }) => {
  await openEnergyFixture(page, TARGETS[0]);
  const badge = page.locator('.pv-badge');
  await expect(badge).toHaveText('Potential estimate unavailable');
  await expect(badge).toHaveAttribute('title', /waiting for a current PV potential forecast/i);
});

test('Energy keeps potential unavailable without a current forecast', async ({ page }) => {
  await openEnergyFixture(page, TARGETS[0], energyAnalyticsFixture(), {
    Forecast_PV_Error_7d: 'UNDEF',
  });
  await expect(page.locator('.pv-badge')).toHaveText('Potential estimate unavailable');
});

test('Energy distinguishes stale BMS telemetry from a reported fault', async ({ page }) => {
  await openEnergyFixture(page, TARGETS[0], energyAnalyticsFixture(), {
    BMS_Comms_Status: 'STALE age=120s',
  });
  const health = page.locator('.vital').filter({ hasText: 'BMS Health' });
  await expect(health.locator('.vital-value')).toHaveText('Stale');
  await expect(health.locator('.lamp-dot')).toHaveClass(/stale/);
  await expect(page.locator('.hero-soc')).toHaveText('SoC —');
});

test('Energy does not call an unavailable BMS status a fault', async ({ page }) => {
  await openEnergyFixture(page, TARGETS[0], energyAnalyticsFixture(), {
    BMS_Comms_Status: 'UNDEF', BMS_DevicePresent: 'UNDEF',
  });
  const health = page.locator('.vital').filter({ hasText: 'BMS Health' });
  await expect(health.locator('.vital-value')).toHaveText('Unknown');
  await expect(health.locator('.lamp-dot')).toHaveClass(/unknown/);
});

test('Energy battery temperature follows native evidence, not held numeric state', async ({ page }) => {
  await openEnergyFixture(page, TARGETS[0], energyAnalyticsFixture(), { BMS_Temperature: '90 °F' });
  await expect(page.locator('.vitals-cell .vital-value').first()).toHaveText('77°');
});

test('Energy withholds battery temperature when native evidence is unavailable', async ({ page }) => {
  await openEnergyFixture(page, TARGETS[0], energyAnalyticsFixture(), {
    BMS_Temperature: '77 °F', BMS_Aux_Evidence_JSON: 'UNDEF',
  });
  await expect(page.locator('.vitals-cell .vital-value').first()).toHaveText('—');
});

test('Energy withholds a morning PV comparison before its dated issue while retaining the outlook', async ({ page }) => {
  await page.clock.install({ time: new Date('2026-09-24T04:46:00-06:00') });
  const summary = (pvKwh) => ({ highF: null, lowF: null, precipPct: null, weatherCode: null, pvKwh });
  await openEnergyFixture(page, TARGETS[0], energyAnalyticsFixture(), {
    Predicted_PV_Today_kWh: '3.42',
    Forecast_10Day_JSON: JSON.stringify({
      version: 1,
      generatedAt: '2026-09-24T03:20:00-06:00',
      timezone: 'America/Denver',
      days: [
        { date: '2026-09-24', label: 'Today', summary: summary(3.3), hours: [] },
        { date: '2026-09-25', label: 'Tomorrow', summary: summary(5.5), hours: [] },
      ],
    }),
  });
  await expect(page.locator('.pv-sub')).toHaveText('PV forecast unavailable');
  await expect(page.locator('.outlook-value')).toHaveText(['3.3', '5.5']);
  await expect(page.locator('.curtail-value')).toHaveText('Unavailable');
  await expect(page.locator('.hero-trough').filter({ hasText: /^Estimated trough / })).toHaveCount(0);
  await expect(page.locator('.hero-trough').filter({ hasText: /^Predicted low SoC / })).toHaveText('Predicted low SoC unavailable');
});

test('Energy does not revive a retired morning PV forecast', async ({ page }) => {
  await page.clock.install({ time: new Date('2026-09-24T13:00:00-06:00') });
  await openEnergyFixture(page, TARGETS[0], energyAnalyticsFixture(), {
    MPPT60_EnergyFromPV_Today: '8.4',
    Forecast_Prediction_Receipt_JSON: JSON.stringify({
      version: 1, predictionDay: '2026-09-24', issuedAt: '2026-09-24T06:40:29-06:00',
      pvTodayKwh: 5.36, curtailmentHoursToday: 1.5, overnightTroughSocPct: 59,
      thermalAdvisory: 'none|No thermal action needed',
    }),
  });
  await expect(page.locator('.pv-sub')).toHaveText('PV forecast unavailable');
});

test('Energy uses current curtailment energy without a legacy prediction and expires it', async ({ page }) => {
  await page.clock.install({ time: new Date('2026-09-24T07:00:00-06:00') });
  await page.route('**/api/household-energy-observation', route => route.fulfill({
    json: energyForecastFixture('2026-09-24T06:59:00-06:00'),
  }));
  await openEnergyFixture(page, TARGETS[0], energyAnalyticsFixture(), {
    Predicted_Curtailment_Hours: '0', Predicted_SoC_Trough_Tomorrow: '52',
    Forecast_Prediction_Receipt_JSON: 'UNDEF',
  });
  await expect(page.locator('.curtail-value')).toHaveText('3.0 kWh');
  await expect(page.locator('.curtail-cell .tile-label')).toHaveText('Predicted Curtailment · Next 24 Hours');
  await expect(page.locator('.curtail-note')).toHaveText('Current-load estimate · uncalibrated');
  await expect(page.locator('.curtail-bar-fill')).toHaveAttribute('style', /width: 25%/);
  await page.clock.fastForward('15:00');
  await expect(page.locator('.curtail-value')).toHaveText('Unavailable');
  await expect(page.locator('.curtail-bar-fill')).toHaveAttribute('style', /width: 0%/);
});

test('Energy ignores retired pre-dusk estimates without mixing them into current history', async ({ page }) => {
  await page.clock.install({ time: new Date('2026-09-24T18:10:00-06:00') });
  const historyRequests = await openEnergyFixture(page, TARGETS[0], energyAnalyticsFixture(), {
    Forecast_Prediction_Receipt_JSON: JSON.stringify({
      version: 1, predictionDay: '2026-09-24', issuedAt: '2026-09-24T06:40:29-06:00',
      pvTodayKwh: 5.36, curtailmentHoursToday: 1.5, overnightTroughSocPct: 59,
      thermalAdvisory: 'none|No thermal action needed',
    }),
    Forecast_PreDusk_Trough_Receipt_JSON: JSON.stringify({
      version: 1, basis: 'atomic_soc_pre_dusk_v1', predictionDay: '2026-09-24',
      issuedAt: '2026-09-24T17:40:40-06:00', sunsetAt: '2026-09-24T18:56:19-06:00',
      morningIssuedAt: '2026-09-24T06:40:29-06:00',
      socRecordedAt: '2026-09-24T17:40:29-06:00',
      socStreamEpoch: '123e4567-e89b-42d3-a456-426614174000',
      socEvidenceSha256: 'a'.repeat(64),
      socAtIssuePct: 99, overnightDropPct: 19.333, overnightTroughSocPct: 80,
    }),
  });
  await expect(page.locator('.hero-trough').filter({ hasText: /^Estimated trough / })).toHaveCount(0);
  await expect(page.getByText('Battery history', { exact: true })).toHaveCount(1);
  await expect(page.locator('.hero-chart svg text').filter({ hasText: /^Pre-dusk trough$/ })).toHaveCount(0);
  expect(historyRequests.some(url => url.pathname.includes('Predicted_SoC_Trough'))).toBe(false);
  await expect(page.locator('.pv-sub')).toHaveText('PV forecast unavailable');
  // Advancing across the old target window must not revive retired estimates.
  await page.clock.setSystemTime(new Date('2026-09-25T06:40:00-06:00'));
  await page.clock.runFor(31_000);
  await expect(page.locator('.hero-trough').filter({ hasText: /^Estimated trough / })).toHaveCount(0);
  await page.clock.setSystemTime(new Date('2026-09-25T11:00:00-06:00'));
  await page.clock.runFor(31_000);
  await expect(page.locator('.hero-trough').filter({ hasText: /^Estimated trough / })).toHaveCount(0);
  await expect(page.locator('.hero-chart svg text').filter({ hasText: /^Pre-dusk trough$/ })).toHaveCount(0);
});

for (const target of TARGETS) {
  test(`Energy keeps both history plots readable at ${target.name}`, async ({ page }, testInfo) => {
    await openEnergyFixture(page, target);

    const geometry = await page.evaluate(() => {
      const box = (element) => {
        const rect = element.getBoundingClientRect();
        return { top: rect.top, right: rect.right, bottom: rect.bottom, left: rect.left, height: rect.height };
      };
      return {
        grid: box(document.querySelector('.energy-grid')),
        layout: [...document.querySelectorAll('.energy-grid, .energy-grid > .cell, .hero-body, .hero-chart, .hero-footer, .hero-cell .recommendation')].map(element => ({
          className: element.className, ...box(element),
          clientHeight: element.clientHeight, scrollHeight: element.scrollHeight,
        })),
        heroPlot: box(document.querySelector('.hero-chart svg')),
        pvPlot: box(document.querySelector('.pv-chart svg')),
        overflowingCells: [...document.querySelectorAll('.energy-grid > .cell')]
          .filter((cell) => (
            cell.scrollWidth > cell.clientWidth || cell.scrollHeight > cell.clientHeight
          ))
          .map((cell) => cell.className),
      };
    });

    await testInfo.attach('energy-layout.json', { body: JSON.stringify(geometry), contentType: 'application/json' });
    expect(geometry.heroPlot.height).toBeGreaterThanOrEqual(64);
    expect(geometry.pvPlot.height).toBeGreaterThanOrEqual(64);
    expect(geometry.overflowingCells).toEqual([]);
    for (const plot of [geometry.heroPlot, geometry.pvPlot]) {
      expect(plot.left).toBeGreaterThanOrEqual(geometry.grid.left);
      expect(plot.top).toBeGreaterThanOrEqual(geometry.grid.top);
      expect(plot.right).toBeLessThanOrEqual(geometry.grid.right);
      expect(plot.bottom).toBeLessThanOrEqual(geometry.grid.bottom);
    }
  });
}

test('Energy period selection issues a fresh 4-hour history range', async ({ page }) => {
  const historyRequests = await openEnergyFixture(page, TARGETS[0]);
  const hero = page.locator('.hero-chart');
  const requestCount = historyRequests.length;

  await hero.getByRole('button', { name: '4h', exact: true }).click();
  await expect.poll(() => historyRequests.length).toBeGreaterThan(requestCount);
  await expect(hero.getByRole('button', { name: '4h', exact: true })).toHaveAttribute('aria-pressed', 'true');

  const latest = historyRequests.at(-1);
  const start = Date.parse(latest.searchParams.get('starttime'));
  const end = Date.parse(latest.searchParams.get('endtime'));
  expect(end - start).toBe(4 * 60 * 60 * 1000);
});

test('Lenovo Energy shows dated observed and earlier estimated EFC without horizontal overflow', async ({ page }) => {
  const analytics = energyAnalyticsCurrentV3Fixture();
  analytics.lifecycle.highSocHoursAbove90 = 49.6;
  analytics.lifecycle.highSocHoursAbove95 = 32.5;
  await openEnergyFixture(page, TARGETS[0], analytics);
  await expect(page.locator('.analytics-value')).toHaveText('0.43 observed EFC');
  await expect(page.locator('.analytics-through')).toHaveText('since Sep 20 · through Sep 22');
  await expect(page.getByText('Charge cycles', { exact: true })).toBeVisible();
  await expect(page.locator('.vital-value[title*="Not equivalent full cycles"]')).toHaveText('2');
  await expect(page.getByText('BMS remaining', { exact: true })).toBeVisible();
  await expect(page.getByText('Predicted Curtailment · Next 24 Hours', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Open energy analytics details' }).click();
  await expect(page.getByText('Earlier estimated EFC (Jul 19–Sep 19)')).toBeVisible();
  await expect(page.getByText('9.81')).toBeVisible();
  await expect(page.getByText('Observed above 90% SoC')).toBeVisible();
  await expect(page.getByText('Observed above 95% SoC')).toBeVisible();
  const layout = await page.evaluate(() => {
    const panel = document.querySelector('.analytics-panel');
    const compact = document.querySelector('.analytics-compact');
    return { bodyOverflow: document.body.scrollWidth > document.body.clientWidth,
      panelOverflow: panel.scrollWidth > panel.clientWidth,
      compactOverflow: compact.scrollWidth > compact.clientWidth };
  });
  expect(layout).toEqual({ bodyOverflow: false, panelOverflow: false, compactOverflow: false });
});


test("Energy exposes observational analytics detail without adding controls", async ({ page }) => {
  const analytics = energyAnalyticsV2Fixture();
  analytics.battery.status = 'degraded';
  await openEnergyFixture(page, TARGETS[0], analytics);
  await page.getByRole("button", { name: "Open energy analytics details" }).click();
  const dialog = page.getByRole("dialog", { name: "Energy analytics details" });
  await expect(dialog).toBeVisible();
  await expect(dialog.getByRole("heading", { name: "Winter" })).toBeVisible();
  await expect(dialog.getByText('Daily SoC range (DoD)')).toBeVisible();
  await expect(dialog.getByText('16.0 pp')).toBeVisible();
  const dailyRangeValue = dialog.getByText('Daily SoC range (DoD)').locator('..').locator('dd');
  await expect.poll(() => dailyRangeValue.evaluate((element) => element.innerText))
    .toBe('16.0 pp');
  await expect(dialog.getByText('Daily estimated EFC')).toBeVisible();
  await expect(dialog.getByText('0.160', { exact: true })).toBeVisible();
  await expect(dialog.getByText('The latest day is incomplete; daily battery values may change.'))
    .toBeVisible();
  await expect(dialog.locator("form, input, select, textarea")).toHaveCount(0);
  await page.getByRole('button', { name: 'Close energy analytics details' }).click();
  await expect(dialog).toBeHidden();
});

test('Energy renders legacy battery cycle evidence as unavailable', async ({ page }) => {
  await openEnergyFixture(page, TARGETS[0]);
  await page.getByRole('button', { name: 'Open energy analytics details' }).click();
  const dialog = page.getByRole('dialog', { name: 'Energy analytics details' });
  await expect(dialog.getByText('Daily SoC range (DoD)').locator('..').locator('dd'))
    .toHaveText('Unavailable');
  await expect(dialog.getByText('Daily estimated EFC').locator('..').locator('dd'))
    .toHaveText('Unavailable');
});

test('analytics v5 keeps scoped potentials and expires them without a new Item', async ({ page }, testInfo) => {
  const { analyticsV5Fixture, GENERATED_AT_MS } = await import('../fixtures/analyticsV5.js');
  const analytics = analyticsV5Fixture();
  analytics.generatedAt = new Date(GENERATED_AT_MS + 60_000).toISOString();
  await page.clock.install({ time: new Date(GENERATED_AT_MS + 60_000) });
  await openEnergyFixture(page, TARGETS[0], analytics);
  await page.getByRole('button', { name: 'Open energy analytics details' }).click();
  const panel = page.getByRole('dialog', { name: 'Energy analytics details' });
  await expect(panel.getByText('PV potential remaining today', { exact: true })).toBeVisible();
  await expect(panel.getByText('PV potential tomorrow (full day)', { exact: true })).toBeVisible();
  await expect(panel.getByText('PV potential next 24 hours', { exact: true })).toBeVisible();
  await expect(panel.getByText('Modeled captured PV next 24 hours', { exact: true })).toBeVisible();
  await expect(panel.getByText('Experimental component estimate — physical calibration unqualified')).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath('analytics-v5-current.png') });
  await page.clock.fastForward(14 * 60_000);
  await expect(panel.getByText('PV potential next 24 hours', { exact: true })).toHaveCount(0);
  await expect(panel.getByText('Modeled captured PV next 24 hours', { exact: true })).toHaveCount(0);
  await expect(panel.getByText('PV potential remaining today', { exact: true })).toBeVisible();
  await page.clock.fastForward(90_000);
  await expect(panel.getByText('PV potential remaining today', { exact: true })).toHaveCount(0);
  await expect(panel.getByText('12.5 kWh', { exact: true })).toBeVisible();
  await page.setViewportSize({ width: 1280, height: 720 });
  await page.screenshot({ path: testInfo.outputPath('analytics-v5-expired.png') });
});

test('analytics retained Item does not relabel prior-day PV after Denver midnight', async ({ page }) => {
  const { analyticsV5MidnightFixture } = await import('../fixtures/analyticsV5.js');
  const analytics=analyticsV5MidnightFixture('2026-10-25T05:46:00Z','2026-10-25T06:00:00Z','2026-10-26T06:00:00Z');
  await page.clock.install({time:new Date(analytics.generatedAt)});
  await openEnergyFixture(page,TARGETS[0],analytics);
  await page.getByRole('button',{name:'Open energy analytics details'}).click();
  const panel=page.getByRole('dialog',{name:'Energy analytics details'});
  const remaining=panel.getByText('PV potential remaining today',{exact:true}).locator('..').locator('dd');
  const tomorrow=panel.getByText('PV potential tomorrow (full day)',{exact:true}).locator('..').locator('dd');
  await expect(remaining).toHaveText('4.0 kWh');
  await expect(tomorrow).toHaveText('12.0 kWh');
  await page.clock.fastForward(6*60000);
  await expect(remaining).toHaveText('Unavailable');
  await expect(tomorrow).toHaveText('Unavailable');
  await expect(panel.getByText('PV potential next 24 hours',{exact:true}).locator('..').locator('dd')).toHaveText('15.0 kWh');
  await expect(panel.getByText('12.5 kWh',{exact:true})).toBeVisible();
});

for (const target of TARGETS) test(`shared analytics v6 geometry and expiry ${target.name}`, async ({page},testInfo)=>{
  const fixture=JSON.parse(readFileSync(new URL('../fixtures/shared-analytics-projection.json',import.meta.url),'utf8'));
  const original=JSON.parse(fixture.projection),analytics=energyAnalyticsV4Fixture();
  analytics.schema='earthship-energy-ui/v6';analytics.generatedAt=original.published_at;
  analytics.forecast={schema:'earthship-shared-analytics-forecast/v1',status:'current',reason:null,projection:fixture.projection};
  await page.clock.install({time:new Date(original.published_at)});
  await openEnergyFixture(page,target,analytics);
  await page.getByRole('button',{name:'Open energy analytics details'}).click();
  const panel=page.getByRole('dialog',{name:'Energy analytics details'});
  await expect(panel.getByText('Predicted low SoC',{exact:true})).toBeVisible();
  await panel.getByText('Forecast references',{exact:true}).click();
  await expect(panel.getByText(original.state_id,{exact:true})).toBeVisible();
  const geometry=await panel.evaluate(el=>({viewport:innerWidth,documentWidth:document.documentElement.scrollWidth,width:el.clientWidth,contentWidth:el.scrollWidth}));
  expect(geometry.documentWidth).toBeLessThanOrEqual(geometry.viewport+1);
  expect(geometry.contentWidth).toBeLessThanOrEqual(geometry.width+1);
  await page.screenshot({path:testInfo.outputPath(`shared-analytics-${target.name}.png`)});
  await page.clock.fastForward(16*60000);
  await expect(panel.getByText('Predicted low SoC',{exact:true})).toHaveCount(0);
  await expect(panel.getByText(original.state_id,{exact:true})).toBeVisible();
  await expect(panel.getByText('12.5 kWh',{exact:true})).toBeVisible();
  await page.screenshot({path:testInfo.outputPath(`shared-analytics-${target.name}-expired.png`)});
});
