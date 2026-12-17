// @vitest-environment jsdom
import { cleanup, render, waitFor } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
vi.mock('svelte', async () => import('../../node_modules/svelte/src/index-client.js'));
vi.mock('../../src/lib/presentation/state.js', async () => {
  const { writable } = await import('svelte/store');
  const inspection = writable({ snapshot: null });
  return { presentationScope: () => inspection };
});

import HouseholdObservation from '../../src/lib/ui/HouseholdObservation.svelte';
import { presentationScope } from '../../src/lib/presentation/state.js';
import { prepareHouseholdInspection } from '../../src/server/presentation/householdInspection.js';
import { observation, proposal, AT } from '../fixtures/household-observation.js';

afterEach(() => {
  cleanup();
  presentationScope('household-inspection').set({ snapshot: null });
});
function publish(input, nowMs = AT) {
  const prepared = prepareHouseholdInspection(
    Object.fromEntries(Object.entries(input).map(([key, value]) => [key, JSON.stringify(value)])),
    { nowMs },
  );
  presentationScope('household-inspection').set({ snapshot: prepared });
  return prepared;
}
const serve = row => publish({ observation: row });
describe('Earthship household observation panels', () => {
  it('shows mode, snapshot age, models, no selection, confidence and unavailable owner comparison', async () => {
    const row = observation(); serve(row);
    const { container, getByText } = render(HouseholdObservation);
    await waitFor(() => expect(getByText('Shadow')).toBeTruthy());
    expect(getByText('20 seconds')).toBeTruthy();
    expect(getByText('No action selected')).toBeTruthy();
    expect(getByText('Effects unqualified')).toBeTruthy();
    expect(getByText(/Current OpenHAB policy comparison: unavailable/)).toBeTruthy();
    expect(container.textContent).toContain(row.model_identities[0].projection_sha256);
    expect(container.textContent).toContain('battery soc');
    expect(container.textContent).toContain('Confidence: unavailable');
    expect(container.querySelector('button, form, input, select')).toBeNull();
  });
  it('keeps original plan identity without resurfacing retired automated proposals', async () => {
    const row = observation();const item=proposal();item.type='RUN_GREYWATER_CYCLE';row.proposals=[item];serve(row);
    const { container, getByText } = render(HouseholdObservation);
    await waitFor(() => expect(getByText('Shadow')).toBeTruthy());
    expect(container.textContent).toContain(row.snapshot_id);
    expect(container.textContent).not.toContain('RUN_GREYWATER_CYCLE');
    expect(container.textContent).toContain('No automated proposals to display.');
  });
  it('withholds current planning for an expired artifact while keeping identities inspectable', async () => {
    const row = observation(); publish({ observation: row }, AT + 60_000);
    const { container, getByText } = render(HouseholdObservation);
    await waitFor(() => expect(getByText('Original plan expired')).toBeTruthy());
    expect(getByText('Unavailable')).toBeTruthy();
    expect(container.textContent).toContain(row.snapshot_id);
    expect(container.textContent).toContain('expired');
  });
  it('fails unavailable on bad transport without rendering raw private fields', async () => {
    serve({ private_path: '/operator-only-path' });
    const { container, getByText } = render(HouseholdObservation);
    await waitFor(() => expect(getByText('Verified observation unavailable')).toBeTruthy());
    expect(container.textContent).not.toContain('/operator-only-path');
  });
});

it('renders an independently reevaluated server observation at its original expiry', async () => {
  const row = observation();
  const first = serve(row);
  expect(first.nextEvaluationAt).toBeLessThanOrEqual(Date.parse(row.valid_until));
  const { container } = render(HouseholdObservation);
  expect(container.textContent).toContain('Shadow');
  const expired = publish({ observation: row }, Date.parse(row.valid_until));
  await waitFor(() => expect(container.textContent).toContain('Original plan expired'));
  expect(expired.provenance.observation.validUntil).toBe(row.valid_until);
  expect(container.textContent).toContain(row.snapshot_id);
});

it('withdraws the view when the presentation transport clears the snapshot', async () => {
  serve(observation());
  const { getByText } = render(HouseholdObservation);
  expect(getByText('Shadow')).toBeTruthy();
  presentationScope('household-inspection').set({ snapshot: null });
  await waitFor(() => expect(getByText('Verified observation unavailable')).toBeTruthy());
});

it('shows measured battery baseline errors and distinct empty horizons without requiring current planning', async () => {
  const { batteryPerformance } = await import('../fixtures/household-battery-performance.js');
  publish({ battery: batteryPerformance() });
  const { container, getByText } = render(HouseholdObservation);
  await waitFor(() => expect(container.textContent).toContain('2.56'));
  expect(getByText('Battery forecast accuracy')).toBeTruthy(); expect(container.textContent).toContain('5.00');
  expect(container.textContent).toContain('percentage points'); expect(container.textContent).toContain('Collecting');
  expect(container.textContent).toContain('Assumes current battery power continues');
  expect(container.querySelector('button, form, input, select')).toBeNull();
});

