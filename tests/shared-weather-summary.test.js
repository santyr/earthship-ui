import {it,expect} from 'vitest';
import {readFileSync} from 'node:fs';
import {parseHouseholdState} from '../src/lib/household/state.js';
import {sharedWeatherSummary} from '../src/lib/household/sharedWeatherSummary.js';
const raw=readFileSync('tests/fixtures/shared-state-fitted-weather.json','utf8');
const now=Date.parse('2026-01-16T09:31:00Z');
it('uses validated weather identity and preserves original clocks under held-state expiry',async()=>{
 const state=await parseHouseholdState(raw,{nowMs:now});expect(state).not.toBeNull();
 const before=JSON.stringify(state),view=sharedWeatherSummary(state,now);
 expect(view.days.length).toBeGreaterThan(1);expect(view.weatherId).toBe(state.forecast.weather.weather_id);
 expect(view.bundleId).toBe(state.forecast.bundle_id);expect(view.issuedAt).toBe(state.forecast.weather.origin);
 const expired=sharedWeatherSummary(state,Date.parse(state.forecast.weather.valid_until));
 expect(expired.days).toEqual([]);expect(expired.validUntil).toBe(view.validUntil);expect(JSON.stringify(state)).toBe(before);
});
it('rejects raw unvalidated weather and never falls back to scalar Items',()=>{
 expect(sharedWeatherSummary(JSON.parse(raw),now).days).toEqual([]);
 expect(sharedWeatherSummary(null,now).days).toEqual([]);
});
