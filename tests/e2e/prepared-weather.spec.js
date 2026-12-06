import { expect, test } from './fixture-test.js';
import { createServer } from './fixture-server.js';

test('Weather renders the independent prepared temperature and withdraws it on outage', async ({ page }) => {
  const server = await createServer({ root: process.cwd(), logLevel: 'error' });
  await server.listen();
  try {
    await page.addInitScript(() => {
      const send = (source, scope, revision, data) => {
        source.dispatchEvent(new MessageEvent('presentation', { data: JSON.stringify({
          schema: 'earthship-presentation/v1', scope, epoch: 'weather-fixture', revision,
          status: data === null ? 'unavailable' : 'available', data,
        }) }));
      };

      window.EventSource = class extends EventTarget {
        constructor(url) {
          super();
          const parsed = new URL(url, location.origin);
          const scopes = (parsed.searchParams.get('scopes') ??
            parsed.pathname.match(/\/v1\/([^/]+)\/events$/)?.[1] ?? '').split(',').filter(Boolean);
          this.scopes = scopes;
          window.weatherFixtureSources ??= [];
          window.weatherFixtureSources.push(this);
          queueMicrotask(() => {
            if (this.closed) return;
            for (const scope of scopes) {
              send(this, scope, 1, scope === 'front-house-temperature' ? { temperatureLabel: '45.7 °F' } : null);
            }
          });
        }
        close() { this.closed = true; }
      };

      window.weatherFixtureOutage = () => {
        for (const source of window.weatherFixtureSources) {
          if (!source.closed && source.scopes.includes('front-house-temperature')) {
            send(source, 'front-house-temperature', 2, null);
          }
        }
      };
    });
    await page.goto(server.resolvedUrls.local[0] + '#/weather');
    const reading = page.locator('.front-temperature');
    await expect(reading).toContainText('Front of house · T-Echo 1');
    await expect(reading).toContainText('45.7 °F');
    await expect(page.locator('.pressure-cell')).toContainText('3h trend unavailable');

    await page.evaluate(() => window.weatherFixtureOutage());
    await expect(reading).toContainText('Unavailable');
    await expect(reading).not.toContainText('45.7 °F');
  } finally {
    await server.close();
  }
});
