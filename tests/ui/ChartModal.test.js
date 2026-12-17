// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/svelte';
import { flushSync } from 'svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('svelte', async () => import('../../node_modules/svelte/src/index-client.js'));

const mocks = vi.hoisted(() => {
  const chart = { dispose: vi.fn(), resize: vi.fn(), setOption: vi.fn() };
  return { chart, init: vi.fn(() => chart), fetch: vi.fn() };
});

vi.mock('../../src/lib/charts/loadEcharts.js', () => ({
  getEcharts: async () => ({ init: mocks.init }),
}));
vi.mock('../../src/lib/presentation/chartTransport.js', async importOriginal => ({
  ...await importOriginal(), fetchPreparedChart: mocks.fetch,
}));

import ChartModal from '../../src/lib/ui/ChartModal.svelte';
import { closeChart, openChart } from '../../src/lib/ui/chartStore.js';
import { prepareHistoryChart } from '../../src/server/presentation/historyChart.js';
import { prepareBitcoinChart } from '../../src/server/presentation/bitcoinChart.js';

const nowMs = Date.parse('2026-11-01T09:30:00Z');
const series = [{ name: 'AmbientWeatherWS2902A_WeatherDataWs2902a_Temperature',
  label: 'Outdoor', markers: ['min', 'max'], markerUnit: '°' }];
const points = [{ time: nowMs - 7200000, state: 55 }, { time: nowMs - 1000, state: 70 }];
const prices = [{ time: nowMs - 7200000, state: 63000 }, { time: nowMs - 1000, state: 65000 },
  { time: nowMs - 1800000, state: 'invalid' }];

function reply(chart = 'outdoor', hours = 24, overrides = {}) {
  const prepared = chart === 'bitcoin'
    ? prepareBitcoinChart({ rows: prices, hours, nowMs })
    : prepareHistoryChart({ nowMs, widthPx: 640, series, pointsPerSeries: [points] });
  return { displayId: chart + ':' + hours, leaseMs: 30000, data: {
    ...prepared, title: chart === 'bitcoin' ? 'Bitcoin (USD)' : 'Outdoor',
    state: 'ready', description: prepared.candleDescription || prepared.extremaDescription,
    ...overrides,
  } };
}

const load = () => vi.advanceTimersByTimeAsync(0);
const description = () => document.getElementById(screen.getByRole('dialog').getAttribute('aria-describedby'));
const setOption = () => mocks.chart.setOption.mock.calls.at(-1)?.[0];
function open(chart = 'outdoor', initialHours = 24) {
  openChart({ chart, initialHours });
}
function select(label) {
  return fireEvent.click(screen.getByRole('button', { name: label }));
}

