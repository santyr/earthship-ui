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
import SharedSummary from '../../src/screens/SharedSummary.svelte';
import {tick} from 'svelte';
afterEach(()=>{cleanup();vi.useRealTimers();vi.unstubAllGlobals()});
it('withdraws held forecast values on the existing client clock without another state update',async()=>{
 vi.useFakeTimers();vi.setSystemTime(new Date('2026-10-31T12:01:00Z'));
 const state=JSON.parse(readFileSync('tests/fixtures/shared-state-full-forecast.json','utf8'));
 const fetch=vi.fn();vi.stubGlobal('fetch',fetch);operationalHouseholdState.set(state);
 const view=render(SharedSummary);await tick();
 expect(view.container.textContent).toContain('9.0%');
 expect(view.container.querySelector('button,input,form,select,a')).toBeNull();
 expect(view.container.querySelector('section').dataset.bundleId).toBe(state.forecast.bundle_id);
 await vi.advanceTimersByTimeAsync(Date.parse(state.forecast.valid_until)-Date.now()+1000);await tick();
 expect(view.container.textContent).toContain('unavailable or expired');
 expect(view.container.textContent).not.toContain('9.0%');
 expect(fetch).not.toHaveBeenCalled();
 view.unmount();expect(vi.getTimerCount()).toBe(0);
});
