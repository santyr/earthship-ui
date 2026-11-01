import {uniqueObjectKeys} from '../household/observation.js';
import {wireTree} from '../household/stateIntegrity.js';
import {sha256Fallback} from '../household/stateSha256.js';
import {selectForecastProduct} from '../household/state.js';
import {selectedDailyPv} from './selectedDailyPv.js';
import {sharedStorageForecast} from '../household/stateViews.js';

const check=v=>{if(!v)throw Error('shared_analytics_forecast_invalid');};
const exact=(v,keys)=>check(v&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).length===keys.length&&keys.every(k=>Object.hasOwn(v,k)));
const fields=s=>s.split(' ');
const stamp=v=>{check(typeof v==='string'&&/^\d{4}-\d\d-\d\dT.*(?:Z|[+-]\d\d:\d\d)$/.test(v));const t=Date.parse(v);check(Number.isFinite(t));return t;};
const pin=v=>check(typeof v==='string'&&/^[a-f0-9]{64}$/.test(v));
const number=(v,min,max)=>check(typeof v==='number'&&Number.isFinite(v)&&v>=min&&v<=max);
const localDate=t=>new Intl.DateTimeFormat('en-CA',{timeZone:'America/Denver',year:'numeric',month:'2-digit',day:'2-digit'}).format(t);
const midnight=t=>new Intl.DateTimeFormat('en-GB',{timeZone:'America/Denver',hourCycle:'h23',hour:'2-digit',minute:'2-digit',second:'2-digit'}).format(t)==='00:00:00'&&t%1000===0;

function original(raw,nowMs){
 check(typeof raw==='string'&&new TextEncoder().encode(raw).length<=8192);
 uniqueObjectKeys(raw);const p=JSON.parse(raw);
 exact(p,fields('schema projection_id state_id snapshot_id bundle_id scenario_id published_at issued_at valid_until timezone weather pv storage thermal automatic_actuation'));
 check(p.schema==='earthship-shared-analytics-projection/v1'&&p.automatic_actuation===false&&p.timezone==='America/Denver');
 for(const k of ['state_id','snapshot_id','projection_id'])pin(p[k]);
 const tree=wireTree(raw),entry=tree.fields.get('projection_id');let left=entry.keyStart,right=entry.end;
 if(raw[right]===',')right++;else if(raw[left-1]===',')left--;else check(false);
 check(sha256Fallback(Uint8Array.from(new TextEncoder().encode(raw.slice(0,left)+raw.slice(right))))===p.projection_id);
 const published=stamp(p.published_at);check(published<=nowMs);
 if(p.bundle_id===null){check(['scenario_id','issued_at','valid_until','weather','pv','storage','thermal'].every(k=>p[k]===null));return {p,available:false,components:{}};}
 pin(p.bundle_id);check(typeof p.scenario_id==='string'&&p.scenario_id.length>0&&p.scenario_id.length<=64);
 const issue=stamp(p.issued_at),until=stamp(p.valid_until);check(issue<=published&&issue<until);
 const components={};
 for(const name of ['weather','pv','storage','thermal']){
  const row=p[name];components[name]=false;if(row===null)continue;
  exact(row,fields(name==='weather'?'weather_id valid_until':name==='pv'?'product_id valid_until quality distribution days':'product_id entity_id physical_scope unit valid_until quality minimum minimum_at maximum maximum_at'));
  pin(row[name==='weather'?'weather_id':'product_id']);
  const expiry=stamp(row.valid_until);check(expiry>issue&&expiry<=until);components[name]=nowMs<Math.min(until,expiry);
  if(name==='weather')continue;
  check(['conditional','qualified'].includes(row.quality));
  if(name==='pv'){
   check(row.distribution==='uniform_within_native_step'&&Array.isArray(row.days)&&row.days.length===2);
   row.days.forEach((day,index)=>{
    exact(day,fields('date day_start day_end day_seconds from_at through_at scope status reason potential_kwh'));
    const date=new Date(Date.parse(localDate(issue)+'T12:00:00Z')+index*86400000).toISOString().slice(0,10);
    const next=new Date(Date.parse(date+'T12:00:00Z')+86400000).toISOString().slice(0,10);
    const start=stamp(day.day_start),end=stamp(day.day_end),requested=Math.max(start,issue);
    check(day.date===date&&midnight(start)&&midnight(end)&&localDate(start)===date&&localDate(end)===next
     &&[82800,86400,90000].includes(day.day_seconds)&&day.day_seconds===(end-start)/1000
     &&stamp(day.from_at)===requested&&stamp(day.through_at)===end&&day.scope===(requested>start?'remaining':'full_day'));
    if(day.status==='available'){check(day.reason===null);number(day.potential_kwh,0,Number.MAX_VALUE);}
    else check(day.status==='unavailable'&&day.potential_kwh===null&&typeof day.reason==='string'&&day.reason.length>0&&day.reason.length<=96);
   });
  }else{
   check(name==='storage'?row.entity_id==='battery_bank'&&row.physical_scope==='nominal_storage'&&row.unit==='percent':
    row.unit==='degF'&&(row.entity_id==='hallway'&&row.physical_scope==='model_state'||row.entity_id==='home'&&row.physical_scope==='thermal_model'));
   for(const k of ['minimum','maximum']){number(row[k],name==='storage'?0:-100,name==='storage'?100:200);check(stamp(row[k+'_at'])>=issue);}
   check(row.minimum<=row.maximum);
  }
 }
 return {p,available:nowMs<until,components};
}

