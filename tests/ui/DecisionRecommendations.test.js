// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest';
import { cleanup, render, waitFor, fireEvent } from '@testing-library/svelte';
import { prepareLegacyAdvice } from '../../src/server/presentation/legacyAdvice.js';
import LegacyDecisionRecommendations from '../../src/lib/ui/LegacyDecisionRecommendations.svelte';
import fixture from '../fixtures/household-advice-v1.json';

vi.mock('svelte', async () => import('../../node_modules/svelte/src/index-client.js'));
const { fetchFixture } = vi.hoisted(() => ({ fetchFixture: vi.fn() }));
vi.mock('../../src/lib/household/legacyAdviceTransport.js', async importOriginal => {
  const { createLegacyAdviceTransport } = await importOriginal();
  return { legacyAdvicePresentation: createLegacyAdviceTransport({ fetchImpl: fetchFixture }) };
});
const now = Date.parse(fixture.evaluated_at);
const ticketId = '123e4567-e89b-42d3-a456-426614174000';

afterEach(() => { cleanup(); vi.useRealTimers(); vi.restoreAllMocks(); fetchFixture.mockReset(); });
function serve({ report = fixture, clock = () => now } = {}) {
  const events = [];
  let interaction;
  fetchFixture.mockImplementation(async (url, options) => {
    const path = url.replace('/api/household-advice-', '');
    if (path === 'presentation') {
      const { data } = prepareLegacyAdvice({ raw: JSON.stringify(report), events }, { nowMs: clock() });
      return Response.json({ schema: 'earthship-legacy-advice-view/v1', data, leaseMs: 5000, refreshAfterMs: 1000 });
    }
    if (path === 'interactions/prepare') {
      interaction = JSON.parse(options.body);
      return Response.json({ schema: 'earthship-advice-interaction/v1', ticketId, phase: 'prepared' });
    }
    if (path === 'interactions/submit' && JSON.parse(options.body).ticketId === ticketId) {
      const recommendation = report.recommendations[0];
      events.push({ event_id: ticketId, kind: interaction.kind, recommendation_id: interaction.recommendationId,
        episode_id: recommendation.episode_id, at: new Date(clock()).toISOString(), origin: 'operator' });
      return Response.json({ schema: 'earthship-advice-interaction/v1', ticketId, phase: 'confirmed', notice: 'Record saved' });
    }
    throw Error('Unexpected advice fixture request');
  });
}
function provisionalReport() {
  const report = structuredClone(fixture);
  report.recommendations = [];
  report.domains.shades.comparison = [];
  report.domains.ventilation = {
    status: 'conditional', reason: 'provisional_comfort_comparison', missing: [],
    valid_until: new Date(now + 30_000).toISOString(),
    comparison: [
      { alternative: 'Leave unchanged', outcome: 'Existing conditions', value: null, unit: 'qualitative',
        metric: 'directional_thermal_effect', horizon_end: fixture.valid_until },
      { alternative: 'Ventilate briefly', outcome: 'Provisional comfort band 70–76°F.', value: null,
        unit: 'qualitative', metric: 'directional_thermal_effect', horizon_end: fixture.valid_until },
    ],
  };
  return report;
}

it('renders server-prepared time, evidence, and baseline for a manual action', async () => {
  serve();
  const { container, findByRole } = render(LegacyDecisionRecommendations);
  await findByRole('article', { name: /Open living shades to 100% open/i });
  for (const text of ['Manual advice', 'Admit available solar heat', 'Baseline', 'rule based', 'review']) {
    expect(container.textContent).toContain(text);
  }
});

it('sends one ticketed human feedback interaction and renders one retained record', async () => {
  serve();
  const view = render(LegacyDecisionRecommendations);
  await fireEvent.click(await view.findByRole('button', { name: 'Seen' }));
  await waitFor(() => expect(view.getAllByRole('button', { name: 'Undo feedback', hidden: true })).toHaveLength(1));
  const posts = fetchFixture.mock.calls.filter(([, options]) => options.method === 'POST');
  expect(posts.map(([url]) => url)).toEqual([
    '/api/household-advice-interactions/prepare', '/api/household-advice-interactions/submit',
  ]);
  expect(JSON.parse(posts[0][1].body)).toMatchObject({ kind: 'acknowledge', contract: expect.stringMatching(/^[a-f0-9]{64}$/) });
  expect(JSON.parse(posts[1][1].body)).toEqual({ ticketId });
});

it('withdraws actionable cards when the next prepared view expires', async () => {
  let at = now;
  serve({ clock: () => at });
  const view = render(LegacyDecisionRecommendations);
  expect(await view.findByRole('button', { name: 'Seen' })).toBeTruthy();
  at += 121_000;
  await waitFor(() => {
    expect(view.queryByRole('button', { name: 'Seen' })).toBeNull();
    expect(view.container.textContent).toContain('expired');
  }, { timeout: 2500 });
});

it('renders a provisional comparison without a device action', async () => {
  serve({ report: provisionalReport() });
  const view = render(LegacyDecisionRecommendations, { header: true });
  expect(await view.findByRole('button', { name: 'Ventilate briefly' })).toBeTruthy();
  expect(view.container.textContent).toContain('70–76°F');
  expect(view.queryByRole('button', { name: 'Report action taken' })).toBeNull();
});

it('withdraws the suggestion when the server evaluates its domain deadline', async () => {
  let at = now;
  serve({ report: provisionalReport(), clock: () => at });
  const view = render(LegacyDecisionRecommendations, { header: true });
  expect(await view.findByRole('button', { name: 'Ventilate briefly' })).toBeTruthy();
  at += 31_000;
  expect(await view.findByRole('button', { name: 'Awaiting fresh evidence' }, { timeout: 2500 })).toBeTruthy();
});
