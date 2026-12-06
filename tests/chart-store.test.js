import { get } from 'svelte/store';
import { afterEach, describe, expect, it } from 'vitest';
import {
  chartStore,
  closeChart,
  openChart,
} from '../src/lib/ui/chartStore.js';

describe('chart store', () => {
  afterEach(closeChart);

  it('gives each modal opening a new identity and carries the requested period', () => {
    openChart({ chart: 'outdoor' });
    const first = get(chartStore);
    openChart({ chart: 'battery', initialHours: 48 });
    const second = get(chartStore);

    expect(first).toMatchObject({ open: true, chart: 'outdoor', initialHours: 24 });
    expect(second).toMatchObject({ open: true, chart: 'battery', initialHours: 48 });
    expect(second.openId).toBe(first.openId + 1);
  });

  it('retains only interaction state and clears the selection on close', () => {
    openChart({ chart: 'bitcoin', presentation: 'candlestick', series: [{ name: 'BTC_USD_Price' }] });
    const selection = get(chartStore);
    expect(selection).toEqual({
      open: true, chart: 'bitcoin', initialHours: 24, openId: selection.openId, opener: null,
    });
    closeChart();
    expect(get(chartStore)).toMatchObject({ open: false, chart: null, opener: null });
  });
});
