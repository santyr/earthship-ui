import {selectForecastProduct} from './state.js';
import {HOUSEHOLD_TIMEZONE} from '../site.js';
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
 const origin=Date.parse(pv.origin),buckets=new Map();let total=0;
 for(const r of pv.intervals){
  const t=Date.parse(r.start);total+=r.value;
  const index=Math.floor((t-origin)/(3*3600000));buckets.set(index,(buckets.get(index)??0)+r.value);
 }
 const cap=captured?captured.intervals.reduce((sum,r)=>sum+r.value,0):null;
 const max=Math.max(1,...buckets.values());
 return {issuedAt:pv.origin,potentialRemainingTodayKwh:remaining,potential24hKwh:total,captured24hKwh:cap,
  curtailment24hKwh:cap===null?null:Math.max(0,total-cap),curtailmentPct:cap===null?null:total>0?Math.max(0,total-cap)/total*100:0,
  periods:[...buckets].map(([i,value])=>({at:new Date(origin+i*3*3600000).toISOString(),label:formatter.format(origin+i*3*3600000).replace(' ','').toLowerCase(),pv:value,pct:value?Math.max(2,value/max*100):0}))};
}
