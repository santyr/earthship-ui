// @vitest-environment jsdom
import { cleanup, render, screen } from '@testing-library/svelte';
import { tick } from 'svelte';
import { writable } from 'svelte/store';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('svelte', async () => import('../../node_modules/svelte/src/index-client.js'));
const scopes = vi.hoisted(() => new Map());
vi.mock('../../src/lib/presentation/state.js', () => ({
  presentationScope(name) {
    if (!scopes.has(name)) scopes.set(name, writable({ snapshot: null }));
    return scopes.get(name);
  },
}));
vi.mock('../../src/lib/charts/loadEcharts.js', () => ({
  getEcharts: async () => ({ init: () => ({ dispose() {}, resize() {}, setOption() {} }) }),
}));

import Weather from '../../src/screens/Weather.svelte';
import { prepareDailyForecastDays } from '../../src/server/presentation/dailyForecast.js';
import { prepareHourlyForecast } from '../../src/server/presentation/hourlyForecast.js';

const days = prepareDailyForecastDays(Array.from({ length: 10 }, (_, index) => ({
  date: '2026-07-' + (18 + index),
  label: index === 0 ? 'Today' : 'Day ' + (index + 1),
  summary: { highF: 82.5 + index, lowF: 41 + index, precipPct: index * 5, weatherCode: 1, pvKwh: null },
  hours: [],
})));
const hourly = prepareHourlyForecast(Array.from({ length: 14 }, (_, index) => ({
  h: String(index + 8), t: 67.2 + index, c: 10, isDay: true, a: index === 0 ? 0.02 : 0, windMph: 9,
})));

function publish(scope, data, status = 'ready') {
  scopes.get(scope).set({ snapshot: data ? { status, data } : null });
}
function publishDaily(status = 'ready', extra = {}) {
  publish('forecast-daily', {
    status: { status, heading: '10-Day Forecast', ...extra }, days,
    lastForecastLabel: 'Showing last available forecast',
    lastForecastTitle: 'Originally issued July 18 at noon',
  }, status);
}

beforeEach(() => scopes.clear());
afterEach(cleanup);

describe('Weather observations and forecasts', () => {
  it('shows prepared station and front-of-house temperatures and omits retired AQI', async () => {
    const { container } = render(Weather);
    publish('station-status', { display: { outdoorTemperature: '72°F', airQuality: 'Hazardous' } });
    publish('front-house-temperature', { temperatureLabel: '70°F' });
    await tick();
    expect(container.querySelector('.cur-temp')?.textContent).toContain('72°F');
    expect(container.querySelector('.front-temperature')?.textContent).toContain('T-Echo 1');
    expect(container.querySelector('.front-temperature')?.textContent).toContain('70°F');
    expect(container.querySelector('.aqi-body')).toBeNull();
    expect(screen.queryByText('Hazardous')).toBeNull();
  });

  it('renders ten prepared forecast days and retains their corrected temperatures', async () => {
    const { container } = render(Weather);
    publishDaily();
    await tick();
    expect(container.querySelector('[data-forecast-variant="weather"]')).toBeTruthy();
    expect(container.querySelectorAll('[data-forecast-day]')).toHaveLength(10);
    expect(screen.getByRole('button', { name: /Today.*high 83 degrees.*low 41 degrees/i })).toBeTruthy();
  });

  it('renders the prepared 14 hourly rows with wind and measurable rain', async () => {
    const { container } = render(Weather);
    publishDaily();
    publish('forecast-hourly', hourly);
    await tick();
    expect(container.querySelectorAll('.hourly-cell .hs-icon-col')).toHaveLength(14);
    expect(container.querySelectorAll('.hourly-cell .hs-wind')).toHaveLength(14);
    expect(screen.getByTestId('hour-rain-amount').textContent).toBe('0.02″');
  });

  it('labels the last available daily and hourly forecasts when both are stale', async () => {
    const { container } = render(Weather);
    publishDaily('stale');
    publish('forecast-hourly', hourly, 'stale');
    await tick();
    expect(screen.getByText('Showing last available forecast').title).toBe('Originally issued July 18 at noon');
    expect(screen.getByText('Last hourly forecast')).toBeTruthy();
    expect(container.querySelectorAll('[data-forecast-day]')).toHaveLength(10);
    expect(container.querySelectorAll('.hourly-cell .hs-icon-col')).toHaveLength(14);
  });

  it('clears forecast rows when the prepared subscriptions withdraw their snapshots', async () => {
    const { container } = render(Weather);
    publishDaily();
    publish('forecast-hourly', hourly);
    await tick();
    expect(container.querySelectorAll('[data-forecast-day]')).toHaveLength(10);
    publish('forecast-daily', null);
    publish('forecast-hourly', null);
    await tick();
    expect(container.querySelectorAll('[data-forecast-day], .hourly-cell .hs-icon-col')).toHaveLength(0);
    expect(screen.getAllByText('Forecast unavailable')).toHaveLength(2);
  });

  it.each([false, true])('shows provider comparison only when enabled (%s)', async showComparison => {
    render(Weather);
    publishDaily('ready', { showComparison });
    publish('forecast-comparison', { visible: true, entryLabel: 'Local correction · shadow' });
    await tick();
    expect(Boolean(screen.queryByRole('button', { name: /Local correction/ }))).toBe(showComparison);
  });
});
