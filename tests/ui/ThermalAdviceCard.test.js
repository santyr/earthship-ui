// @vitest-environment jsdom
import { cleanup, render } from '@testing-library/svelte';
import { afterEach, expect, it, vi } from 'vitest';
vi.mock('svelte', async () => import('../../node_modules/svelte/src/index-client.js'));
vi.mock('../../src/lib/household/stateModeFlag.js', () => ({ SHARED_STATE_ENABLED: true }));
const subscribe = vi.hoisted(() => vi.fn(() => () => {}));
vi.mock('../../src/lib/presentation/state.js', () => ({ presentationScope: () => ({ subscribe }) }));
import ThermalModelCard from '../../src/lib/ui/ThermalModelCard.svelte';

afterEach(() => { cleanup(); vi.clearAllMocks(); });

it('renders the card snapshot’s thermal explanation and withdraws it without another subscription', async () => {
  const advice = { available: true, text: 'Hallway falling below comfort range tonight',
    reasonsLabel: 'Ventilation effects unverified', scenarioLabel: 'Baseline forecast · advice only' };
  const presentation = { unavailable: true };
  const { container, rerender } = render(ThermalModelCard, { presentation, advice });
  const summary = () => container.querySelector('.household-advice').textContent;
  expect(summary()).toBe(advice.text);
  expect(container.querySelector('.household-advice-details').textContent).toContain(advice.reasonsLabel);
  const waiting = 'Waiting for a thermal forecast with the current configuration.';
  await rerender({ presentation, advice: { ...advice, text: waiting } });
  expect(summary()).toBe(waiting);
  expect(container.textContent).not.toContain(advice.text);
  await rerender({ presentation, advice: null });
  expect(summary()).toBe('Awaiting fresh evidence');
  expect(container.textContent).not.toContain(waiting);
  expect(subscribe).not.toHaveBeenCalled();
});
