// @vitest-environment jsdom
import { cleanup, render, waitFor } from '@testing-library/svelte';
import { afterEach, expect, it, vi } from 'vitest';
vi.mock('svelte', async () => import('../../node_modules/svelte/src/index-client.js'));
import HouseholdObservation from '../../src/lib/ui/HouseholdObservation.svelte';
import { presentationScope } from '../../src/lib/presentation/state.js';
import { prepareHouseholdInspection } from '../../src/server/presentation/householdInspection.js';
import { separateAdvice, ADVICE_AT } from '../fixtures/household-separate-advice.js';

vi.mock('../../src/lib/presentation/state.js', async () => {
  const { writable } = await import('svelte/store');
  const inspection = writable({ snapshot: null });
  return { presentationScope: () => inspection };
});

const scope = presentationScope('household-inspection');
afterEach(() => { cleanup(); scope.set({ snapshot: null }); });

it.each([false, true])('renders separate advice honestly with model-present=%s and no command affordance', async shadow => {
  const row = separateAdvice({ shadow });
  const update = nowMs => scope.set({ snapshot: prepareHouseholdInspection({ observation: JSON.stringify(row) }, { nowMs }) });
  update(ADVICE_AT);
  const { container, getByText } = render(HouseholdObservation);
  await waitFor(() => expect(getByText('Human advice is separate')).toBeTruthy());
  expect(container.textContent).toContain('No command proposals are generated');
  expect(container.textContent).toContain('No intent families are assessed');
  expect(container.textContent).toContain('Effects unqualified');
  expect(container.textContent).toContain(row.snapshot_id);
  expect(container.textContent).toContain('input incomplete');
  expect(container.querySelector('button, form, input, select')).toBeNull();
  update(ADVICE_AT + 40000);
  await waitFor(() => expect(getByText('Original plan expired')).toBeTruthy());
  expect(container.textContent).toContain(row.receipt_sha256);
});
