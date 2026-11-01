import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {expect,it} from 'vitest';
import {energyAnalyticsV4Fixture} from './fixtures/energyAnalytics.js';
import {parseEnergyAnalyticsResult} from '../src/lib/energy/analyticsResult.js';
import {validateSharedAnalyticsForecast,currentSharedAnalyticsForecast,sharedAnalyticsForecast} from '../src/lib/energy/sharedAnalyticsForecast.js';
import {selectedDailyPv} from '../src/lib/energy/selectedDailyPv.js';

const fixture=JSON.parse(readFileSync(new URL('./fixtures/shared-analytics-projection.json',import.meta.url),'utf8'));
const original=JSON.parse(fixture.projection),now=Date.parse(original.published_at);
const sharedState=JSON.parse(readFileSync(new URL('./fixtures/shared-state-full-forecast.json',import.meta.url),'utf8'));
const wrapper=()=>({schema:'earthship-shared-analytics-forecast/v1',status:'current',reason:null,projection:fixture.projection});
function payload(){const v=energyAnalyticsV4Fixture();v.schema='earthship-energy-ui/v6';v.generatedAt=original.published_at;v.forecast=wrapper();return v;}
const parse=(v,at=now)=>parseEnergyAnalyticsResult(JSON.stringify(v),at);
function seal(p){delete p.projection_id;const canonical=v=>v&&typeof v==='object'?Array.isArray(v)?`[${v.map(canonical).join(',')}]`:`{${Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+canonical(v[k])).join(',')}}`:JSON.stringify(v);p.projection_id=createHash('sha256').update(canonical(p)).digest('hex');return canonical(p);}

it('reads one identified projection while preserving measured accounting and AC',()=>{
 const v=payload(),before=structuredClone(v),r=parse(v);
 expect(r.forecast.shared.state_id).toBe(original.state_id);expect(r.forecast.shared.bundle_id).toBe(original.bundle_id);
 expect(r.forecast.shared.pv.product_id).toBe(original.pv.product_id);
 expect(r.forecast.shared.storage.minimum).toBe(original.storage.minimum);
 expect(r.energy.latest.pvKwh).toBe(v.energy.latest.pvKwh);expect(r.acLoad.latest.observedKwh).toBe(v.acLoad.latest.observedKwh);
 expect(v).toEqual(before);
});
it.each(['changed identity','expired wrapper','unknown field','legacy scalar','actuation','future publication','bad scope'])(`rejects v6 %s`,kind=>{
 const v=payload(),p=JSON.parse(v.forecast.projection);
 if(kind==='changed identity')p.state_id='f'.repeat(64);
 if(kind==='expired wrapper')v.forecast.status='stale';
 if(kind==='unknown field')p.extra=1;
 if(kind==='legacy scalar')v.forecast.pv24hKwh=999;
 if(kind==='actuation')p.automatic_actuation=true;
 if(kind==='future publication')p.published_at='2099-01-01T00:00:00Z';
 if(kind==='bad scope')p.storage.entity_id='one_module';
 if(!['expired wrapper','legacy scalar'].includes(kind))v.forecast.projection=JSON.stringify(p);
 expect(parse(v).forecast).toBeNull();
});
it('validates scope even if an invalid projection is resealed',()=>{
 const p=JSON.parse(fixture.projection);p.storage.physical_scope='whole_house';
 const v=wrapper();v.projection=seal(p);expect(()=>validateSharedAnalyticsForecast(v,now)).toThrow();
});
it('expires retained original without a fetch or numeric fallback',()=>{
 const v=payload(),raw=JSON.stringify(v),r=parse(v,Date.parse(original.valid_until));
 expect(r.forecast.status).toBe('stale');expect(r.forecast.shared.storage).toBeNull();expect(r.forecast.shared.pv).toBeNull();
 expect(r.forecast.projection).toBe(fixture.projection);expect(JSON.stringify(v)).toBe(raw);
 expect(r.energy.latest.pvKwh).toBe(v.energy.latest.pvKwh);
});
it('withholds future values when the analytics parent is stale',()=>{
 const v=wrapper(),r=currentSharedAnalyticsForecast(v,{nowMs:now,parentStale:true});
 expect(r.shared.storage).toBeNull();expect(r.shared.thermal).toBeNull();expect(r.status).toBe('stale');
});
it('keeps unavailable shared transport explicit without legacy fallback',()=>{
 const v=payload();v.forecast={schema:'earthship-shared-analytics-forecast/v1',status:'unavailable',reason:'shared_state_missing',projection:null};
 const r=parse(v);expect(r.forecast.shared).toBeNull();expect(r.forecast.status).toBe('unavailable');
});
it('preserves the Python wire identity across JSON transport',()=>{
 const v=JSON.parse(JSON.stringify(wrapper()));expect(()=>validateSharedAnalyticsForecast(v,now)).not.toThrow();
 v.projection=v.projection.replace('"state_id":','"state_id":"duplicate","state_id":');
 expect(()=>validateSharedAnalyticsForecast(v,now)).toThrow();
});

it('operational detail selects the current common state rather than a stored analytics issue',()=>{
 const state=structuredClone(sharedState),view=sharedAnalyticsForecast(state,now),daily=selectedDailyPv(state,{nowMs:now});
 expect(view.shared.state_id).toBe(state.state_id);expect(view.shared.bundle_id).toBe(state.forecast.bundle_id);
 expect(view.shared.pv.product_id).toBe(daily.productId);
 expect(view.shared.pv.days.map(d=>d.potential_kwh)).toEqual(daily.days.slice(0,2).map(d=>d.potentialKwh));
 expect(view.shared.storage.minimum).toBe(original.storage.minimum);
 expect(view.shared.thermal.entity_id).toBe(original.thermal.entity_id);
 state.state_id='f'.repeat(64);state.forecast.bundle_id='e'.repeat(64);
 const updated=sharedAnalyticsForecast(state,now);
 expect(updated.shared.state_id).toBe(state.state_id);expect(updated.shared.bundle_id).toBe(state.forecast.bundle_id);
 expect(view.shared.state_id).not.toBe(updated.shared.state_id);
});
it('missing or expired operational state cannot fall back to the database publication',()=>{
 expect(sharedAnalyticsForecast(null,now).shared).toBeNull();
 const view=sharedAnalyticsForecast(sharedState,Date.parse(sharedState.forecast.valid_until));
 expect(view.status).toBe('stale');expect(view.shared.pv).toBeNull();expect(view.shared.storage).toBeNull();
 expect(sharedAnalyticsForecast(sharedState,now-1).shared).toBeNull();
});
