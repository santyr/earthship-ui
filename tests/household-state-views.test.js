import {it,expect} from 'vitest';
import {readFileSync} from 'node:fs';
import {parseHouseholdState} from '../src/lib/household/state.js';
import {sharedEnergyForecast,sharedStorageForecast} from '../src/lib/household/stateViews.js';
it('PV, capture and SoC use the same bundle and retain a low trough before recovery',async()=>{
 const now=Date.parse('2026-10-31T12:01:00Z');const raw=readFileSync(new URL('./fixtures/shared-state-forecast.json',import.meta.url),'utf8');const state=await parseHouseholdState(raw,{nowMs:now});
 const pv=sharedEnergyForecast(state,now),soc=sharedStorageForecast(state,now);
 expect(pv.potential24hKwh).toBe(24);expect(pv.captured24hKwh).toBe(18);expect(pv.curtailment24hKwh).toBe(6);expect(pv.potentialRemainingTodayKwh).toBe(18);
 expect(Math.min(...soc.points.map(p=>p[1]))).toBe(9);expect(soc.points.at(-1)[1]).toBe(95);
 expect(sharedEnergyForecast(state,Date.parse('2026-10-31T12:15:00Z'))).toBeNull();
});
it('exposes the issued risk separately from the later recovery and withdraws advice on expiry',async()=>{
 const {selectHouseholdAdvice}=await import('../src/lib/household/state.js');
 const nowMs=Date.parse('2026-10-31T12:01:00Z');const state=await parseHouseholdState(readFileSync(new URL('./fixtures/shared-state-forecast.json',import.meta.url),'utf8'),{nowMs});
 expect(selectHouseholdAdvice(state,{nowMs}).outlook.status).toBe('cutoff_risk');expect(selectHouseholdAdvice(state,{nowMs:Date.parse('2026-10-31T12:15:00Z')})).toBeNull();
});
