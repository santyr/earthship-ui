import {it,expect} from 'vitest';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {parseHouseholdState} from '../src/lib/household/state.js';
import {wireTree} from '../src/lib/household/stateIntegrity.js';
import {selectSharedWeather,sharedProductionDetails} from '../src/lib/household/weather.js';
import {hourlyForecastFromDetail} from '../src/lib/weather/forecastDetail.js';
const raw=readFileSync(new URL('./fixtures/shared-state-weather-forecast.json',import.meta.url),'utf8');
const fitted=readFileSync(new URL('./fixtures/shared-state-fitted-weather.json',import.meta.url),'utf8');
const nowMs=Date.parse('2026-10-31T12:01:00Z');
const fitNow=Date.parse('2026-01-16T09:31:00Z');
function reidentify(raw,path,key){
 let node=wireTree(raw);for(const k of path)node=node.fields.get(k);
 const entry=node.fields.get(key);let left=entry.keyStart,right=entry.end;
 if(raw[right]===',')right++;else left--;
 const body=raw.slice(node.start,left)+raw.slice(right,node.end);
 const pin=createHash('sha256').update(body).digest('hex');
 return raw.slice(0,entry.start)+JSON.stringify(pin)+raw.slice(entry.end);
}
function reseal(raw){for(const [path,key] of [[['forecast','weather'],'weather_id'],[['forecast'],'bundle_id'],[[],'state_id']])raw=reidentify(raw,path,key);return raw;}

it('accepts Python wire identities and returns all ten days from one frozen selected view',async()=>{
 const state=await parseHouseholdState(raw,{nowMs});expect(state).not.toBeNull();
 const view=selectSharedWeather(state,{nowMs});expect(view.status).toBe('ready');expect(view.days).toHaveLength(10);
 expect(hourlyForecastFromDetail(view,{nowMs})).toHaveLength(14);
 expect(view.weatherId).toBe(state.forecast.weather.weather_id);expect(view.bundleId).toBe(state.forecast.bundle_id);
 expect(view.legacyFallbackAllowed).toBe(false);expect(selectSharedWeather(state,{nowMs:nowMs+1000})).toBe(view);
});

it('preserves fitted values, native wind, separate local wind means and original experimental ranges',async()=>{
 const state=await parseHouseholdState(fitted,{nowMs:fitNow});expect(state).not.toBeNull();
 const weather=selectSharedWeather(state,{nowMs:fitNow});expect(weather.status).toBe('ready');expect(weather.productionModel.status).toBe('MIXED_WITH_RAW_FALLBACK');
 const p=state.forecast.weather.production;
 const details=sharedProductionDetails(state,{issueSha256:p.issue_id,nowMs:fitNow});expect(details.state).toBe('ready');
 const local=p.points.find(r=>r.kind==='temperature_point'&&r.local!==null);
 const row=details.rows.find(r=>r.kind==='temperature'&&r.target_end===local.at);
 expect(row.local.quantiles).toEqual(local.local.quantiles);expect(row.local.point_estimate).toBe(local.local.point_estimate);
 expect(details.models[local.model_id].support).toEqual(p.models.find(m=>m.model_id===local.model_id).support);
 const h=weather.days.flatMap(d=>d.hours).find(h=>h.windStatistic==='local_hour_mean');
 expect(h.windMph).not.toBe(h.nativeWindMph);expect(Object.isFrozen(state.forecast.weather.production.points)).toBe(true);
});

it('withdraws expired shared weather and ranges without extending clocks or allowing legacy fallback',async()=>{
 const state=await parseHouseholdState(fitted,{nowMs:fitNow});const before=JSON.stringify(state.forecast.weather);
 const expiry=Date.parse(state.forecast.weather.valid_until);
 const view=selectSharedWeather(state,{nowMs:expiry});expect(view.status).toBe('unavailable');expect(view.days).toEqual([]);expect(view.legacyFallbackAllowed).toBe(false);
 expect(sharedProductionDetails(state,{nowMs:expiry,issueSha256:state.forecast.weather.production.issue_id}).state).toBe('unavailable');
 expect(JSON.stringify(state.forecast.weather)).toBe(before);
});

it('refuses switched near sources and altered fitted values even after all envelope IDs are recomputed',async()=>{
 const source=JSON.parse(raw).forecast.weather.native_source_id;
 const switched=raw.replace(`"native_source_id":"${source}"`,`"native_source_id":"${'d'.repeat(64)}"`);
 expect(await parseHouseholdState(reseal(switched),{nowMs})).toBeNull();
 const w=wireTree(fitted).fields.get('forecast').fields.get('weather').fields.get('detail').fields.get('days').children[0].fields.get('hours').children[0].fields.get('tempF');
 const changed=fitted.slice(0,w.start)+JSON.stringify(JSON.parse(fitted.slice(w.start,w.end))+1)+fitted.slice(w.end);
 expect(await parseHouseholdState(reseal(changed),{nowMs:fitNow})).toBeNull();
});

it('keeps missing or legacy shared weather unavailable and does not invent expanded production details',async()=>{
 const legacy=readFileSync(new URL('./fixtures/shared-state.json',import.meta.url),'utf8');
 const state=await parseHouseholdState(legacy,{nowMs});expect(state).not.toBeNull();
 expect(selectSharedWeather(state,{nowMs}).legacyFallbackAllowed).toBe(false);
 const fittedState=await parseHouseholdState(fitted,{nowMs:fitNow});
 expect(sharedProductionDetails(fittedState,{nowMs:fitNow,issueSha256:'e'.repeat(64)}).state).toBe('unavailable');
});
