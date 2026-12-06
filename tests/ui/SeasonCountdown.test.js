// @vitest-environment jsdom
import '@testing-library/jest-dom/vitest';
import { cleanup, render, screen } from '@testing-library/svelte';
import { tick } from 'svelte';
import { afterEach, expect, it, vi } from 'vitest';

vi.mock('svelte', async () => import('../../node_modules/svelte/src/index-client.js'));
vi.mock('../../src/lib/presentation/state.js', async () => {
  const { writable } = await import('svelte/store');
  const scope = writable({ snapshot: null });
  return { presentationScope: () => scope };
});

import { presentationScope } from '../../src/lib/presentation/state.js';
import { prepareAstronomy } from '../../src/server/presentation/astronomy.js';
import SeasonCountdown from '../../src/lib/ui/SeasonCountdown.svelte';

const scope = presentationScope('astronomy');
function publish(days, observedAt, nowMs = observedAt) {
  const states = { Sun_TimeLeft: days + ' d', Sun_NextSeason: 'WINTER' };
  const evidence = Object.fromEntries(Object.entries(states).map(([item, state]) =>
    [item, { available: true, lastKnown: observedAt, state }]));
  scope.set({ snapshot: prepareAstronomy({ states, evidence, sunOnline: true, connected: true }, { nowMs }) });
}
afterEach(() => { cleanup(); scope.set({ snapshot: null }); vi.useRealTimers(); });

it('renders the next prepared label immediately after a server publication', async () => {
  const now = Date.parse('2026-10-12T16:00:00Z');
  publish(2, now);
  render(SeasonCountdown);
  expect(screen.getByText('2 days until Winter ❄️')).toBeInTheDocument();
  publish(1, now + 5_000);
  await tick();
  expect(screen.getByText('1 day until Winter ❄️')).toBeInTheDocument();
});

it('shows native whole days and withdraws old evidence after Denver midnight', async () => {
  vi.useFakeTimers();
  const recordedAt = Date.parse('2026-10-13T05:59:45Z');
  const initialTimers = vi.getTimerCount();
  publish(0, recordedAt);
  const view = render(SeasonCountdown);
  expect(screen.getByText('less than 1 day until Winter ❄️')).toBeInTheDocument();
  publish(0, recordedAt, recordedAt + 30_000);
  await tick();
  expect(screen.getByText('Season unavailable')).toBeInTheDocument();
  view.unmount();
  expect(vi.getTimerCount()).toBe(initialTimers);
});
