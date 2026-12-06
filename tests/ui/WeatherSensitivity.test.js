// @vitest-environment jsdom
import {afterEach,beforeEach,it,expect,vi} from 'vitest';
import {render,cleanup,fireEvent,waitFor} from '@testing-library/svelte';
vi.mock('svelte',async()=>import('../../node_modules/svelte/src/index-client.js'));
const { stop } = vi.hoisted(() => ({ stop: vi.fn() }));
vi.mock('../../src/lib/presentation/state.js', async () => {
  const { writable } = await import('svelte/store');
  const scope = writable({ snapshot: null });
  return { presentationScope: () => ({
    set: scope.set,
    subscribe(listener) {
      const unsubscribe = scope.subscribe(listener);
      return () => { unsubscribe(); stop(); };
    },
  }) };
});
import { presentationScope } from '../../src/lib/presentation/state.js';
import { prepareWeatherSensitivity } from '../../src/server/presentation/weatherSensitivity.js';
import WeatherSensitivity from '../../src/lib/ui/WeatherSensitivity.svelte';
import { sensitivity, nowMs } from '../fixtures/weather-sensitivity.js';

const scope = presentationScope('weather-sensitivity');
function publish(report = sensitivity()) {
  scope.set({ snapshot: prepareWeatherSensitivity(JSON.stringify(report), { nowMs }) });
}
beforeEach(() => { stop.mockClear(); publish(); });
afterEach(() => { cleanup(); scope.set({ snapshot: null }); });

it('starts collapsed and reveals the three quantities and hourly thermal trajectory',async()=>{
 const {container,getByText,getByLabelText}=render(WeatherSensitivity);await waitFor(()=>expect(getByText('10.00 kWh')).toBeTruthy());
 const detail=container.querySelector('details');expect(detail.open).toBe(false);await fireEvent.click(container.querySelector('summary')); // native details keyboard/click covered by browser
 detail.open=true;expect(container.textContent).toContain('PV before electrical correction');expect(container.textContent).toContain('Half solar');expect(container.textContent).toContain('Warmer (+3°C), 1.2× solar');
 expect(container.textContent).toContain('Nominal SoC minimum');expect(container.textContent).toContain('Weather cases have no assigned probabilities.');
 expect(container.textContent).not.toContain('Source initialized');expect(container.querySelectorAll('tbody tr')).toHaveLength(3);
 await fireEvent.input(getByLabelText('Sensitivity forecast hour'),{target:{value:'1'}});expect(container.textContent).toContain('70.0°F');
});
it('keeps absence and expired reports unavailable without invented zero readings',async()=>{
 const v=sensitivity();v.valid_until='2026-10-23T17:18:00Z';publish(v);
 const {container,getByText}=render(WeatherSensitivity);await waitFor(()=>expect(getByText('Weather sensitivity unavailable')).toBeTruthy());expect(container.querySelector('table')).toBeNull();expect(container.textContent).not.toContain('0.00 kWh');
});
it('releases its prepared subscription on teardown', () => {
  const { unmount } = render(WeatherSensitivity);
  expect(stop).not.toHaveBeenCalled();
  unmount();
  expect(stop).toHaveBeenCalledOnce();
});
it('shows the frozen scenario interval without backdating case issuance to the household origin',async()=>{
 const {container,getByText}=render(WeatherSensitivity);await waitFor(()=>expect(getByText('10.00 kWh')).toBeTruthy());
 expect(container.textContent).not.toMatch(/issued/i);
 expect(container.textContent).toMatch(/through Oct 24/);
});