describe('ChartModal prepared history', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.clearAllMocks();
    mocks.chart.setOption.mockReset();
    mocks.fetch.mockReset().mockImplementation(async ({ chart, hours }) => reply(chart, hours));
    vi.stubGlobal('ResizeObserver', class { observe() {} disconnect() {} });
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(640);
    Object.defineProperty(document, 'hidden', { configurable: true, value: false });
  });

  afterEach(() => {
    closeChart();
    cleanup();
    delete document.hidden;
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    vi.useRealTimers();
  });

  it('requests only a prepared modal chart for the selected period', async () => {
    render(ChartModal);
    open();
    await load();
    expect(mocks.fetch).toHaveBeenCalledExactlyOnceWith(expect.objectContaining(
      { chart: 'outdoor', kind: 'modal', hours: 24, width: 640 }));
    await select('7d');
    await load();
    expect(mocks.fetch).toHaveBeenCalledTimes(2);
    expect(mocks.fetch).toHaveBeenLastCalledWith(expect.objectContaining({ chart: 'outdoor', hours: 168 }));
    expect(screen.getByRole('button', { name: '7d' }).getAttribute('aria-pressed')).toBe('true');
    expect(screen.getByRole('button', { name: '24h' }).getAttribute('aria-pressed')).toBe('false');
  });

  it('aborts the superseded request and ignores its eventual result', async () => {
    let resolveFirst;
    mocks.fetch.mockImplementationOnce(() => new Promise(resolve => { resolveFirst = resolve; }));
    render(ChartModal);
    open();
    await load();
    const signal = mocks.fetch.mock.calls[0][0].signal;
    await select('7d');
    await load();
    expect(signal.aborted).toBe(true);
    resolveFirst(reply('outdoor', 24, { description: 'Superseded history' }));
    await load();
    expect(description().textContent).toContain('High 70°');
    expect(description().textContent).not.toContain('Superseded history');
    expect(mocks.chart.setOption).toHaveBeenCalledTimes(1);
  });

  it('cleans up the in-flight request and uses the newest intent on reopen', async () => {
    mocks.fetch.mockImplementationOnce(() => new Promise(() => {}));
    render(ChartModal);
    open();
    await load();
    closeChart();
    flushSync();
    expect(mocks.fetch.mock.calls[0][0].signal.aborted).toBe(true);
    open('bitcoin', 168);
    await load();
    expect(mocks.fetch).toHaveBeenCalledTimes(2);
    expect(mocks.fetch).toHaveBeenLastCalledWith(expect.objectContaining({ chart: 'bitcoin', hours: 168 }));
    expect(screen.getByRole('dialog', { name: 'Bitcoin (USD)' })).toBeTruthy();
  });

  it('labels the dialog, traps focus and restores the opener on Escape', async () => {
    const opener = document.createElement('button');
    document.body.append(opener);
    try {
      opener.focus();
      render(ChartModal);
      open();
      await load();
      const dialog = screen.getByRole('dialog', { name: 'Outdoor' });
      expect(dialog.getAttribute('aria-describedby')).toBe(description().id);
      expect(document.activeElement).toBe(screen.getByRole('button', { name: '24h' }));
      const close = screen.getByRole('button', { name: 'Close chart' });
      close.focus();
      await fireEvent.keyDown(dialog, { key: 'Tab', shiftKey: true });
      expect(document.activeElement).toBe(screen.getByRole('button', { name: '30d' }));
      await fireEvent.keyDown(dialog, { key: 'Tab' });
      expect(document.activeElement).toBe(close);
      await fireEvent.keyDown(dialog, { key: 'Escape' });
      await load();
      expect(screen.queryByRole('dialog')).toBeNull();
      expect(document.activeElement).toBe(opener);
      expect(mocks.chart.dispose).toHaveBeenCalledTimes(1);
    } finally {
      opener.remove();
    }
  });

  it('refreshes at the prepared lease cadence and stops after closing', async () => {
    render(ChartModal);
    open();
    await load();
    await vi.advanceTimersByTimeAsync(15000);
    expect(mocks.fetch).toHaveBeenCalledTimes(2);
    expect(mocks.chart.setOption).toHaveBeenCalledTimes(1);
    closeChart();
    await load();
    await vi.advanceTimersByTimeAsync(35000);
    expect(mocks.fetch).toHaveBeenCalledTimes(2);
  });

  it('renders partial data with the server-provided timeout explanation', async () => {
    mocks.fetch.mockResolvedValue(reply('outdoor', 24,
      { state: 'partial-error', errorsLabel: 'Outdoor humidity and pressure history timed out' }));
    render(ChartModal);
    open();
    await load();
    expect(screen.getByRole('status').textContent).toBe('Outdoor humidity and pressure history timed out');
    expect(mocks.chart.setOption).toHaveBeenCalledTimes(1);
  });

  it.each([['empty', 'No data'], ['error', 'History unavailable']])(
    'distinguishes the server %s state', async (state, label) => {
      mocks.fetch.mockResolvedValue(reply('outdoor', 24, { state, description: label }));
      render(ChartModal);
      open();
      await load();
      expect(screen.getByRole('status').textContent).toBe(label);
      expect(description().textContent).toBe(label);
      expect(mocks.init).not.toHaveBeenCalled();
    });

  it('clears old extrema while a different period is loading', async () => {
    render(ChartModal);
    open();
    await load();
    expect(description().textContent).toContain('High 70°');
    mocks.fetch.mockImplementationOnce(() => new Promise(() => {}));
    await select('7d');
    await load();
    expect(description().textContent).not.toContain('High 70°');
    expect(screen.getByRole('status').textContent).toBe('Loading…');
  });

  it('does not announce extrema when the renderer throws', async () => {
    mocks.chart.setOption.mockImplementationOnce(() => { throw Error('renderer failure'); });
    render(ChartModal);
    open();
    await load();
    expect(description().textContent).not.toContain('High 70°');
    expect(screen.getByRole('status').textContent).toBe('History unavailable');
    expect(mocks.chart.dispose).toHaveBeenCalledTimes(1);
  });

  it.each([['4h', 4], ['24h', 24], ['7d', 168], ['30d', 720]])(
    'renders the server Bitcoin option and accessible summary for %s', async (label, hours) => {
      render(ChartModal);
      open('bitcoin', hours);
      await load();
      const expected = reply('bitcoin', hours);
      expect(screen.getByRole('button', { name: label }).getAttribute('aria-pressed')).toBe('true');
      expect(setOption().series[0].type).toBe('candlestick');
      expect(setOption().series[0].data).toEqual(expected.data.option.series[0].data);
      expect(description().textContent).toBe(expected.data.candleDescription);
    });
});