export function validateSharedAnalyticsForecast(value,generatedAtMs){
 exact(value,fields('schema status reason projection'));check(value.schema==='earthship-shared-analytics-forecast/v1');
 if(value.projection===null){check(value.status==='unavailable'&&['shared_state_missing','latest_shared_marker_invalid'].includes(value.reason));return;}
 const {p,available}=original(value.projection,generatedAtMs);
 check(value.status===(available?'current':p.bundle_id?'stale':'unavailable'));
 check(value.reason===(available?null:p.bundle_id?'shared_bundle_expired':'shared_bundle_unavailable'));
}

export function currentSharedAnalyticsForecast(value,{nowMs,parentStale=false}){
 if(value.projection===null)return {...value,shared:null};
 const {p,available,components}=original(value.projection,nowMs),shared=structuredClone(p);
 for(const key of ['weather','pv','storage','thermal'])if(parentStale||!components[key])shared[key]=null;
 // Calendar rows keep their original dates/scopes. A retained previous-day
 // remainder must never become a new day's "today" forecast.
 if(shared.pv)shared.pv.days=shared.pv.days.filter(day=>day.date>=localDate(nowMs));
 return {...value,status:p.bundle_id===null?'unavailable':parentStale||!available?'stale':value.status,
  reason:p.bundle_id===null?value.reason:parentStale?'analytics_payload_stale':!available?'shared_bundle_expired':value.reason,shared};
}

/** The operational detail uses the same already validated state as Energy.
 * Stored analytics publications retain their separate as-of provenance; their
 * polling phase must not introduce a second operational forecast selection.
 */
export function sharedAnalyticsForecast(state,nowMs){
 const base={schema:'earthship-shared-analytics-forecast/v1',status:'unavailable',reason:'shared_state_missing',projection:null,shared:null};
 if(!Number.isFinite(nowMs)||!state||Date.parse(state.published_at)>nowMs)return base;
 const b=state.forecast,valid=b&&nowMs<Date.parse(b.valid_until);
 function point(target,name){
  const p=selectForecastProduct(state,{product:target,nowMs});if(!p||p.temporal_kind!=='point')return null;
  const scoped=name==='storage'?p.entity_id==='battery_bank'&&p.physical_scope==='nominal_storage'&&p.unit==='percent':
   p.unit==='degF'&&(p.entity_id==='hallway'&&p.physical_scope==='model_state'||p.entity_id==='home'&&p.physical_scope==='thermal_model');
  if(!scoped||name==='storage'&&!sharedStorageForecast(state,nowMs))return null;
  const first=Date.parse(p.origin),end=Date.parse(p.horizon_end);
  if(!p.intervals.length||Date.parse(p.intervals[0].start)!==first||Date.parse(p.intervals.at(-1).end)!==end
   ||p.intervals.some((r,i)=>!Number.isFinite(r.value)||i>0&&Date.parse(r.start)!==Date.parse(p.intervals[i-1].end)))return null;
  const rows=[...(p.initial_value===null?[]:[{value:p.initial_value,at:p.origin}]),...p.intervals.map(r=>({value:r.value,at:r.end}))];
  if(!rows.length)return null;
  const low=rows.reduce((a,r)=>r.value<a.value?r:a),high=rows.reduce((a,r)=>r.value>a.value?r:a);
  return {product_id:p.product_id,entity_id:p.entity_id,physical_scope:p.physical_scope,unit:p.unit,quality:p.quality,
   valid_until:p.valid_until,horizon_end:p.horizon_end,horizon_hours:(Date.parse(p.horizon_end)-Date.parse(p.origin))/3600000,
   minimum:low.value,minimum_at:low.at,maximum:high.value,maximum_at:high.at};
 }
 const pv=valid?selectedDailyPv(state,{nowMs}):null;
 const shared={state_id:state.state_id,snapshot_id:state.snapshot.snapshot_id,bundle_id:b?.bundle_id??null,scenario_id:b?.scenario_id??null,
  published_at:state.published_at,issued_at:b?.origin??null,valid_until:b?.valid_until??null,
  storage:valid?point('reported_soc','storage'):null,thermal:valid?point('air_temperature','thermal'):null,
  pv:pv?{product_id:pv.productId,days:pv.days.filter(day=>day.date>=localDate(nowMs)).slice(0,2).map(day=>({date:day.date,scope:day.scope,potential_kwh:day.potentialKwh}))}:null};
 return {...base,status:valid?'current':b?'stale':'unavailable',reason:valid?null:b?'shared_bundle_expired':'shared_bundle_unavailable',shared};
}