const serveCapturedPv = row => publish({ capturedPv: row });
it('renders captured-controller PV paired errors and uncollected learned horizons independently of planning', async () => {
  const { capturedPvPerformance } = await import('../fixtures/household-captured-pv.js');
  await serveCapturedPv(capturedPvPerformance());
  const { container, getByText } = render(HouseholdObservation);
  await waitFor(() => expect(getByText('Captured-PV forecast accuracy')).toBeTruthy());
  await waitFor(() => expect(container.textContent).toContain('0.300'));
  expect(container.textContent).toContain('0.200'); expect(container.textContent).toContain('-50.0%');
  expect(container.textContent).toContain('99%'); expect(container.textContent).toContain('same observed intervals');
  expect(container.textContent).toContain('Controller DC output'); expect(container.textContent).toContain('Potential array yield remains unscored');
  expect(container.textContent).toContain('Learned AC load'); expect(container.textContent).toContain('Collecting');
  expect(container.querySelector('button, form, input, select')).toBeNull();
});
it('renders the server stale captured-PV report and withholds malformed accuracy', async () => {
  const { capturedPvPerformance } = await import('../fixtures/household-captured-pv.js');
  const row = capturedPvPerformance();
  serveCapturedPv(row);
  const { container } = render(HouseholdObservation);
  expect(container.textContent).toContain('0.300');
  publish({ capturedPv: row }, AT + 31 * 60000);
  await waitFor(() => expect(container.textContent).toContain('Captured-PV accuracy report is stale'));
});
it('does not expose malformed captured-PV fields or claim accuracy from an unavailable report', async () => {
  await serveCapturedPv({ private_path: '/do-not-display', automatic_actuation: true });
  const { container, getByText } = render(HouseholdObservation);
  await waitFor(() => expect(getByText('Captured-PV accuracy report unavailable')).toBeTruthy());
  expect(container.textContent).not.toContain('/do-not-display');
});
it('shows an as-issued matching greywater block without implying performance or physical permission', async () => {
  const { policyObservation }=await import('../fixtures/household-observation.js');serve(policyObservation());
  const {container,getByText}=render(HouseholdObservation);
  await waitFor(()=>expect(getByText('Observed greywater policy')).toBeTruthy());
  expect(container.textContent).toContain('matching block');expect(container.textContent).toContain('after dark');
  expect(container.textContent).toContain('Action eligibility and performance benefits remain unknown');
  expect(container.querySelector('button, form, input, select')).toBeNull();
});
it('expires the displayed owner observation at its original clock independently of polling', async () => {
  const { policyObservation } = await import('../fixtures/household-observation.js');
  const observation = policyObservation();
  serve(observation);
  const { container } = render(HouseholdObservation);
  publish({ observation }, AT + 120000);
  await waitFor(() => expect(container.textContent).toContain('Owner policy observation is stale'));
});

it.each(['v1','v2'])('does not revive automated qualification surfaces from retained %s originals',async version=>{
 const {qualificationObservation}=await import('../fixtures/household-qualification.js');const view=qualificationObservation();
 if(version==='v2'){view.qualification_report.schema='earthship-household-intent-qualification/v2';view.qualification_report.families=view.qualification_report.families.filter(f=>f.intent_type!=='RUN_FEEDER_CYCLE');}
 serve(view);const {container,getByText}=render(HouseholdObservation);
 await waitFor(()=>expect(getByText('Shadow')).toBeTruthy());
 expect(container.querySelector('section[aria-label="Intent qualification"]')).toBeNull();
 expect(container.textContent).not.toContain('Selected shadow proposals:');
 expect(container.textContent).toContain(view.snapshot_id);
});

it('shows chronological counts without claiming independent evidence or actuator permission',async()=>{
 const {default:summary}=await import('../fixtures/household-chronology.json');
 publish({ chronology: summary }, Date.parse(summary.generated_at));
 const {container,getByText}=render(HouseholdObservation);
 await waitFor(()=>expect(getByText('3 original decisions')).toBeTruthy());
 expect(container.textContent).toContain('2 Denver origin days');expect(container.textContent).toContain('2 non-overlapping forecast windows');
 expect(container.textContent).toContain('Statistical independence and action benefits remain unqualified');
 expect(container.querySelector('button, form, input, select')).toBeNull();
});

it('excludes even a selected feeder original from automated suggestion and proposal surfaces',async()=>{
 const row=observation();const feeder=proposal();Object.assign(feeder,{selected:true,decision_status:'accepted',decision_reason:null,hard_checks:[]});row.proposals=[feeder];serve(row);
 const {container,getByText}=render(HouseholdObservation);
 await waitFor(()=>expect(getByText('Shadow')).toBeTruthy());
 expect(container.textContent).not.toContain('RUN_FEEDER_CYCLE');
 expect(container.textContent).not.toContain('Selected shadow proposals:');
 expect(getByText('No action selected')).toBeTruthy();
});
