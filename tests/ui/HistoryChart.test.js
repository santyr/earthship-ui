// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('svelte', async () => import('../../node_modules/svelte/src/index-client.js'));

const mocks = vi.hoisted(() => {
  const chart = { dispose: vi.fn(), resize: vi.fn(), setOption: vi.fn() };
  return { chart, init: vi.fn(() => chart), fetch: vi.fn(), disconnect: vi.fn() };
});

vi.mock('../../src/lib/charts/loadEcharts.js', () => ({
  getEcharts: async () => ({ init: mocks.init }),
}));
vi.mock('../../src/lib/presentation/chartTransport.js', async importOriginal => ({
  ...await importOriginal(), fetchPreparedChart: mocks.fetch,
}));

import { ChartResponseError } from '../../src/lib/presentation/chartTransport.js';
import HistoryChart from '../../src/lib/ui/HistoryChart.svelte';
import { prepareHistoryChart } from '../../src/server/presentation/historyChart.js';

const nowMs = Date.parse('2026-11-01T09:30:00Z');
const series = [{ name: 'BMS_SOC', label: 'SoC', markers: ['max'], markerUnit: '%' }];
const pointsPerSeries = [[{ time: nowMs - 7200000, state: 50 },
  { time: nowMs - 3600000, state: 100 }, { time: nowMs, state: 53 }]];
const socForecast = { issuedAtMs: nowMs - 5000, validUntilMs: nowMs + 895000,
  points: Array.from({ length: 25 }, (_, index) => [nowMs - 5000 + index * 3600000, 80 - index]) };

function reply({ displayId = 'a', leaseMs = 30000, state = 'ready', errorsLabel = '', ...input } = {}) {
  const prepared = prepareHistoryChart({ nowMs, widthPx: 320, series, pointsPerSeries, ...input });
  return { displayId, leaseMs, data: { ...prepared, state, errorsLabel } };
}
const load = () => vi.advanceTimersByTimeAsync(0);
const option = () => mocks.chart.setOption.mock.calls.at(-1)?.[0];
const renderBattery = () => render(HistoryChart, { chartId: 'energy-battery', initialHours: 24 });
function setHidden(hidden) {
  Object.defineProperty(document, 'hidden', { configurable: true, value: hidden });
  document.dispatchEvent(new Event('visibilitychange'));
}

