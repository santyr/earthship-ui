import { readFile } from 'node:fs/promises';
import { describe, expect, it } from 'vitest';
import { MODAL_CHART_IDS, modalChartDefinition } from '../src/server/presentation/modalHistory.js';

describe('Energy chart containment', () => {
  it('lets both inline charts fill bounded flex parents instead of forcing pixel heights', async () => {
    const source = await readFile('src/screens/Energy.svelte', 'utf8');
    expect(source).not.toMatch(/<HistoryChart[^>]*\bheight=/s);
    expect(source).toMatch(/\.hero-chart\s*\{[^}]*min-height:\s*0/s);
    expect(source).toMatch(/\.pv-chart\s*\{[^}]*min-height:\s*0/s);
    expect(source).toMatch(/\.hero-chart\s*\{[^}]*overflow:\s*hidden/s);
    expect(source).toMatch(/\.pv-chart\s*\{[^}]*overflow:\s*hidden/s);
  });

  it('uses a period-neutral battery title because the picker controls the range', async () => {
    const source = await readFile('src/screens/Energy.svelte', 'utf8');
    expect(source).not.toContain("Battery — 24h + tonight's forecast");
    expect(source).toContain('Battery history');
    expect(source).not.toContain('Predicted_SoC_Trough_PreDusk');
    expect(source).not.toContain('projectionEndMs');
  });
});

describe('Home modal chart selection', () => {
  it('passes only registered chart IDs to the modal store', async () => {
    const source = await readFile('src/screens/Home.svelte', 'utf8');
    const calls = Array.from(source.matchAll(/openChart\(([^\n]+)\)/g), match => match[1]);
    expect(calls).toEqual(['outdoor', 'indoor', 'battery', 'wind', 'rain', 'solar', 'pressure', 'bitcoin']
      .map(chart => "{ chart: '" + chart + "' }"));
  });

  it('registers extrema for measured Outdoor and Battery SoC with their display units', () => {
    expect(modalChartDefinition('outdoor').series).toEqual([expect.objectContaining({
      label: 'Outdoor', markers: ['min', 'max'], markerUnit: '°',
    })]);
    expect(modalChartDefinition('battery').series).toEqual([expect.objectContaining({
      label: 'SoC', markers: ['min', 'max'], markerUnit: '%',
    })]);
  });

  it('registers Bitcoin as the only candlestick modal', () => {
    expect(MODAL_CHART_IDS.filter(chart => modalChartDefinition(chart).presentation === 'candlestick'))
      .toEqual(['bitcoin']);
  });
});
