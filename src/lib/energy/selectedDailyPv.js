import {selectForecastProduct} from '../household/state.js';
import {HOUSEHOLD_TIMEZONE} from '../site.js';
import {localDateAt} from '../weather/forecastDetail.js';
const parts=ms=>Object.fromEntries(new Intl.DateTimeFormat('en-CA',{timeZone:HOUSEHOLD_TIMEZONE,year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit',hourCycle:'h23'}).formatToParts(ms).map(p=>[p.type,p.value]));
export const nextDate=date=>new Date(Date.parse(date+'T12:00:00Z')+86400000).toISOString().slice(0,10);
export function selectedPvMidnight(date){
 const wanted=Date.parse(date+'T00:00:00Z');let at=wanted;
 for(let i=0;i<3;i++){const p=parts(at);const local=Date.parse(`${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}:${p.second}Z`);at+=wanted-local;}
 const p=parts(at);if(`${p.year}-${p.month}-${p.day}`!==date||p.hour!=='00'||p.minute!=='00'||p.second!=='00')throw Error('Local midnight unavailable');
 return at;
}
/** Validated state selector only. Constant-power native steps conserve boundary energy. */
export function selectedDailyPv(state,{nowMs=Date.now()}={}){
 if(!Number.isFinite(nowMs))return null;
 const p=selectForecastProduct(state,{product:'potential_pv',nowMs}),b=state?.forecast;
 if(!p)return null;
 if(p.entity_id!=='pv_array'||p.physical_scope!=='array_dc'||p.unit!=='kWh'||p.temporal_kind!=='interval_total'||p.intervals.some(r=>typeof r.value!=='number'||!Number.isFinite(r.value)||r.value<0))throw Error('Selected array DC interval energy required');
 const origin=Date.parse(b.origin),days=[];let date=localDateAt(origin,HOUSEHOLD_TIMEZONE);
 for(let i=0;i<10;i++){
  const tomorrow=nextDate(date),start=Math.max(origin,selectedPvMidnight(date)),end=selectedPvMidnight(tomorrow),slices=[];
  for(const row of p.intervals){const a=Date.parse(row.start),z=Date.parse(row.end),left=Math.max(a,start),right=Math.min(z,end);if(left<right)slices.push({start:left,end:right,value:row.value*(right-left)/(z-a)});}
  const complete=slices.length>0&&slices[0].start===start&&slices.at(-1).end===end;
  const total=slices.length?slices.reduce((sum,r)=>sum+r.value,0):null;
  days.push({date,status:complete?'available':'unavailable',reason:complete?null:'incomplete_selected_interval_coverage',potentialKwh:complete?total:null,
   fromAt:new Date(start).toISOString(),throughAt:new Date(end).toISOString(),scope:start>selectedPvMidnight(date)?'remaining':'full_day',coveredKwh:total,
   coveredFromAt:slices.length?new Date(slices[0].start).toISOString():null,coveredThroughAt:slices.length?new Date(slices.at(-1).end).toISOString():null});
  date=tomorrow;
 }
 return {schema:'earthship-daily-pv-potential/v5',provider:'selected_household_state',generatedAt:b.origin,validUntil:Date.parse(b.valid_until)<Date.parse(p.valid_until)?b.valid_until:p.valid_until,
  timezone:HOUSEHOLD_TIMEZONE,stateId:state.state_id,snapshotId:state.snapshot.snapshot_id,inputSnapshotId:b.input_snapshot_id,bundleId:b.bundle_id,scenarioId:b.scenario_id,
  productId:p.product_id,horizonEnd:p.horizon_end,distribution:'uniform_within_native_step',confidence:'conditional_selected_intervals',automatic_actuation:false,physical_calibration_qualified:false,days};
}

export function validSelectedDailyPv(v,{nowMs=Date.now()}={}){
 const keys='schema provider generatedAt validUntil timezone stateId snapshotId inputSnapshotId bundleId scenarioId productId horizonEnd distribution confidence automatic_actuation physical_calibration_qualified days'.split(' ');
 const shape=(x,ks)=>x&&typeof x==='object'&&!Array.isArray(x)&&Object.keys(x).length===ks.length&&ks.every(k=>Object.hasOwn(x,k));
 const hash=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x),num=x=>typeof x==='number'&&Number.isFinite(x)&&x>=0;
 if(!shape(v,keys)||v.schema!=='earthship-daily-pv-potential/v5'||v.provider!=='selected_household_state'||v.timezone!==HOUSEHOLD_TIMEZONE||v.distribution!=='uniform_within_native_step'||v.confidence!=='conditional_selected_intervals'||v.automatic_actuation!==false||v.physical_calibration_qualified!==false
  ||!['stateId','snapshotId','inputSnapshotId','bundleId','productId'].every(k=>hash(v[k]))||typeof v.scenarioId!=='string'||!/^[a-zA-Z0-9_-]{1,128}$/.test(v.scenarioId)||!Number.isFinite(nowMs))return false;
 const origin=Date.parse(v.generatedAt),until=Date.parse(v.validUntil),horizon=Date.parse(v.horizonEnd);
 if(![origin,until,horizon].every(Number.isFinite)||origin>nowMs||until<=origin||until<=nowMs||horizon<=origin||!Array.isArray(v.days)||v.days.length!==10)return false;
 let date=localDateAt(origin,HOUSEHOLD_TIMEZONE);
 for(const d of v.days){
  if(!shape(d,'date status reason potentialKwh fromAt throughAt scope coveredKwh coveredFromAt coveredThroughAt'.split(' '))||d.date!==date)return false;
  const start=Math.max(origin,selectedPvMidnight(date)),end=selectedPvMidnight(nextDate(date));
  if(Date.parse(d.fromAt)!==start||Date.parse(d.throughAt)!==end||d.scope!==(start>selectedPvMidnight(date)?'remaining':'full_day'))return false;
  if(d.coveredKwh===null){if(d.coveredFromAt!==null||d.coveredThroughAt!==null)return false;}
  else if(!num(d.coveredKwh)||Date.parse(d.coveredFromAt)<start||Date.parse(d.coveredThroughAt)>Math.min(end,horizon)||!Number.isFinite(Date.parse(d.coveredFromAt))||!Number.isFinite(Date.parse(d.coveredThroughAt))||Date.parse(d.coveredFromAt)>=Date.parse(d.coveredThroughAt))return false;
  if(d.status==='available'){
   if(!num(d.potentialKwh)||d.potentialKwh!==d.coveredKwh||d.reason!==null||Date.parse(d.coveredFromAt)!==start||Date.parse(d.coveredThroughAt)!==end)return false;
  }else if(d.status!=='unavailable'||d.potentialKwh!==null||d.reason!=='incomplete_selected_interval_coverage')return false;
  date=nextDate(date);
 }
 return true;
}
