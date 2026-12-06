// @vitest-environment jsdom
import '@testing-library/jest-dom/vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('svelte', async () => import(
  '../../node_modules/svelte/src/index-client.js'
));

const mocks = vi.hoisted(() => ({
  navigate: vi.fn(),
}));

const scopes = vi.hoisted(() => new Map());

vi.mock('../../src/routes.js', async () => {
  const { writable } = await import('svelte/store');
  return {
    currentRoute: writable('home'),
    navigate: mocks.navigate,
  };
});

vi.mock('../../src/lib/presentation/state.js', async () => {
  const { writable } = await import('svelte/store');
  function presentationScope(name) {
    if (!scopes.has(name)) scopes.set(name, writable({ snapshot: null }));
    return scopes.get(name);
  }
  return { presentationScope, presentationScopeWithLegacy: presentationScope };
});

import Header from '../../src/lib/ui/Header.svelte';
import Clock from '../../src/lib/ui/Clock.svelte';
import { currentRoute } from '../../src/routes.js';
import { tick } from 'svelte';

import { prepareClock } from '../../src/server/presentation/clock.js';

const beforeMidnight = Date.parse('2026-10-27T05:59:59Z');
const offline = { id: 'connection-offline', dedupeKey: 'connection-offline', severity: 'critical',
  shortText: 'openHAB offline', fullText: 'openHAB offline', route: null, activeSince: 10 };
const batteryMissing = { id: 'battery-missing', dedupeKey: 'battery-missing', severity: 'warning',
  shortText: 'Battery missing', fullText: 'The battery-management device is not present.', route: 'energy', activeSince: 11 };
const criticalSoc = { id: 'soc-critical', dedupeKey: 'soc-critical', severity: 'critical',
  shortText: 'Battery SoC critical', fullText: 'Battery SoC critical', route: 'energy', activeSince: 12 };

function scope(name, data) {
  scopes.get(name).set({ snapshot: data ? { data } : null });
}
function alerts(...ordered) {
  const [winner = null] = ordered;
  const additionalCount = Math.max(0, ordered.length - 1);
  const state = { winner, ordered, additionalCount, politeText: winner?.shortText ?? 'No active alerts',
    additionalLabel: 'Show ' + additionalCount + ' additional alert' };
  scope('telemetry-alerts', { full: state, withoutFreshness: state });
}
async function renderHeader() {
  const view = render(Header);
  scope('connection-status', { label: 'openHAB connection: live' });
  scope('clock', prepareClock(beforeMidnight).data);
  alerts();
  await tick();
  return view;
}

describe('Header alerts UI', () => {
  beforeEach(() => {
    mocks.navigate.mockReset();
    currentRoute.set('home');
    scopes.clear();
  });

  afterEach(cleanup);

  it('is visually blank with an accessible status when no alerts are active', async () => {
    const { container } = await renderHeader();

    expect(screen.getByText('No active alerts')).toHaveClass('sr-only');
    expect(container.querySelector('[data-header-alert-winner]')).toBeNull();
    expect(screen.getByRole('img', { name: 'openHAB connection: live' })).toHaveTextContent('');
  });

  it('shows a winner plus count and opens the compact full list for a global alert', async () => {
    await renderHeader();
    alerts(offline, batteryMissing);
    await tick();

    const winner = screen.getByRole('button', { name: /openHAB offline/i });
    expect(winner).toHaveAttribute('data-header-alert-winner');
    expect(screen.getByRole('button', { name: /show 1 additional alert/i })).toHaveTextContent('+1');
    await fireEvent.click(winner);

    const list = screen.getByRole('dialog', { name: 'Active alerts' });
    expect(list).toHaveTextContent('openHAB offline');
    expect(list).toHaveTextContent('The battery-management device is not present.');
    expect(list.querySelectorAll('[data-alert-list-item]')).toHaveLength(2);
  });

  it('navigates a routed winner and never wraps the fixed-height header', async () => {
    const { container } = await renderHeader();
    alerts(criticalSoc);
    await tick();

    await fireEvent.click(screen.getByRole('button', { name: /Battery SoC critical/i }));
    expect(mocks.navigate).toHaveBeenCalledWith('energy');
    expect(getComputedStyle(container.querySelector('.header')).height).toBe('44px');
    expect(
      getComputedStyle(container.querySelector('[data-header-alerts]')).whiteSpace,
    ).toBe('nowrap');
  });

  it('announces only newly entered offline or critical transitions assertively', async () => {
    const { container } = await renderHeader();
    const assertive = container.querySelector('[aria-live="assertive"]');
    expect(assertive).toHaveTextContent('');
    alerts(batteryMissing);
    await tick();
    expect(assertive).toHaveTextContent('');
    alerts(offline);
    await tick();
    expect(assertive).toHaveTextContent('openHAB offline');
    alerts({ ...offline });
    await tick();
    expect(assertive).toHaveTextContent('openHAB offline');
    scope('telemetry-alerts', null);
    await tick();
    expect(assertive).toHaveTextContent('');
    expect(container.querySelector('[aria-live="polite"]')).toHaveTextContent('Alerts unavailable');
  });
  it('keeps only the date in Home header and restores compact time on another route', async () => {
    const { container } = await renderHeader();
    const date = prepareClock(beforeMidnight).data.dateText;
    expect(container.querySelector('.clock')).toHaveTextContent(date);
    expect(container.querySelector('.time')).toBeNull();

    currentRoute.set('energy');
    await tick();
    expect(container.querySelector('.time')).toHaveTextContent(/\d{1,2}:\d{2} [AP]M/);
    expect(container.querySelector('.date')).toHaveTextContent(date);

    currentRoute.set('home');
    await tick();
    expect(container.querySelector('.time')).toBeNull();
    expect(container.querySelectorAll('.date')).toHaveLength(1);
  });

  it('renders the server midnight transition without a browser timer', async () => {
    vi.useFakeTimers();
    try {
      const baseline = vi.getTimerCount();
      const view = render(Clock, { showTime: false });
      scope('clock', prepareClock(beforeMidnight).data);
      await tick();
      const oldDate = view.container.querySelector('.date').textContent;
      expect(view.container.querySelector('.time')).toBeNull();
      scope('clock', prepareClock(beforeMidnight + 1000).data);
      await tick();
      expect(view.container.querySelector('.date').textContent).not.toBe(oldDate);
      await view.rerender({ showTime: true, showDate: false });
      expect(view.container.querySelector('.date')).toBeNull();
      expect(view.container.querySelector('.time')).toHaveTextContent('12:00 AM');
      expect(vi.getTimerCount()).toBe(baseline);
      view.unmount();
    } finally {
      vi.useRealTimers();
    }
  });
});
