// @vitest-environment jsdom
import { readFileSync } from 'node:fs';

import { cleanup, render as renderComponent } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('svelte', async () => import(
  `../../node_modules/svelte/src/index-client.js`
));

import { installedPublication, rawInstalledPublication } from '../fixtures/installed-publication.js';
import { parseThermalModelResult } from '../../src/lib/thermal/modelResult.js';
import ThermalModelCard from '../../src/lib/ui/ThermalModelCard.svelte';
import { prepareThermalModelCard } from '../../src/server/presentation/thermalModelCard.js';

function renderThermalModelCard({ result, nowMs }) {
  return renderComponent(ThermalModelCard, { presentation: prepareThermalModelCard(result, nowMs).data });
}


const NOW = Date.parse('2026-08-13T12:30:00Z');

function readyResult(overrides = {}) {
  return {
    state: 'ready',
    badge: 'SHADOW',
    generatedAtMs: NOW - 30 * 60_000,
    modelCreatedAtMs: NOW - 2 * 60 * 60_000,
    trainedThroughMs: NOW - 3 * 60 * 60_000,
    modelAgeHours: 1.5,
    trainingDataAgeHours: 2.5,
    hallwayHigh: 80,
    hallwayLow: 68,
    morningMass: 70,
    baselineVentAssumption: '8:30 PM–5:00 AM',
    ventWindow: '9:00 PM–4:30 AM',
    effect: { morningMassDeltaF: -1.5, hallwayPeakDeltaF: 0 },
    confidence: 'low',
    trajectory: [
      { atMs: NOW, hallwayF: 74, massF: 72, lowF: 73, highF: 75, actions: [] },
      { atMs: NOW + 60 * 60_000, hallwayF: 75, massF: 72.2, lowF: 74, highF: 76, actions: ['vent_open'] },
    ],
    observed: [
      { atMs: NOW - 5 * 60_000, hallwayF: 73.9, massF: 71.9 },
    ],
    reasons: ['candidate evaluated against the learned baseline'],
    ...overrides,
  };
}

afterEach(cleanup);

