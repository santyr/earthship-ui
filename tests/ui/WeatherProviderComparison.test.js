// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, within } from '@testing-library/svelte';
import { tick } from 'svelte';
import { afterEach, expect, it, vi } from 'vitest';
vi.mock('svelte', async () => import('../../node_modules/svelte/src/index-client.js'));
const scopes = vi.hoisted(() => new Map());
vi.mock('../../src/lib/presentation/state.js', async () => {
  const { writable } = await import('svelte/store');
  return { presentationScope(name) {
    if (!scopes.has(name)) scopes.set(name, writable({ snapshot: null }));
    return scopes.get(name);
  } };
});
import Weather from '../../src/screens/Weather.svelte';
import fixture from '../fixtures/weathernext-shadow-v2.json';
import { COMPARISON_ITEMS, prepareForecastComparison } from '../../src/server/presentation/forecastComparison.js';

afterEach(() => { cleanup(); scopes.clear(); });
it('shows a read-only comparison when the prepared projection arrives after initial load', async () => {
  render(Weather);
  const status = { status: 'ready', heading: '10-Day Forecast', showComparison: true };
  scopes.get('forecast-daily').set({ snapshot: { data: { status, days: [] } } });
  expect(screen.queryByRole('button', { name: /Local correction/ })).toBeNull();

  const raw = JSON.stringify(fixture);
  const states = Object.fromEntries(COMPARISON_ITEMS.map(item => [item, raw]));
  const snapshot = prepareForecastComparison(states, { nowMs: Date.parse('2026-01-01T00:31:00Z') });
  scopes.get('forecast-comparison').set({ snapshot });
  await tick();
  await fireEvent.click(screen.getByRole('button', { name:/Local correction/ }));
  const dialog=screen.getByRole('dialog');
  expect(within(dialog).getByText('Raw WeatherNext')).toBeTruthy();
  expect(within(dialog).getByText('Shadow — not controlling equipment')).toBeTruthy();
  expect(within(dialog).queryByRole('button', { name:/apply|actuate|run/i })).toBeNull();
});
