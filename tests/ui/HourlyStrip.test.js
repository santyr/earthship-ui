// @vitest-environment jsdom
import { cleanup, render as renderComponent, screen, waitFor } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('svelte', async () => import(
  '../../node_modules/svelte/src/index-client.js'
));

const mocks = vi.hoisted(() => {
  const charts = [];
  const init = vi.fn((el) => {
    const chart = {
      el,
      disposed: false,
      dispose: vi.fn(function dispose() { this.disposed = true; }),
      resize: vi.fn(),
      setOption: vi.fn(),
      getDom: () => el,
    };
    charts.push(chart);
    return chart;
  });
  return {
    charts,
    get chart() { return charts[charts.length - 1]; },
    init,
  };
});

vi.mock('../../src/lib/charts/loadEcharts.js', () => ({
  getEcharts: async () => ({ init: mocks.init }),
}));

import HourlyStrip from '../../src/lib/ui/HourlyStrip.svelte';

import { prepareHourlyForecast } from '../../src/server/presentation/hourlyForecast.js';

function renderHourly(hours) {
  return renderComponent(HourlyStrip, { presentation: prepareHourlyForecast(hours) });
}

afterEach(() => {
  cleanup();
  mocks.init.mockClear();
  mocks.charts.length = 0;
});

const baseHour = { h: '9 AM', t: 70, p: 20, r: 100, w: 1 };

describe('HourlyStrip', () => {
  it('renders the rain amount for an hour when its precip amount is positive', async () => {
    const { container } = renderHourly([{ ...baseHour, a: 0.24 }]);
    await waitFor(() => expect(mocks.init).toHaveBeenCalled());

    const amount = screen.getByTestId('hour-rain-amount');
    expect(amount.textContent).toBe('0.24″');
    expect(amount.getAttribute('style')).toContain('rgb(59, 130, 246)');
    expect(container.querySelectorAll('[data-testid="hour-rain-amount"]')).toHaveLength(1);
  });

  it('renders the producer-corrected temperature without applying a row correction again', async () => {
    renderHourly([{ ...baseHour, t: 66.8, temperatureCorrectionF: -4.3 }]);
    await waitFor(() => expect(mocks.chart.setOption).toHaveBeenCalled());

    const option = mocks.chart.setOption.mock.calls.at(-1)[0];
    const temperatureSeries = option.series.find(({ name }) => name === 'Temp');
    expect(temperatureSeries.data).toEqual([66.8]);
    expect(option.tooltip.formatter([{ dataIndex: 0 }])).toContain('temp: 67°');
  });

  it('renders no rain amount when the hourly precip amount is zero, null, missing, or below 0.01 inches', async () => {
    const { container } = renderHourly([
      { ...baseHour, a: 0 }, { ...baseHour, a: null }, { ...baseHour }, { ...baseHour, a: 0.009 },
    ]);
    await waitFor(() => expect(mocks.init).toHaveBeenCalled());

    expect(container.querySelectorAll('[data-testid="hour-rain-amount"]')).toHaveLength(0);
    expect(container.textContent).not.toContain('″');
  });

  it('disposes the chart when hours empty and re-initializes when they refill', async () => {
    const { container, rerender } = renderHourly([baseHour]);
    await waitFor(() => expect(mocks.init).toHaveBeenCalledTimes(1));
    const firstChart = mocks.charts[0];

    // Transient NULL forecast: hours empty, the chart div unmounts. The
    // detached ECharts instance must be disposed, not leaked.
    await rerender({ presentation: null });
    await waitFor(() => expect(firstChart.dispose).toHaveBeenCalled());
    expect(container.querySelector('.hs-chart')).toBeNull();

    // Forecast returns: a fresh instance must be created on the NEW element —
    // painting the old detached node would leave the panel blank forever.
    await rerender({ presentation: prepareHourlyForecast([baseHour, { ...baseHour, h: '10 AM' }]) });
    await waitFor(() => expect(mocks.init).toHaveBeenCalledTimes(2));
    const el = container.querySelector('.hs-chart');
    expect(el).not.toBeNull();
    expect(mocks.init).toHaveBeenLastCalledWith(el, null, { renderer: 'svg' });
    await waitFor(() => expect(mocks.charts[1].setOption).toHaveBeenCalled());
  });

  it('escapes hostile hour labels in the tooltip formatter (no HTML injection)', async () => {
    renderHourly([{ ...baseHour, h: '<img src=x onerror=window.__pwned=1>' }]);
    await waitFor(() => expect(mocks.chart.setOption).toHaveBeenCalled());

    const option = mocks.chart.setOption.mock.calls.at(-1)[0];
    const html = option.tooltip.formatter([{ dataIndex: 0 }]);

    expect(html).not.toContain('<img');
    expect(html).toContain('&lt;img');
    expect(html).toContain('temp: 70°');
  });
});


it('renders Google cloud-derived icons and plots rainfall amounts instead of missing probabilities',async()=>{
 const {container}=renderHourly([{ ...baseHour, w: null, p: null, a: 0.02, c: 40, isDay: false }]);
 await waitFor(()=>expect(mocks.chart.setOption).toHaveBeenCalled());
 expect(container.querySelector('[data-condition-basis="cloud-cover"]')).toBeNull();
 expect(container.querySelector('[data-condition-basis="precipitation-amount"]')).not.toBeNull();
 const option=mocks.chart.setOption.mock.calls.at(-1)[0];expect(option.yAxis[1].max).not.toBe(100);
 expect(option.series.find(s=>s.name==='Rainfall').data).toEqual([0.02]);
});

it('prepares distinct day and night icons at one percent cloud cover', () => {
  const result = prepareHourlyForecast([
    { ...baseHour, w: null, c: 1, a: 0, isDay: true },
    { ...baseHour, w: null, c: 1, a: 0, isDay: false },
  ]);
  expect(result.icons.map(row => row.condition.icon)).toEqual(['mdi:weather-sunny', 'mdi:weather-night']);
});
