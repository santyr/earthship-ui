// @vitest-environment jsdom
import {render,cleanup} from '@testing-library/svelte';
import {afterEach,it,expect,vi} from 'vitest';
import {readFileSync} from 'node:fs';
vi.mock('svelte',async()=>import('../../node_modules/svelte/src/index-client.js'));
vi.mock('../../src/lib/household/stateMode.js',async()=>{
 const {writable}=await import('svelte/store');
 const {createRecommendationState}=await import('../../src/lib/household/readTransport.js');
 return {operationalHouseholdState:writable(null),householdStateClock:createRecommendationState().clock};
});
import {operationalHouseholdState} from '../../src/lib/household/stateMode.js';
import SharedWeather from '../../src/screens/SharedWeather.svelte';
import {parseHouseholdState} from '../../src/lib/household/state.js';
import {tick} from 'svelte';
afterEach(()=>{cleanup();vi.useRealTimers();vi.unstubAllGlobals()});
it('withdraws held forecast values on the existing client clock without another state update',async()=>{
 vi.useFakeTimers();vi.setSystemTime(new Date('2026-01-16T09:31:00Z'));
 const state=await parseHouseholdState(readFileSync('tests/fixtures/shared-state-fitted-weather.json','utf8'),{nowMs:Date.now()});
 const fetch=vi.fn();vi.stubGlobal('fetch',fetch);operationalHouseholdState.set(state);
 const view=render(SharedWeather);await tick();
 expect(view.container.querySelectorAll('article').length).toBeGreaterThan(1);expect(view.container.textContent).toContain('Wind 1–2 mph');expect(view.container.textContent).not.toContain('Precipitation probability: Unavailable');expect(view.container.textContent).toContain('UV forecast unavailable');
 expect(view.container.querySelector('button,input,form,select,a')).toBeNull();
 expect(view.container.querySelector('section').dataset.bundleId).toBe(state.forecast.bundle_id);
 await vi.advanceTimersByTimeAsync(Date.parse(state.forecast.valid_until)-Date.now()+1000);await tick();
 expect(view.container.textContent).toContain('unavailable or expired');
 expect(view.container.querySelector('article')).toBeNull();expect(view.container.querySelector('section').dataset.stateId).toBe(state.state_id);
 expect(fetch).not.toHaveBeenCalled();
 view.unmount();expect(vi.getTimerCount()).toBe(0);
});
