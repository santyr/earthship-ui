// @vitest-environment jsdom
import { cleanup, render as renderComponent } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('svelte', async () => import(
  `../../node_modules/svelte/src/index-client.js`
));

import ThermalModelPlot from '../../src/lib/ui/ThermalModelPlot.svelte';
import { prepareThermalModelPlot } from '../../src/server/presentation/thermalModelPlot.js';

function renderThermalModelPlot(input) {
  return renderComponent(ThermalModelPlot, { presentation: prepareThermalModelPlot(input) });
}


const HOUR = 60 * 60_000;
const START = Date.parse('2026-08-13T12:00:00Z');

afterEach(cleanup);

describe('ThermalModelPlot bounded SVG', () => {
  it('draws observed and forecast air/mass, interval, and typed action markers accessibly', () => {
    const trajectory = [
      { atMs: START, hallwayF: 74, massF: 72, lowF: 73, highF: 75, actions: [] },
      {
        atMs: START + HOUR,
        hallwayF: 75,
        massF: 72.5,
        lowF: 74,
        highF: 76,
        actions: ['vent_open', 'indoor_shade_close'],
      },
    ];
    const observed = [
      { atMs: START - 5 * 60_000, hallwayF: 73.8, massF: 71.8 },
      { atMs: START, hallwayF: 74, massF: 72 },
    ];
    const { container } = renderThermalModelPlot({ trajectory, observed });

    const svg = container.querySelector('svg');
    expect(svg.getAttribute('role')).toBe('img');
    expect(svg.getAttribute('aria-label')).toMatch(/observed.*hallway.*mass.*forecast.*interval.*action/i);
    expect(container.querySelectorAll('[data-series="observed-hallway"]')).toHaveLength(1);
    expect(container.querySelectorAll('[data-series="observed-mass"]')).toHaveLength(1);
    expect(container.querySelectorAll('[data-series="forecast-hallway"]')).toHaveLength(1);
    expect(container.querySelectorAll('[data-series="forecast-mass"]')).toHaveLength(1);
    expect(container.querySelectorAll('[data-series="forecast-interval"]')).toHaveLength(1);
    expect(container.querySelectorAll('[data-action="vent_open"]')).toHaveLength(1);
    expect(container.querySelectorAll('[data-action="indoor_shade_close"]')).toHaveLength(1);
  });

  it('preserves missing-time gaps instead of connecting or inventing points', () => {
    const trajectory = [
      { atMs: START, hallwayF: 74, massF: 72, lowF: 73, highF: 75, actions: [] },
      { atMs: START + HOUR, hallwayF: 75, massF: 72.5, lowF: 74, highF: 76, actions: [] },
      { atMs: START + 3 * HOUR, hallwayF: 77, massF: 73, lowF: 76, highF: 78, actions: ['not_a_marker'] },
    ];
    const observed = [
      { atMs: START - 2 * HOUR, hallwayF: 72, massF: 71 },
      { atMs: START - 115 * 60_000, hallwayF: 72.2, massF: 71.1 },
      { atMs: START - 5 * 60_000, hallwayF: 73.8, massF: 71.8 },
    ];
    const { container } = renderThermalModelPlot({ trajectory, observed });

    expect(container.querySelectorAll('[data-series="forecast-hallway"]')).toHaveLength(2);
    expect(container.querySelectorAll('[data-series="forecast-mass"]')).toHaveLength(2);
    expect(container.querySelectorAll('[data-series="forecast-interval"]')).toHaveLength(2);
    expect(container.querySelectorAll('[data-series="observed-hallway"]')).toHaveLength(2);
    expect(container.querySelectorAll('[data-series="observed-mass"]')).toHaveLength(2);
    expect(container.querySelectorAll('[data-point="forecast"]')).toHaveLength(3);
    expect(container.querySelectorAll('[data-point="observed"]')).toHaveLength(3);
    expect(container.querySelector('[data-action="not_a_marker"]')).toBeNull();
  });

  it('breaks one missing five-minute observation and one missing forecast hour', () => {
    const trajectory = [
      { atMs: START, hallwayF: 74, massF: 72, lowF: 73, highF: 75, actions: [] },
      { atMs: START + 2 * HOUR, hallwayF: 76, massF: 73, lowF: 75, highF: 77, actions: [] },
    ];
    const observed = [
      { atMs: START - 15 * 60_000, hallwayF: 73.5, massF: 71.5 },
      { atMs: START - 5 * 60_000, hallwayF: 73.8, massF: 71.8 },
    ];

    const { container } = renderThermalModelPlot({ trajectory, observed });

    expect(container.querySelectorAll('[data-series="forecast-hallway"]')).toHaveLength(2);
    expect(container.querySelectorAll('[data-series="forecast-interval"]')).toHaveLength(2);
    expect(container.querySelectorAll('[data-series="observed-hallway"]')).toHaveLength(2);
    expect(container.querySelectorAll('[data-series="observed-mass"]')).toHaveLength(2);
  });

  it('shows isolated calibrated target intervals without filling the hours between them', () => {
    const trajectory = Array.from({ length: 24 }, (_, index) => ({
      atMs: START + (index + 1) * HOUR, hallwayF: 74, massF: 76,
      lowF: [1,6,12,24].includes(index + 1) ? 73 : null,
      highF: [1,6,12,24].includes(index + 1) ? 75 : null, actions: [],
    }));
    const { container } = renderThermalModelPlot({ trajectory, uncertaintyMode: 'calibrated_targets' });
    expect(container.querySelectorAll('[data-series="forecast-target-interval"]')).toHaveLength(4);
    expect(container.querySelector('polygon')).toBeNull();
    expect(container.innerHTML).not.toMatch(/NaN|Infinity/);
    expect(container.querySelectorAll('.axis-label')[3].textContent).toBe('72°');
  });

  it('shows no uncertainty for an uncalibrated original forecast', () => {
    const trajectory = [{ atMs: START, hallwayF: 74, massF: 76, lowF: null, highF: null, actions: [] }];
    const { container } = renderThermalModelPlot({ trajectory, uncertaintyMode: 'none' });
    expect(container.querySelector('[data-series="forecast-interval"]')).toBeNull();
    expect(container.querySelector('[data-series="forecast-target-interval"]')).toBeNull();
    expect(container.querySelectorAll('.axis-label')[3].textContent).toBe('73°');
  });

  it('renders an accessible empty state without an SVG when no series exists', () => {
    const { container, getByText } = renderThermalModelPlot({
      trajectory: [],
      observed: [],
    });

    expect(getByText('No thermal model series available')).toBeTruthy();
    expect(container.querySelector('svg')).toBeNull();
  });
});
