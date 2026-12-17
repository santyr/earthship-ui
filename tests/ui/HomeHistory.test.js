// @vitest-environment jsdom
import { cleanup, render, waitFor } from '@testing-library/svelte';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { writable } from 'svelte/store';

vi.mock('svelte', async () => import('../../node_modules/svelte/src/index-client.js'));
const mocks = vi.hoisted(() => ({ charts: [], scopes: new Map(), stop: vi.fn() }));
vi.mock('../../src/lib/charts/loadEcharts.js', () => ({
  getEcharts: async () => ({ init: element => {
    const chart = { element, setOption: vi.fn(), resize() {}, dispose: vi.fn() };
    mocks.charts.push(chart);
    return chart;
  } }),
}));
vi.mock('../../src/lib/presentation/state.js', () => {
  function presentationScope(name) {
    if (!mocks.scopes.has(name)) mocks.scopes.set(name, writable({ snapshot: null }));
    return {
      subscribe(listener) {
        const unsubscribe = mocks.scopes.get(name).subscribe(listener);
        return () => { unsubscribe(); mocks.stop(name); };
      },
    };
  }
  return { presentationScope, presentationScopeWithLegacy: presentationScope };
});
import Home from '../../src/screens/Home.svelte';

const parents = ['.outdoor-spark', '.battery-spark', '.baro-spark'];
const view = value => ({ displayId: String(value), points: [[1000, value], [2000, value]] });
function publish(name, data) {
  mocks.scopes.get(name).set({ snapshot: data ? { data } : null });
}
function publishSparks(value) {
  publish('home-sparklines', { history: { outdoorSpark: view(value), pressureSpark: view(value) } });
  publish('home-metrics', { battery: { spark: view(value) } });
}
function chartFor(parent) {
  return mocks.charts.findLast(chart => chart.element.closest(parent));
}
function expectValue(value) {
  for (const parent of parents) {
    expect(chartFor(parent)?.setOption.mock.lastCall?.[0].series[0].data.at(-1)).toEqual([2000, value]);
  }
}

beforeEach(() => {
  vi.spyOn(document, 'hidden', 'get').mockReturnValue(false);
  mocks.charts.length = 0;
  mocks.scopes.clear();
  mocks.stop.mockClear();
});
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

it('renders delayed server snapshots and updates all three prepared sparkline values', async () => {
  render(Home);
  expect(mocks.charts).toHaveLength(0);
  publishSparks(24);
  await waitFor(() => expectValue(24));
  publishSparks(44);
  await waitFor(() => expectValue(44));
});

it('withdraws expired history and restores the sparklines from a new snapshot', async () => {
  render(Home);
  publishSparks(24);
  await waitFor(() => expectValue(24));
  const oldCharts = [...mocks.charts];
  publish('home-sparklines', null);
  publish('home-metrics', null);
  await waitFor(() => oldCharts.forEach(chart => {
    expect(chart.setOption.mock.lastCall[0].series.map(series => series.data)).toEqual([[], []]);
  }));
  publishSparks(70);
  await waitFor(() => expectValue(70));
});

it('releases subscriptions and chart instances on navigation', async () => {
  const mounted = render(Home);
  publishSparks(24);
  await waitFor(() => expectValue(24));
  const oldCharts = [...mocks.charts];
  const calls = oldCharts.map(chart => chart.setOption.mock.calls.length);
  mounted.unmount();
  expect(mocks.stop).toHaveBeenCalledWith('home-sparklines');
  expect(mocks.stop).toHaveBeenCalledWith('home-metrics');
  publishSparks(99);
  oldCharts.forEach((chart, index) => {
    expect(chart.dispose).toHaveBeenCalledOnce();
    expect(chart.setOption).toHaveBeenCalledTimes(calls[index]);
  });
});
