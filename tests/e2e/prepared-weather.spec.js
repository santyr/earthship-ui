import { expect, test } from './fixture-test.js';
import { createServer } from './fixture-server.js';
import { installPreparedStream, publishPreparedScope } from './prepared-stream-fixture.js';

test('Weather renders the independent prepared temperature and withdraws it on outage', async ({ page }) => {
  const server = await createServer({ root: process.cwd(), logLevel: 'error' });
  await server.listen();
  try {
    await installPreparedStream(page, { 'front-house-temperature': { temperatureLabel: '45.7 °F' } });
    await page.goto(server.resolvedUrls.local[0] + '#/weather');
    const reading = page.locator('.front-temperature');
    await expect(reading).toContainText('Front of house · T-Echo 1');
    await expect(reading).toContainText('45.7 °F');
    await expectDistinctReadings(page);
    await expect(page.locator('.pressure-cell')).toContainText('3h trend unavailable');

    await publishPreparedScope(page, 'front-house-temperature', null);
    await expect(reading).toContainText('Unavailable');
    await expect(reading).not.toContainText('45.7 °F');
    await expectDistinctReadings(page);
  } finally {
    await server.close();
  }
});

async function expectDistinctReadings(page) {
  for (const [width, height] of [[1280, 720], [1340, 800]]) {
    await page.setViewportSize({ width, height });
    const status = page.locator('.current-body [data-station-status="unavailable"]');
    await expect(status).toContainText('Local weather station unavailable');
    const { gaps, fits } = await page.locator('.current-body').evaluate(container => {
      const [main, front, station] = ['.cur-main', '.front-temperature', '.station-status']
        .map(selector => container.querySelector(selector).getBoundingClientRect());
      return { gaps: [front.left - main.right, station.left - front.right],
        fits: station.right <= container.getBoundingClientRect().right + 1
          && container.scrollWidth <= container.clientWidth + 1 };
    });
    expect(Math.min(...gaps)).toBeGreaterThanOrEqual(12);
    expect(fits).toBe(true);
  }
}
