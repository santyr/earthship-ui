import {selectForecastProduct} from './state.js';
import {HOUSEHOLD_TIMEZONE} from '../site.js';
import {localDateAt} from '../weather/forecastDetail.js';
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
 if(!p||p.entity_id!=='battery_bank'||p.physical_scope!=='nominal_storage'||p.unit!=='percent'||p.temporal_kind!=='point'
  ||!Number.isFinite(p.initial_value)||p.initial_value<0||p.initial_value>100||Date.parse(p.available_at)>nowMs)return null;
 const origin=Date.parse(p.origin),end=Date.parse(p.horizon_end),hours=(end-origin)/3600000;
 // Every elapsed hour remains mandatory. A 24-hour issue may also
 // include the first cutoff and the minimum and maximum between hours.
 if(![24,72].includes(hours)||p.intervals.length<hours||p.intervals.length>hours+(hours===24?3:0))return null;
 let cursor=origin,next=origin+3600000;
 const extra=[];
 for(const r of p.intervals){
  const stop=Date.parse(r.end);
  if(Date.parse(r.start)!==cursor||!(cursor<stop&&stop<=next)||!Number.isFinite(r.value)||r.value<0||r.value>100)return null;
  if(stop===next)next+=3600000;
  else extra.push(r);
  cursor=stop;
 }
 if(cursor!==end)return null;
 if(extra.length){
  const pv=state.forecast.products.find(product=>product.target==='potential_pv');
  const rows=[{value:p.initial_value},...p.intervals];
  const allowed=new Set([rows.find(r=>r.value<=10),rows.reduce((a,r)=>r.value<a.value?r:a),rows.reduce((a,r)=>r.value>a.value?r:a)]);
  if(!pv||pv.origin!==p.origin||extra.some(r=>!allowed.has(r)||!pv.intervals.some(i=>Date.parse(i.end)===Date.parse(r.end))))return null;
 }
 const view={source:'shared_selected_baseline',basis:'Shared selected forecast · conditional nominal storage',issuedAtMs:origin,validUntilMs:Date.parse(p.valid_until),
  points:[[origin,p.initial_value],...p.intervals.map(r=>[Date.parse(r.end),r.value])]};
 return hours===24&&!extra.length?view:{...view,
  schema:hours===24?'earthship-shared-storage-display/v3':'earthship-shared-storage-display/v2',horizonHours:hours,horizonEndMs:end,
  stateId:state.state_id,bundleId:state.forecast.bundle_id,productId:p.product_id};
}

// An interval total is uniform within its source step. Never substitute a
// point sample, omit holes, or extrapolate past the end of the last step.
export function rollingEnergy(product,origin,end,unit='kWh'){
 if(!product||product.temporal_kind!=='interval_total'||product.unit!==unit||Date.parse(product.origin)!==origin)return null;
 let cursor=origin,total=0;const rows=[];
 for(const r of product.intervals){
  const start=Date.parse(r.start),stop=Date.parse(r.end);
  if(start!==cursor||!Number.isFinite(stop)||stop<=start||!Number.isFinite(r.value)||r.value<0)return null;
  const through=Math.min(stop,end),value=through===stop?r.value:r.value*(through-start)/(stop-start);
  rows.push({start,end:through,value});total+=value;cursor=stop;
  if(stop>=end)return {total,rows};
 }
 return null;
}
export function energyBuckets(window,origin,periodMs){
 const buckets=new Map();
 for(const row of window.rows){
  for(let start=row.start;start<row.end;){
   const index=Math.floor((start-origin)/periodMs);
   const stop=Math.min(row.end,origin+(index+1)*periodMs);
   const fraction=(stop-start)/(row.end-row.start);
   buckets.set(index,(buckets.get(index)??0)+row.value*fraction);
   start=stop;
  }
 }
 return buckets;
}
// Only compare supported totals on the same boundary. A larger capture
// cannot establish zero spare power. The tolerance covers summation noise.
export function unusedPotential(potential, capture){
 if(!Number.isFinite(potential)||!Number.isFinite(capture)||potential<0||capture<0||capture>potential+1e-8)return null;
 return Math.max(0,potential-capture);
}
export function sharedEnergyForecast(state,nowMs){
 const pv=selectForecastProduct(state,{product:'potential_pv',nowMs});
 if(!pv||pv.entity_id!=='pv_array'||pv.physical_scope!=='array_dc')return null;
 const captured=selectForecastProduct(state,{product:'captured_pv',nowMs});
 const formatter=new Intl.DateTimeFormat('en-US',{timeZone:HOUSEHOLD_TIMEZONE,hour:'numeric',minute:'2-digit'});
 const remainingProduct=selectForecastProduct(state,{product:'remaining_day_potential_pv',nowMs});
 const origin=Date.parse(pv.origin),end=origin+24*3600000,window=rollingEnergy(pv,origin,end);
 if(!window)return null;
 // The remainder is issued for the origin's local day. Its calendar deadline
 // is independent of the rolling forecast's source expiry.
 const midnight=Date.parse(remainingProduct?.intervals.at(-1)?.end);
 const originDate=localDateAt(origin,HOUSEHOLD_TIMEZONE);
 const supported=remainingProduct?.entity_id==='pv_array'&&remainingProduct.physical_scope==='array_dc'
  &&remainingProduct.parent_ids?.length===1&&remainingProduct.parent_ids[0]===pv.product_id
  &&Number.isFinite(midnight)&&nowMs<midnight&&localDateAt(midnight-1,HOUSEHOLD_TIMEZONE)===originDate
  &&localDateAt(midnight,HOUSEHOLD_TIMEZONE)!==originDate;
 const remaining=supported?rollingEnergy(remainingProduct,origin,midnight)?.total??null:null;
 const total=window.total;
 const periodMs=3*3600000,buckets=energyBuckets(window,origin,periodMs);
 const cap=captured?.entity_id==='pv_array'&&captured.physical_scope==='modeled_capture'?rollingEnergy(captured,origin,end)?.total??null:null;
 const unused=unusedPotential(total,cap);
 const max=Math.max(1,...buckets.values());
 return {issuedAt:pv.origin,potentialRemainingTodayKwh:remaining,remainingDayEndMs:remaining===null?null:midnight,potential24hKwh:total,captured24hKwh:cap,
  curtailment24hKwh:unused,curtailmentPct:unused===null?null:total>0?unused/total*100:0,
  periods:[...buckets].map(([i,value])=>({at:new Date(origin+i*periodMs).toISOString(),label:formatter.format(origin+i*periodMs).replace(' ','').toLowerCase(),pv:value,pct:value?Math.max(2,value/max*100):0}))};
}
