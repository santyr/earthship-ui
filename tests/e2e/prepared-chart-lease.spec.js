import { expect, test } from './fixture-test.js';
import { createServer } from './fixture-server.js';
import { installPreparedStream } from './prepared-stream-fixture.js';
import { prepareHistoryChart } from '../../src/server/presentation/historyChart.js';

const chart = 'energy-battery';
const nowMs = Date.parse('2026-12-06T14:00:00Z');

for (const fault of ['transport outage', 'invalid lease']) {
  test(`prepared history handles a refresh ${fault}`, async ({ page }) => {
    const server = await createServer({ root: process.cwd(), logLevel: 'error' });
    await server.listen();
    try {
      await installPreparedStream(page, {});
      await page.clock.install({ time: new Date(nowMs) });
      let requests = 0;
      await page.route('**/api/charts/v1/inline?*', route => {
        const params = new URL(route.request().url()).searchParams;
        if (params.get('chart') !== chart) return route.fallback();
        requests++;
        if (requests > 1 && fault === 'transport outage') {
          return route.fulfill({ status: 503, json: { status: 'unavailable' } });
        }
        const width = Number(params.get('width'));
        const data = prepareHistoryChart({ nowMs, widthPx: width,
          series: [{ name: 'BMS_SOC', label: 'SoC' }],
          pointsPerSeries: [[{ time: nowMs - 3600000, state: 50 }, { time: nowMs, state: 53 }]],
        });
        return route.fulfill({ headers: { 'X-Earthship-Chart-Lease-Ms': requests === 1 ? '30000' : '0' },
          json: { schema: 'earthship-inline-history/v1', chart, width,
            hours: Number(params.get('hours')), displayId: 'a'.repeat(64), data: { ...data, state: 'ready' } },
        });
      });
      await page.goto(server.resolvedUrls.local[0] + '#/energy');
      const history = page.locator('.hero-chart');
      const plot = history.locator('.hc-canvas svg');
      await expect(plot).toBeVisible();
      await page.clock.runFor(15400);
      await expect.poll(() => requests).toBeGreaterThanOrEqual(2);
      if (fault === 'transport outage') {
        await expect(plot).toBeVisible();
        await expect(history.getByText('History unavailable')).toHaveCount(0);
        await page.clock.runFor(15000);
      }
      await expect(history.getByRole('status')).toHaveText('History unavailable');
      await expect(plot).toHaveCount(0);
    } finally {
      await server.close();
    }
  });
}
