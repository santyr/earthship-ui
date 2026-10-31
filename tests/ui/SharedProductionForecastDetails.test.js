// @vitest-environment jsdom
import {cleanup,render,screen,fireEvent} from '@testing-library/svelte';
import {afterEach,beforeEach,it,expect,vi} from 'vitest';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
vi.mock('svelte',async()=>import('../../node_modules/svelte/src/index-client.js'));
vi.mock('../../src/lib/household/stateMode.js',async()=>{
 const {writable}=await import('svelte/store');return {SHARED_STATE_ENABLED:true,operationalHouseholdState:writable(null),householdStateClock:writable(0)};
});
vi.mock('../../src/lib/weather/productionState.js',()=>{
 const forbidden={subscribe(){throw Error('independent production forecast subscription in shared mode');}};
 return {productionWeatherRaw:forbidden,productionWeatherClock:forbidden};
});
import {operationalHouseholdState,householdStateClock} from '../../src/lib/household/stateMode.js';
import {parseHouseholdState} from '../../src/lib/household/state.js';
import ProductionForecastDetails from '../../src/lib/ui/ProductionForecastDetails.svelte';
const raw=readFileSync(resolve('tests/fixtures/shared-state-fitted-weather.json'),'utf8');
const nowMs=Date.parse('2026-01-16T09:31:00Z');let state;
beforeEach(async()=>{state=await parseHouseholdState(raw,{nowMs});operationalHouseholdState.set(state);householdStateClock.set(nowMs);});
afterEach(()=>cleanup());
it('shows the shared fitted points, experimental ranges and support without a legacy subscription',async()=>{
 const p=state.forecast.weather.production;
 render(ProductionForecastDetails,{issueSha256:p.issue_id});
 expect(screen.getByText(/Local temperature mean/)).toBeTruthy();
 expect(screen.getByText(/Local p10–p90/)).toBeTruthy();
 expect(screen.getByText(/local target dates/)).toBeTruthy();
 expect(screen.getByText(/Values and ranges come from the selected shared forecast/)).toBeTruthy();
 const wind=p.points.find(r=>r.kind==='wind_hour_mean');
 await fireEvent.change(screen.getByRole('combobox',{name:'Production forecast hour'}),{target:{value:wind.at}});
 expect(screen.getByText(/Local station hourly wind mean/)).toBeTruthy();
});
it('withdraws ranges when their shared forecast expires',async()=>{
 render(ProductionForecastDetails,{issueSha256:state.forecast.weather.production.issue_id});
 householdStateClock.set(Date.parse(state.forecast.weather.valid_until));
 await screen.findByRole('status');expect(screen.getByRole('status').textContent).toContain('Production ranges unavailable');
});
