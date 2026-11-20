import {it,expect} from 'vitest';
import {readFileSync} from 'node:fs';
import {parseHouseholdState} from '../src/lib/household/state.js';
import {sharedEnergyForecast,sharedStorageForecast,sharedThermalForecast} from '../src/lib/household/stateViews.js';
it('restores the thermal card from selected products without inventing observations or intervals',async()=>{
 const now=Date.parse('2026-10-31T12:01:00Z');
 const state=await parseHouseholdState(readFileSync(new URL('./fixtures/shared-state-full-forecast.json',import.meta.url),'utf8'),{nowMs:now});
 const result=sharedThermalForecast(state,now);
 expect(result.state).toBe('ready');expect(result.bundleId).toBe(state.forecast.bundle_id);
 expect(result.hallwayHigh).toBe(80);expect(result.hallwayLow).toBe(68.5);
 expect(result.trajectory).toHaveLength(24);expect(result.observed).toEqual([]);expect(result.uncertaintyMode).toBe('none');
 expect(result.trajectory.every(r=>r.lowF===null&&r.highF===null&&r.actions.length===0)).toBe(true);
 expect(result.actionConfidence).toBe('withheld');expect(result.modelCreatedAtMs).toBeNull();
 expect(sharedThermalForecast(state,Date.parse('2026-10-31T12:15:00Z')).state).toBe('unavailable');
 const damaged=structuredClone(state);damaged.forecast.products.find(p=>p.target==='mass_temperature').intervals.pop();
 expect(sharedThermalForecast(damaged,now).state).toBe('unavailable');
});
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

it('keeps rolling 24-hour energy and eight periods unchanged when the selected PV horizon extends',async()=>{
 const now=Date.parse('2026-10-31T12:01:00Z');
 const state=structuredClone(await parseHouseholdState(readFileSync(new URL('./fixtures/shared-state-forecast.json',import.meta.url),'utf8'),{nowMs:now}));
 const before=sharedEnergyForecast(state,now),storage=sharedStorageForecast(state,now);
 const p=state.forecast.products.find(p=>p.target==='potential_pv');
 const start=Date.parse(p.intervals.at(-1).end);
 for(let i=0;i<200;i++)p.intervals.push({start:new Date(start+i*3600000).toISOString(),end:new Date(start+(i+1)*3600000).toISOString(),value:5});
 p.horizon_end=p.intervals.at(-1).end;
 expect(sharedEnergyForecast(state,now)).toEqual(before);
 expect(sharedStorageForecast(state,now)).toEqual(storage);
 expect(sharedEnergyForecast(state,now).periods).toHaveLength(8);
});

it('withholds a missing, partial, or differently scoped PV remainder without hiding rolling PV',()=>{
 const state=JSON.parse(readFileSync(new URL('./fixtures/shared-state-forecast.json',import.meta.url),'utf8'));
 const now=Date.parse(state.published_at);
 for(const damage of ['empty','late start','early end','wrong unit','wrong scope']){
   const changed=structuredClone(state);
   const r=changed.forecast.products.find(p=>p.target==='remaining_day_potential_pv');
   if(damage==='empty')r.intervals=[];
   if(damage==='late start')r.intervals.shift();
   if(damage==='early end')r.intervals.pop();
   if(damage==='wrong unit')r.unit='Wh';
   if(damage==='wrong scope')r.physical_scope='modeled_capture';
   const view=sharedEnergyForecast(changed,now);
   expect(view.potential24hKwh).toBe(24);
   expect(view.potentialRemainingTodayKwh,damage).toBeNull();
 }
});

it('conserves constant-power native PV energy across three-hour display boundaries',()=>{
 const state=JSON.parse(readFileSync(new URL('./fixtures/shared-state-forecast.json',import.meta.url),'utf8'));
 const product=state.forecast.products.find(p=>p.target==='potential_pv');
 const origin=Date.parse(product.origin);
 product.intervals=Array.from({length:12},(_,i)=>({
   start:new Date(origin+i*7200000).toISOString(),end:new Date(origin+(i+1)*7200000).toISOString(),value:i+1
 }));
 const view=sharedEnergyForecast(state,origin);
 expect(view.periods.map(p=>p.pv)).toEqual([2,4,6.5,8.5,11,13,15.5,17.5]);
 expect(view.periods.reduce((total,p)=>total+p.pv,0)).toBe(view.potential24hKwh);
});
