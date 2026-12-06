// @vitest-environment jsdom
import { cleanup, render, waitFor } from '@testing-library/svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('svelte', async () => import(
  '../../node_modules/svelte/src/index-client.js'
));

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

import { prepareBitcoinChart } from '../../src/server/presentation/bitcoinChart.js';
import BitcoinCandles from '../../src/lib/ui/BitcoinCandles.svelte';

describe('BitcoinCandles', () => {
  let observers;

  beforeEach(() => {
    observers = [];
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(200);
    Object.defineProperty(document, 'hidden', { configurable: true, value: false });
    vi.stubGlobal('ResizeObserver', class {
      constructor(callback) {
        this.callback = callback;
        observers.push(this);
      }
      observe() {}
      disconnect() {}
    });
    mocks.init.mockClear();
    mocks.chart.dispose.mockClear();
    mocks.chart.resize.mockClear();
    mocks.chart.setOption.mockClear();
  });

  afterEach(() => {
    cleanup();
    delete document.hidden;
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('lazily renders compact SVG candles, resizes, and disposes its chart', async () => {
    const prepared = prepareBitcoinChart({ hours: 24, nowMs: 60_000, compact: true, rows: [
      { time: 1_000, state: '100' },
      { time: 20_000, state: '102' },
      { time: 40_000, state: '98' },
    ] });
    mocks.fetch.mockReset().mockResolvedValue({ displayId: 'bitcoin', leaseMs: 30000,
      data: { state: 'ready', ...prepared } });
    const { container, unmount } = render(BitcoinCandles);

    await waitFor(() => expect(mocks.chart.setOption).toHaveBeenCalled());
    const element = container.querySelector('.bitcoin-candles .hc-canvas');
    expect(mocks.init).toHaveBeenLastCalledWith(element, null, { renderer: 'svg' });
    const option = mocks.chart.setOption.mock.calls.at(-1)[0];
    expect(option.series[0].type).toBe('candlestick');
    expect(option.series[0].data).toEqual(prepared.option.series[0].data);
    expect(option.tooltip.show).toBe(false);
    expect(mocks.fetch).toHaveBeenCalledWith(expect.objectContaining(
      { chart: 'home-bitcoin', hours: 24, width: 200, kind: 'inline' }));
    expect(mocks.chart.setOption.mock.calls.at(-1)[1]).toBe(true);

    observers[0].callback([{ contentRect: { width: 240, height: 96 } }]);
    await waitFor(() => expect(mocks.chart.resize).toHaveBeenCalled());
    await waitFor(() => expect(mocks.fetch).toHaveBeenLastCalledWith(expect.objectContaining({ width: 240 })));

    unmount();
    expect(mocks.chart.dispose).toHaveBeenCalledTimes(1);
  });
});