describe('HistoryChart', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.clearAllMocks();
    mocks.fetch.mockReset().mockResolvedValue(reply());
    vi.stubGlobal('ResizeObserver', class {
      observe() {}
      disconnect() { mocks.disconnect(); }
    });
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(320);
    Object.defineProperty(document, 'hidden', { configurable: true, value: false });
  });

  afterEach(() => {
    cleanup();
    delete document.hidden;
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    vi.useRealTimers();
  });

  it('renders and removes the server-prepared SoC overlay on refresh', async () => {
    mocks.fetch.mockResolvedValueOnce(reply({ socForecast })).mockResolvedValue(reply({ displayId: 'b' }));
    renderBattery();
    await load();
    expect(option().series).toHaveLength(2);
    await vi.advanceTimersByTimeAsync(15000);
    expect(option().series).toHaveLength(1);
    expect(mocks.fetch).toHaveBeenCalledTimes(2);
    expect(mocks.init).toHaveBeenCalledTimes(1);
  });

  it('preserves prepared compact layout and accessible period controls', async () => {
    const compact = reply({ compact: true });
    mocks.fetch.mockResolvedValue(compact);
    render(HistoryChart, { chartId: 'energy-solar' });
    await load();
    expect(option().legend).toEqual(compact.data.option.legend);
    expect(option().grid).toEqual(compact.data.option.grid);
    expect(screen.getByRole('button', { name: '24h' }).getAttribute('aria-pressed')).toBe('true');
  });

  it('sends an explicit selected period and preserves prepared extrema', async () => {
    const { container } = renderBattery();
    await load();
    await fireEvent.click(screen.getByRole('button', { name: '7d' }));
    await load();
    expect(mocks.fetch).toHaveBeenLastCalledWith(expect.objectContaining({ chart: 'energy-battery', hours: 168, width: 320 }));
    expect(screen.getByRole('button', { name: '7d' }).getAttribute('aria-pressed')).toBe('true');
    expect(option().series[0].data[1][1]).toBe(100);
    expect(container.querySelector('.history-chart').getAttribute('style') || '').not.toMatch(/height:\s*\d+px/i);
  });

  it.each(['1 series unavailable', '2 series timed out'])('renders partial data with the server warning %s', async errorsLabel => {
    mocks.fetch.mockResolvedValue(reply({ state: 'partial-error', errorsLabel }));
    renderBattery();
    await load();
    expect(screen.getByRole('status').textContent).toBe(errorsLabel);
    expect(option().series).toHaveLength(1);
  });

  it('withdraws the plot for an explicit unavailable response', async () => {
    mocks.fetch.mockResolvedValueOnce(reply()).mockResolvedValue(reply({ state: 'error' }));
    renderBattery();
    await load();
    await vi.advanceTimersByTimeAsync(15000);
    expect(screen.getByRole('status').textContent.trim()).toBe('History unavailable');
    expect(mocks.chart.dispose).toHaveBeenCalledTimes(1);
  });

  it('does not retain a displayed chart on a response with an invalid lease', async () => {
    mocks.fetch.mockResolvedValueOnce(reply()).mockRejectedValue(new ChartResponseError('Invalid chart lease'));
    renderBattery();
    await load();
    await vi.advanceTimersByTimeAsync(15000);
    expect(screen.getByRole('status').textContent.trim()).toBe('History unavailable');
    expect(mocks.chart.dispose).toHaveBeenCalledTimes(1);
  });

  it('retries a failed initial request without waiting for the regular refresh', async () => {
    mocks.fetch.mockRejectedValueOnce(new Error('offline'));
    renderBattery();
    await load();
    expect(screen.getByRole('status').textContent.trim()).toBe('History unavailable');
    await vi.advanceTimersByTimeAsync(5000);
    expect(mocks.fetch).toHaveBeenCalledTimes(2);
    expect(option().series).toHaveLength(1);
  });

  it('keeps the displayed chart while a refresh is pending', async () => {
    mocks.fetch.mockResolvedValueOnce(reply()).mockReturnValue(new Promise(() => {}));
    renderBattery();
    await load();
    await vi.advanceTimersByTimeAsync(15000);
    expect(screen.getByRole('img')).toBeTruthy();
    expect(mocks.chart.dispose).not.toHaveBeenCalled();
  });

  it('does not repaint a refresh with an unchanged display identity', async () => {
    renderBattery();
    await load();
    await vi.advanceTimersByTimeAsync(15000);
    expect(mocks.fetch).toHaveBeenCalledTimes(2);
    expect(mocks.chart.setOption).toHaveBeenCalledTimes(1);
  });

  it('keeps leased history through a brief outage and recovers without replacing the chart', async () => {
    mocks.fetch.mockResolvedValueOnce(reply()).mockRejectedValueOnce(new Error('offline'))
      .mockResolvedValue(reply({ displayId: 'recovered' }));
    renderBattery();
    await load();
    await vi.advanceTimersByTimeAsync(15000);
    expect(screen.queryByText('History unavailable')).toBeNull();
    expect(mocks.chart.dispose).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(5000);
    expect(mocks.init).toHaveBeenCalledTimes(1);
    expect(mocks.chart.setOption).toHaveBeenCalledTimes(2);
  });

  it('withdraws history after its original server lease if requests keep failing', async () => {
    mocks.fetch.mockResolvedValueOnce(reply()).mockRejectedValue(new Error('offline'));
    renderBattery();
    await load();
    await vi.advanceTimersByTimeAsync(29999);
    expect(screen.getByRole('img')).toBeTruthy();
    expect(mocks.chart.dispose).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(1);
    expect(screen.getByRole('status').textContent.trim()).toBe('History unavailable');
    expect(mocks.chart.dispose).toHaveBeenCalledTimes(1);
  });

  it('releases the chart and observer when hidden and reconciles on return', async () => {
    renderBattery();
    await load();
    setHidden(true);
    await load();
    expect(screen.getByRole('status').textContent.trim()).toBe('Chart paused');
    expect(mocks.disconnect).toHaveBeenCalled();
    expect(mocks.chart.dispose).toHaveBeenCalledTimes(1);
    await vi.advanceTimersByTimeAsync(40000);
    expect(mocks.fetch).toHaveBeenCalledTimes(1);
    setHidden(false);
    await load();
    expect(screen.getByRole('img')).toBeTruthy();
    expect(mocks.fetch).toHaveBeenCalledTimes(2);
  });

  it('aborts a pending request and stops refreshes on unmount', async () => {
    mocks.fetch.mockReturnValue(new Promise(() => {}));
    const view = renderBattery();
    const signal = mocks.fetch.mock.calls[0][0].signal;
    view.unmount();
    expect(signal.aborted).toBe(true);
    expect(mocks.disconnect).toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(40000);
    expect(mocks.fetch).toHaveBeenCalledTimes(1);
  });
});