describe('ThermalModelCard shadow-only presentation', () => {
  it('labels modeled values, candidate timing, confidence, and age without promising action', () => {
    const { container, getByText } = renderThermalModelCard({
      result: readyResult(),
      nowMs: NOW,
    });

    expect(getByText('SHADOW')).toBeTruthy();
    expect(getByText('Next hallway high')).toBeTruthy();
    expect(getByText('Next hallway low')).toBeTruthy();
    expect(getByText('80°F')).toBeTruthy();
    expect(getByText('68°F')).toBeTruthy();
    expect(getByText('70°F')).toBeTruthy();
    expect(getByText('9:00 PM–4:30 AM')).toBeTruthy();
    expect(getByText('Baseline vent assumption · not observed')).toBeTruthy();
    expect(getByText('8:30 PM–5:00 AM')).toBeTruthy();
    expect(getByText('0°F modeled')).toBeTruthy();
    expect(getByText('−1.5°F modeled')).toBeTruthy();
    expect(getByText(/Low confidence/i)).toBeTruthy();
    expect(getByText(/30m old/i)).toBeTruthy();

    const copy = container.textContent.toLowerCase();
    expect(copy).not.toMatch(/\bsaved\b|\bwill\b|\brecommend(?:ed|ation)?\b|\bautom(?:ate|ation)\b|\bactuat(?:e|or)\b|\bcommand\b/);
    expect(container.querySelector('button:not([popovertarget]), form, input, select, textarea, a[href]')).toBeNull();
  });

  it('separates fresh shadow-output age from old model and training-data ages', () => {
    const { getByText } = renderThermalModelCard({
      result: readyResult({
        generatedAtMs: NOW - 5 * 60_000,
        modelCreatedAtMs: NOW - 72 * 60 * 60_000,
        trainedThroughMs: NOW - 96 * 60 * 60_000,
        modelAgeHours: 72,
        trainingDataAgeHours: 96,
        reasons: ['accepted model daily training cadence missed'],
      }),
      nowMs: NOW,
    });

    expect(getByText(/Output current · 5m old/i)).toBeTruthy();
    expect(getByText(/Model created · 72h old/i)).toBeTruthy();
    expect(getByText(/Training data through · 96h old/i)).toBeTruthy();
    expect(getByText('accepted model daily training cadence missed')).toBeTruthy();
  });

  it('renders bounded shadow reasons even when the model output is unavailable', () => {
    const { getByText } = renderThermalModelCard({
      result: readyResult({
        state: 'unavailable',
        generatedAtMs: null,
        modelCreatedAtMs: null,
        trainedThroughMs: null,
        modelAgeHours: null,
        trainingDataAgeHours: null,
        hallwayHigh: null,
        hallwayLow: null,
        morningMass: null,
        ventWindow: null,
        effect: { morningMassDeltaF: null, hallwayPeakDeltaF: null },
        confidence: 'unavailable',
        trajectory: [],
        observed: [],
        reasons: ['stale hallway temperature'],
      }),
      nowMs: NOW,
    });

    expect(getByText('stale hallway temperature')).toBeTruthy();
    expect(getByText(/Confidence unavailable/i)).toBeTruthy();
  });

  it('renders stale age explicitly while retaining the shadow badge', () => {
    const { getByText } = renderThermalModelCard({
      result: readyResult({ state: 'stale', generatedAtMs: NOW - 4 * 60 * 60_000 }),
      nowMs: NOW,
    });

    expect(getByText('SHADOW')).toBeTruthy();
    expect(getByText(/Stale · 4h old/i)).toBeTruthy();
  });

  it('renders unavailable without exposing forecast or candidate copy as advice', () => {
    const { container, getByText, queryByText } = renderThermalModelCard({
      result: readyResult({
        state: 'unavailable',
        generatedAtMs: null,
        hallwayHigh: null,
        hallwayLow: null,
        morningMass: null,
        ventWindow: null,
        effect: { morningMassDeltaF: null, hallwayPeakDeltaF: null },
        confidence: 'unavailable',
        trajectory: [],
        observed: [],
        reasons: [],
      }),
      nowMs: NOW,
    });

    expect(getByText('SHADOW')).toBeTruthy();
    expect(getByText('Thermal model unavailable')).toBeTruthy();
    expect(queryByText('Candidate vent window')).toBeNull();
    expect(queryByText(/modeled/i)).toBeNull();
    expect(container.textContent.toLowerCase()).not.toMatch(/will open|will close/);
    const legacyPreview = container.querySelector('[data-recommendation-group="ventilation"]');
    if (import.meta.env.VITE_HOUSEHOLD_SHARED_STATE === 'true') {
      expect(legacyPreview).toBeNull();
      expect(container.querySelector('button.household-advice')?.textContent).toBe('Awaiting fresh evidence');
      expect(getByText('Current shared advice is unavailable.')).toBeTruthy();
    } else {
      expect(container.querySelector('button.household-advice')).toBeNull();
      expect(legacyPreview?.querySelector('.summary')?.textContent).toBe('Model ventilation advice unavailable');
      expect(getByText('Automatic actuation disabled')).toBeTruthy();
    }
    expect(container.querySelector('[data-recommendation-group] h3')).toBeNull();
  });

  it('uses a native disclosure for the accessible plot and has no scripted event handlers', () => {
    const { container, getByText } = renderThermalModelCard({
      result: readyResult(),
      nowMs: NOW,
    });

    const details = container.querySelector('details');
    expect(details).not.toBeNull();
    expect(details.querySelector('summary')).toBe(getByText('Model details'));
    expect(details.querySelector('svg[role="img"][aria-label]')).not.toBeNull();

    const source = readFileSync('src/lib/ui/ThermalModelCard.svelte', 'utf8');
    expect(source).not.toMatch(/\bon(?:click|change|input|submit|keydown|keyup|pointerdown|pointerup)\s*=/i);
    const plotSource = readFileSync('src/lib/ui/ThermalModelPlot.svelte', 'utf8');
    expect(plotSource).not.toMatch(/\bon(?:click|change|input|submit|keydown|keyup|pointerdown|pointerup)\s*=/i);
  });
});

describe('ThermalModelCard production modes', () => {
  it('shows forecast mode, immutable revision and withheld action advice', () => {
    const { getByText, queryByText } = renderThermalModelCard({
      result: readyResult({ mode: 'forecast_active', badge: 'FORECAST', confidence: 'high',
        artifactRevision: 'a'.repeat(64), actionConfidence: 'withheld', ventWindow: null,
        effect: { morningMassDeltaF: 0, hallwayPeakDeltaF: 0 } }), nowMs: NOW,
    });
    expect(getByText('FORECAST')).toBeTruthy();
    expect(getByText(/Action advice withheld/i)).toBeTruthy();
    expect(getByText(/Revision · aaaaaaaaaaaa/i)).toBeTruthy();
    expect(queryByText('Candidate vent window')).toBeNull();
  });
});

it.each([['historical', installedPublication], ['raw', rawInstalledPublication]])('renders a %s qualified installed forecast with target uncertainty and advice withheld', (_profile, fixture) => {
  const value = fixture();const nowMs = Date.parse(value.generatedAt);
  const result = parseThermalModelResult(JSON.stringify(value), nowMs);
  const { container, getByText } = renderThermalModelCard({ result, nowMs });
  expect(getByText('FORECAST')).toBeTruthy();expect(getByText('High confidence')).toBeTruthy();
  expect(getByText('Action advice withheld')).toBeTruthy();
  expect(getByText('90% nominal hallway intervals at 1, 6, 12, and 24 hours.')).toBeTruthy();
  expect(container.querySelectorAll('[data-series="forecast-target-interval"]')).toHaveLength(4);
  expect(container.querySelector('polygon')).toBeNull();
  expect(container.textContent).not.toContain('Candidate vent window');
});
