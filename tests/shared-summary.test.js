import {it,expect} from 'vitest';
import {readFileSync} from 'node:fs';
import {parseHouseholdState} from '../src/lib/household/state.js';
import {sharedSummary} from '../src/lib/household/sharedSummary.js';
import {parseHash,ROUTES} from '../src/routes.js';
const raw=readFileSync(new URL('./fixtures/shared-state-full-forecast.json',import.meta.url),'utf8');
it('uses existing same-bundle selectors and withdraws held values at expiry',async()=>{
 const now=Date.parse('2026-10-31T12:01:00Z'),state=await parseHouseholdState(raw,{nowMs:now});
 const before=structuredClone(state),view=sharedSummary(state,now);
 expect(view.available).toBe(true);expect(view.bundleId).toBe(state.forecast.bundle_id);
 expect(view.minimumSocPct).toBe(9);expect(view.hallwayLowF).toBe(68.5);expect(view.hallwayHighF).toBe(80);
 const expired=sharedSummary(state,Date.parse(state.forecast.valid_until));
 expect(expired.available).toBe(false);expect(expired.minimumSocPct).toBeNull();expect(expired.potentialPvKwh).toBeNull();expect(expired.hallwayLowF).toBeNull();expect(expired.suggestions).toEqual([]);
 expect(state).toEqual(before);
});
it('has an explicit read-only route without adding a navigation/control route',()=>{
 expect(parseHash('#/shared-summary')).toBe('shared-summary');expect(ROUTES).not.toContain('shared-summary');
 expect(sharedSummary(null,Date.now()).available).toBe(false);
});
