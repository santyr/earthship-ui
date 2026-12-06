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
    await expect(page.locator('.pressure-cell')).toContainText('3h trend unavailable');

    await publishPreparedScope(page, 'front-house-temperature', null);
    await expect(reading).toContainText('Unavailable');
    await expect(reading).not.toContainText('45.7 °F');
  } finally {
    await server.close();
  }
});
