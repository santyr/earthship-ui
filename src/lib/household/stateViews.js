import {selectForecastProduct} from './state.js';
import {HOUSEHOLD_TIMEZONE} from '../site.js';
export function sharedThermalForecast(state,nowMs){
 const air=selectForecastProduct(state,{product:'air_temperature',nowMs});
 const mass=selectForecastProduct(state,{product:'mass_temperature',nowMs});
 if(!air||!mass||air.unit!=='degF'||mass.unit!=='degF'||air.origin!==mass.origin||air.intervals.length===0||air.intervals.length!==mass.intervals.length)return {state:'unavailable'};
 const trajectory=[];
 for(let i=0;i<air.intervals.length;i++){
  const a=air.intervals[i],m=mass.intervals[i];
  if(a.start!==m.start||a.end!==m.end)return {state:'unavailable'};
  trajectory.push({atMs:Date.parse(a.end),hallwayF:a.value,massF:m.value,lowF:null,highF:null,actions:[]});
 }
 const localHour=new Intl.DateTimeFormat('en-US',{timeZone:HOUSEHOLD_TIMEZONE,hour:'numeric',hourCycle:'h23'});
 const morning=trajectory.find(r=>{const h=Number(localHour.format(r.atMs));return h>=6&&h<10;});
 return {state:'ready',badge:'CONDITIONAL',confidence:'provisional',generatedAtMs:Date.parse(air.computed_at),
  modelCreatedAtMs:null,trainedThroughMs:null,artifactRevision:air.model_id,bundleId:state.forecast.bundle_id,
  hallwayHigh:Math.max(...trajectory.map(r=>r.hallwayF)),hallwayLow:Math.min(...trajectory.map(r=>r.hallwayF)),morningMass:morning?.massF??null,
  trajectory,observed:[],uncertaintyMode:'none',actionConfidence:'withheld',effect:null,ventWindow:null,baselineVentAssumption:null,
  reasons:['Selected baseline; conditional forecast.','Mass is a model state. Shade and ventilation effects remain unqualified.']};
}
export function sharedStorageForecast(state,nowMs){
 const p=selectForecastProduct(state,{product:'reported_soc',nowMs});
 if(!p||p.initial_value===null)return null;
 return {source:'shared_selected_baseline',basis:'Shared selected forecast · conditional nominal storage',issuedAtMs:Date.parse(p.origin),validUntilMs:Date.parse(p.valid_until),
  points:[[Date.parse(p.origin),p.initial_value],...p.intervals.map(r=>[Date.parse(r.end),r.value])]};
}
export function sharedEnergyForecast(state,nowMs){
 const pv=selectForecastProduct(state,{product:'potential_pv',nowMs});
 if(!pv)return null;
 const captured=selectForecastProduct(state,{product:'captured_pv',nowMs});
 const formatter=new Intl.DateTimeFormat('en-US',{timeZone:HOUSEHOLD_TIMEZONE,hour:'numeric',minute:'2-digit'});
 const remainingProduct=selectForecastProduct(state,{product:'remaining_day_potential_pv',nowMs});
 const remaining=remainingProduct?remainingProduct.intervals.reduce((sum,r)=>sum+r.value,0):null;
 const origin=Date.parse(pv.origin),end=origin+24*3600000,buckets=new Map();let total=0;
 for(const r of pv.intervals){
  const t=Date.parse(r.start),through=Math.min(Date.parse(r.end),end);
  if(t>=end||through<=t)continue;
  const value=r.value*(through-t)/(Date.parse(r.end)-t);total+=value;
  const index=Math.floor((t-origin)/(3*3600000));buckets.set(index,(buckets.get(index)??0)+value);
 }
 const cap=captured?captured.intervals.reduce((sum,r)=>sum+r.value,0):null;
 const max=Math.max(1,...buckets.values());
 return {issuedAt:pv.origin,potentialRemainingTodayKwh:remaining,potential24hKwh:total,captured24hKwh:cap,
  curtailment24hKwh:cap===null?null:Math.max(0,total-cap),curtailmentPct:cap===null?null:total>0?Math.max(0,total-cap)/total*100:0,
  periods:[...buckets].map(([i,value])=>({at:new Date(origin+i*3*3600000).toISOString(),label:formatter.format(origin+i*3*3600000).replace(' ','').toLowerCase(),pv:value,pct:value?Math.max(2,value/max*100):0}))};
}
