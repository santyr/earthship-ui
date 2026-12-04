// @vitest-environment jsdom
import { cleanup, render } from '@testing-library/svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
vi.mock('svelte', async () => import('../../node_modules/svelte/src/index-client.js'));
const mocks = vi.hoisted(() => ({ fetch: vi.fn() }));
vi.mock('../../src/lib/presentation/chartTransport.js', () => ({ fetchPreparedChart: mocks.fetch }));
import HistoryChart from '../../src/lib/ui/HistoryChart.svelte';

describe('history chart resize lifecycle', () => {
  const callbacks = [];
  const disconnect = vi.fn();
  let width = 320;
  const visibility = async hidden => {
    Object.defineProperty(document, 'hidden', { configurable: true, value: hidden });
    document.dispatchEvent(new Event('visibilitychange'));
    await vi.advanceTimersByTimeAsync(0);
  };

  beforeEach(() => {
    vi.useFakeTimers();
    vi.clearAllMocks();
    callbacks.length = 0;
    width = 320;
    Object.defineProperty(HTMLElement.prototype, 'clientWidth', { configurable: true, get: () => width });
    vi.stubGlobal('ResizeObserver', class {
      constructor(callback) { callbacks.push(callback); }
      observe() {}
      disconnect() { disconnect(); }
    });
    mocks.fetch.mockImplementation(() => new Promise(() => {}));
  });

  afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.useRealTimers(); });

  it('disconnects while hidden, ignores queued callbacks, and remeasures on return', async () => {
    await visibility(false);
    const view = render(HistoryChart, { chartId: 'energy-solar' });
    expect(callbacks).toHaveLength(1);
    expect(mocks.fetch.mock.calls[0][0].width).toBe(320);

    const running = mocks.fetch.mock.calls[0][0].signal;
    await visibility(true);
    expect(running.aborted).toBe(true);
    expect(disconnect).toHaveBeenCalledTimes(1);
    callbacks[0]([{ contentRect: { width: 900, height: 300 } }]);
    expect(vi.getTimerCount()).toBe(0);

    width = 480;
    await visibility(false);
    expect(callbacks).toHaveLength(2);
    expect(mocks.fetch).toHaveBeenCalledTimes(2);
    expect(mocks.fetch.mock.calls[1][0].width).toBe(480);
    view.unmount();
    expect(disconnect).toHaveBeenCalledTimes(2);
    expect(vi.getTimerCount()).toBe(0);
  });

  it('allocates no observer or request when mounted in a hidden tab', async () => {
    await visibility(true);
    render(HistoryChart, { chartId: 'energy-solar' });
    expect(callbacks).toHaveLength(0);
    expect(mocks.fetch).not.toHaveBeenCalled();
    expect(vi.getTimerCount()).toBe(0);
  });
});
