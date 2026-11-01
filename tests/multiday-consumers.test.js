import {it,expect} from 'vitest';
import {readFileSync} from 'node:fs';
import {parseHouseholdState} from '../src/lib/household/state.js';
import {sharedStorageForecast,sharedEnergyForecast,sharedThermalForecast} from '../src/lib/household/stateViews.js';
import {sharedAnalyticsForecast} from '../src/lib/energy/sharedAnalyticsForecast.js';
import {predictedLowSoc} from '../src/lib/energy/storageForecast.js';
import {buildHistoryOption} from '../src/lib/charts/options.js';

const now=Date.parse('2026-10-31T12:01:00Z');
const load=()=>parseHouseholdState(readFileSync(new URL('./fixtures/shared-state-multiday.json',import.meta.url),'utf8'),{nowMs:now});
const chart=forecast=>buildHistoryOption({series:[{name:'BMS_SOC',label:'SoC'}],pointsPerSeries:[[{time:now-60000,state:80}]],widthPx:600,nowMs:now,socForecast:forecast});

it('reads backend-sealed 72-hour storage while retaining separate 24-hour thermal scope',async()=>{
 const state=await load();expect(state).not.toBeNull();
 const soc=sharedStorageForecast(state,now),thermal=sharedThermalForecast(state,now);
 expect(soc.schema).toBe('earthship-shared-storage-display/v2');expect(soc.horizonHours).toBe(72);expect(soc.points).toHaveLength(73);
 expect(soc.horizonEndMs-soc.issuedAtMs).toBe(72*3600000);expect(soc.bundleId).toBe(state.forecast.bundle_id);
 expect(thermal.trajectory).toHaveLength(24);expect(predictedLowSoc(soc,now)[1]).toBe(0);
 const option=chart(soc);expect(option.series).toHaveLength(2);expect(option.series[1].data).toHaveLength(73);
 expect(option.series[0].data).toEqual([[now-60000,80,80]]);expect(option.series[1].lineStyle.type).toBe('dashed');
 expect(option.yAxis.min).toBe(0);expect(option.yAxis.max).toBe(100);
});

it('keeps narrow and flat measured SoC ranges dynamic within physical percentage limits',()=>{
 const options=values=>buildHistoryOption({series:[{name:'BMS_SOC'}],pointsPerSeries:[values.map((state,i)=>({time:now-60000+i*30000,state}))],widthPx:600,nowMs:now});
 const narrow=options([98,99]);expect(narrow.yAxis.min).toBeGreaterThan(90);expect(narrow.yAxis.max).toBeLessThanOrEqual(100);
 for(const value of [0,80,100]){const axis=options([value,value]).yAxis;expect(axis.min).toBeLessThan(axis.max);expect(axis.min).toBeGreaterThanOrEqual(0);expect(axis.max).toBeLessThanOrEqual(100);}
 expect(options([100,130]).yAxis.max).toBeUndefined();
});

it('does not mislabel three days of captured energy as next-24-hour capture',async()=>{
 const state=await load(),energy=sharedEnergyForecast(state,now);
 expect(energy.potential24hKwh).toBe(0);expect(energy.captured24hKwh).toBe(0);expect(energy.curtailment24hKwh).toBe(0);
 expect(state.forecast.products.find(p=>p.target==='captured_pv').intervals.reduce((s,r)=>s+r.value,0)).toBeGreaterThan(0);
 expect(energy.periods).toHaveLength(8);
 const short=structuredClone(state);short.forecast.products.find(p=>p.target==='captured_pv').intervals.splice(12);
 expect(sharedEnergyForecast(short,now).captured24hKwh).toBeNull();
});

it('rejects shortened, gapped, wrong-scope and future storage rather than inventing a horizon',async()=>{
 const original=await load();
 for(const change of [p=>p.intervals.pop(),p=>p.intervals[1].start=p.intervals[0].start,p=>p.unit='kWh',p=>p.available_at='2026-10-31T12:02:00Z']){
  const state=structuredClone(original);change(state.forecast.products.find(p=>p.target==='reported_soc'));
  expect(sharedStorageForecast(state,now)).toBeNull();
  expect(sharedAnalyticsForecast(state,now).shared.storage).toBeNull();
 }
 expect(sharedStorageForecast(original,Date.parse(original.forecast.valid_until))).toBeNull();
});

it('requires the explicit version and consistent IDs/horizon before drawing 73 points',async()=>{
 const forecast=sharedStorageForecast(await load(),now);
 for(const bad of [{...forecast,schema:undefined},{...forecast,horizonHours:24},{...forecast,horizonEndMs:forecast.horizonEndMs-3600000},{...forecast,productId:null},{...forecast,points:forecast.points.slice(0,25)}]){
  expect(chart(bad).series).toHaveLength(1);
 }
});

it('exposes independently scoped analytics summaries without extending thermal coverage',async()=>{
 const state=await load(),view=sharedAnalyticsForecast(state,now);
 expect(view.shared.storage.horizon_hours).toBe(72);expect(view.shared.thermal.horizon_hours).toBe(24);
 expect(view.shared.storage.horizon_end).toBe(state.forecast.products.find(p=>p.target==='reported_soc').horizon_end);
 expect(view.shared.storage.minimum).toBe(0);expect(view.shared.bundle_id).toBe(state.forecast.bundle_id);
});
