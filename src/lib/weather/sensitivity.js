/** Curated deterministic weather cases. No path, model execution or probabilities. */
import {uniqueObjectKeys} from '../household/observation.js';
export const MAX_SENSITIVITY_BYTES=65536,MAX_SENSITIVITY_RECEIPT_BYTES=4096;
const HOUR=3600000,POLICY='4d1f3bfb5e8b82d460e8d2848fa78c01aed7cad06d4b21f02670fb70320990f5';
const exact=(v,keys)=>v&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).sort().join('|')===[...keys].sort().join('|');
const finite=v=>typeof v==='number'&&Number.isFinite(v),hash=v=>typeof v==='string'&&/^[a-f0-9]{64}$/.test(v);
const clock=v=>typeof v==='string'&&v.length<=64&&/^\d{4}-\d\d-\d\dT/.test(v)&&/(?:Z|[+-]\d\d:\d\d)$/.test(v)?Date.parse(v):NaN;
const range=(v,min,max)=>finite(v)&&v>=min&&v<=max,close=(a,b)=>Math.abs(a-b)<=1e-8*Math.max(1,Math.abs(a),Math.abs(b));
const unavailable=()=>({state:'unavailable',cases:[]});
function parseSharedSensitivity(p,nowMs){
 const keys=['schema','generated_at','origin','through','valid_until','source_forecast_sha256','source_initialized_at','original_report_sha256','policy_sha256','source_package_sha256','thermal_model_sha256','producer_deployment_sha256','shared_state_id','shared_bundle_id','input_snapshot_id','shared_confirmation_id','initial_soc_pct','nominal_bank_kwh','demand_basis','component_valid_until','charge_context','cases','joint_status','joint_reason','probability_claim','physical_calibration_qualified','automatic_actuation','report_sha256'];
 if(!exact(p,keys)||p.policy_sha256!==POLICY||p.probability_claim!==false||p.physical_calibration_qualified!==false||p.automatic_actuation!==false||p.joint_status!=='insufficient_evidence'||p.joint_reason!=='physical_ghi_and_complete_joint_targets_unavailable')return unavailable();
 if(!['source_forecast_sha256','original_report_sha256','source_package_sha256','producer_deployment_sha256','shared_state_id','shared_bundle_id','input_snapshot_id','shared_confirmation_id','report_sha256'].every(k=>hash(p[k]))||p.thermal_model_sha256!==null&&!hash(p.thermal_model_sha256))return unavailable();
 const origin=clock(p.origin),generated=clock(p.generated_at),through=clock(p.through),until=clock(p.valid_until),initialized=clock(p.source_initialized_at);
 if(![origin,generated,through,until,initialized].every(finite)||initialized>origin||through!==origin+24*HOUR||!(origin<=generated&&generated<=nowMs&&nowMs<until&&generated<until&&until<=origin+HOUR/4))return unavailable();
 if(p.initial_soc_pct!==null&&!range(p.initial_soc_pct,0,100)||p.nominal_bank_kwh!==null&&(!finite(p.nominal_bank_kwh)||p.nominal_bank_kwh<=0)||!['original_learned_hourly_AC_profile','unavailable'].includes(p.demand_basis)||!exact(p.component_valid_until,['pv','load','storage','thermal']))return unavailable();
 const deadlines={},states={};
 for(const key of ['pv','load','storage','thermal']){
  const raw=p.component_valid_until[key],at=raw===null?null:clock(raw);
  if(at!==null&&(!finite(at)||at<=origin||at>until))return unavailable();
  deadlines[key]=at;states[key]=at===null?'unavailable':nowMs<at?'ready':'stale';
 }
 if((p.demand_basis==='original_learned_hourly_AC_profile')!==(deadlines.load!==null)||deadlines.storage!==null&&(deadlines.pv===null||deadlines.load===null||deadlines.storage>Math.min(deadlines.pv,deadlines.load))||(p.thermal_model_sha256!==null)!==(deadlines.thermal!==null))return unavailable();
 if(p.charge_context!==null){
  const c=p.charge_context,fields=['schema','phase','completion','completion_eta_minutes','available_at','native_source_updated_at','valid_until','reason','source_ref','scope','acceptance_regime','acceptance_model_qualified','capture_qualification','recoverable_capacity_inference','automatic_actuation'];
  if(!exact(c,fields)||c.schema!=='earthship-storage-charge-context/v1'||c.automatic_actuation!==false||c.acceptance_model_qualified!==false||c.scope!=='original_initial_context_not_future_stage_schedule'||c.completion!=='unknown'||c.completion_eta_minutes!==null||c.recoverable_capacity_inference!=='not_supported'||typeof c.phase!=='string'||c.phase.length>64||c.source_ref!==null&&!hash(c.source_ref))return unavailable();
  for(const key of ['available_at','native_source_updated_at','valid_until'])if(c[key]!==null&&!finite(clock(c[key])))return unavailable();
 }
 if(!Array.isArray(p.cases)||p.cases.length!==3)return unavailable();
 const recipes=[['central',0,1],['reduced_solar',0,.5],['warm_high_gain',3,1.2]],cases=[];
 for(let i=0;i<3;i++){
  const r=p.cases[i],recipe=recipes[i];
  if(!exact(r,['name','temperature_delta_c','solar_multiplier','potential_pv_kwh','raw_potential_pv_kwh','modeled_captured_pv_kwh','minimum_nominal_soc_pct','indoor_air_f','north_wall_f','component_status','thermal_status','trajectory'])||r.name!==recipe[0]||r.temperature_delta_c!==recipe[1]||r.solar_multiplier!==recipe[2]||!exact(r.component_status,['pv','load','storage']))return unavailable();
  for(const key of ['pv','load','storage']){
   const status=r.component_status[key];
   if(!exact(status,['available','reason'])||typeof status.available!=='boolean'||status.available!==(deadlines[key]!==null)||(status.available?status.reason!==null:typeof status.reason!=='string'||status.reason.length>256))return unavailable();
  }
  const pv=deadlines.pv!==null,storage=deadlines.storage!==null,thermal=deadlines.thermal!==null;
  if(!['unqualified_native_model_sensitivity','unavailable'].includes(r.thermal_status)||(r.thermal_status==='unqualified_native_model_sensitivity')!==thermal||!Array.isArray(r.trajectory)||r.trajectory.length!==24)return unavailable();
  if(pv?![r.potential_pv_kwh,r.raw_potential_pv_kwh].every(v=>finite(v)&&v>=0):r.potential_pv_kwh!==null||r.raw_potential_pv_kwh!==null)return unavailable();
  if(storage?!range(p.initial_soc_pct,0,100)||!range(r.minimum_nominal_soc_pct,0,100)||!range(r.modeled_captured_pv_kwh,0,r.potential_pv_kwh+1e-8):r.minimum_nominal_soc_pct!==null||r.modeled_captured_pv_kwh!==null)return unavailable();
  if(thermal?![r.indoor_air_f,r.north_wall_f].every(v=>range(v,-40,160)):r.indoor_air_f!==null||r.north_wall_f!==null)return unavailable();
  let prior=0;
  for(let h=0;h<24;h++){
   const row=r.trajectory[h];
   if(!exact(row,['at','nominal_soc_pct','cumulative_pv_kwh','air_f','north_wall_f'])||clock(row.at)!==origin+(h+1)*HOUR)return unavailable();
   if(storage?!range(row.nominal_soc_pct,0,100)||!finite(row.cumulative_pv_kwh)||row.cumulative_pv_kwh<prior-1e-8||row.cumulative_pv_kwh>r.potential_pv_kwh+1e-8:row.nominal_soc_pct!==null||row.cumulative_pv_kwh!==null)return unavailable();
   if(thermal?![row.air_f,row.north_wall_f].every(v=>range(v,-40,160)):row.air_f!==null||row.north_wall_f!==null)return unavailable();
   prior=row.cumulative_pv_kwh;
  }
  if(storage&&(!close(prior,r.potential_pv_kwh)||!close(r.minimum_nominal_soc_pct,Math.min(p.initial_soc_pct,...r.trajectory.map(t=>t.nominal_soc_pct))))||thermal&&(!close(r.indoor_air_f,r.trajectory.at(-1).air_f)||!close(r.north_wall_f,r.trajectory.at(-1).north_wall_f)))return unavailable();
  cases.push({...r,potential_pv_kwh:states.pv==='ready'?r.potential_pv_kwh:null,raw_potential_pv_kwh:states.pv==='ready'?r.raw_potential_pv_kwh:null,minimum_nominal_soc_pct:states.storage==='ready'?r.minimum_nominal_soc_pct:null,modeled_captured_pv_kwh:states.storage==='ready'?r.modeled_captured_pv_kwh:null,indoor_air_f:states.thermal==='ready'?r.indoor_air_f:null,north_wall_f:states.thermal==='ready'?r.north_wall_f:null,trajectory:r.trajectory.map(t=>({...t,nominal_soc_pct:states.storage==='ready'?t.nominal_soc_pct:null,cumulative_pv_kwh:states.storage==='ready'?t.cumulative_pv_kwh:null,air_f:states.thermal==='ready'?t.air_f:null,north_wall_f:states.thermal==='ready'?t.north_wall_f:null}))});
 }
 if(!['pv','storage','thermal'].some(key=>states[key]==='ready'))return unavailable();
 return {state:'ready',version:2,cases,origin:p.origin,generatedAt:p.generated_at,validUntil:p.valid_until,through:p.through,reportSha256:p.report_sha256,originalReportSha256:p.original_report_sha256,modelSha256:p.thermal_model_sha256,sourceSha256:p.source_forecast_sha256,initialSocPct:p.initial_soc_pct,nominalBankKwh:p.nominal_bank_kwh,demandBasis:p.demand_basis,domainStates:states,nextEvaluationAt:Math.min(until,...Object.values(deadlines).filter(v=>v!==null&&v>nowMs)),sharedStateId:p.shared_state_id,sharedBundleId:p.shared_bundle_id,inputSnapshotId:p.input_snapshot_id,confirmationId:p.shared_confirmation_id};
}
export function parseWeatherSensitivity(raw,{nowMs=Date.now()}={}){
 try{
  if(typeof raw!=='string'||new TextEncoder().encode(raw).length>MAX_SENSITIVITY_BYTES||!finite(nowMs))return unavailable();
  uniqueObjectKeys(raw);const p=JSON.parse(raw);
  if(p?.schema==='earthship-production-weather-sensitivity/v2')return parseSharedSensitivity(p,nowMs);
  if(!exact(p,['schema','generated_at','origin','through','valid_until','source_forecast_sha256','source_initialized_at','original_report_sha256','policy_sha256','source_package_sha256','thermal_model_sha256','producer_deployment_sha256','initial_soc_pct','nominal_bank_kwh','fixed_load_ac_w','cases','joint_status','probability_claim','physical_calibration_qualified','automatic_actuation','report_sha256'])||p.schema!=='earthship-production-weather-sensitivity/v1'||p.policy_sha256!==POLICY||p.probability_claim!==false||p.physical_calibration_qualified!==false||p.automatic_actuation!==false||p.joint_status!=='insufficient_evidence')return unavailable();
  if(!['source_forecast_sha256','original_report_sha256','source_package_sha256','thermal_model_sha256','producer_deployment_sha256','report_sha256'].every(k=>hash(p[k])))return unavailable();
  const origin=clock(p.origin),generated=clock(p.generated_at),through=clock(p.through),until=clock(p.valid_until),initialized=clock(p.source_initialized_at),hours=(through-origin)/HOUR;
  if(![origin,generated,through,until,initialized].every(finite)||initialized>origin||origin>generated||generated>origin+17*60000||generated>nowMs||nowMs>=until||until!==Math.min(origin+2*HOUR,through,initialized+24*HOUR)||!Number.isInteger(hours)||hours<1||hours>24)return unavailable();
  if(!range(p.initial_soc_pct,0,100)||!finite(p.nominal_bank_kwh)||p.nominal_bank_kwh<=0||!finite(p.fixed_load_ac_w)||p.fixed_load_ac_w<0||!Array.isArray(p.cases)||p.cases.length!==3)return unavailable();
  const recipes=[['central',0,1],['reduced_solar',0,.5],['warm_high_gain',3,1.2]];
  for(let i=0;i<3;i++){
   const r=p.cases[i],recipe=recipes[i];
   if(!exact(r,['name','temperature_delta_c','solar_multiplier','raw_potential_pv_kwh','modeled_captured_pv_kwh','minimum_nominal_soc_pct','indoor_air_f','north_wall_f','thermal_status','trajectory'])||r.name!==recipe[0]||r.temperature_delta_c!==recipe[1]||r.solar_multiplier!==recipe[2]||!finite(r.raw_potential_pv_kwh)||r.raw_potential_pv_kwh<0||!range(r.modeled_captured_pv_kwh,0,r.raw_potential_pv_kwh+1e-8)||!range(r.minimum_nominal_soc_pct,0,100)||!['unqualified_native_model_sensitivity','unavailable'].includes(r.thermal_status)||!Array.isArray(r.trajectory)||r.trajectory.length!==hours)return unavailable();
   const thermal=r.thermal_status==='unqualified_native_model_sensitivity';
   if(thermal?![r.indoor_air_f,r.north_wall_f].every(v=>range(v,-40,160)):r.indoor_air_f!==null||r.north_wall_f!==null)return unavailable();
   let prior=0;
   for(let h=0;h<hours;h++){
    const row=r.trajectory[h];
    if(!exact(row,['at','nominal_soc_pct','cumulative_raw_pv_kwh','air_f','north_wall_f'])||clock(row.at)!==origin+(h+1)*HOUR||!range(row.nominal_soc_pct,0,100)||!finite(row.cumulative_raw_pv_kwh)||row.cumulative_raw_pv_kwh<prior-1e-8||row.cumulative_raw_pv_kwh>r.raw_potential_pv_kwh+1e-8||(thermal?![row.air_f,row.north_wall_f].every(v=>range(v,-40,160)):row.air_f!==null||row.north_wall_f!==null))return unavailable();
    prior=row.cumulative_raw_pv_kwh;
   }
   if(!close(prior,r.raw_potential_pv_kwh)||!close(r.minimum_nominal_soc_pct,Math.min(p.initial_soc_pct,...r.trajectory.map(t=>t.nominal_soc_pct)))||thermal&&(!close(r.indoor_air_f,r.trajectory.at(-1).air_f)||!close(r.north_wall_f,r.trajectory.at(-1).north_wall_f)))return unavailable();
  }
  return {state:'ready',cases:p.cases,origin:p.origin,generatedAt:p.generated_at,validUntil:p.valid_until,through:p.through,reportSha256:p.report_sha256,originalReportSha256:p.original_report_sha256,modelSha256:p.thermal_model_sha256,sourceSha256:p.source_forecast_sha256,initialSocPct:p.initial_soc_pct,nominalBankKwh:p.nominal_bank_kwh,fixedLoadAcW:p.fixed_load_ac_w};
 }catch{return unavailable();}
}
export function validateSensitivityReceipt(raw,{view,cacheBytesSha256,nowMs=Date.now()}={}){
 try{
  if(typeof raw!=='string'||new TextEncoder().encode(raw).length>MAX_SENSITIVITY_RECEIPT_BYTES||view?.state!=='ready'||!finite(nowMs))return false;
  uniqueObjectKeys(raw);const p=JSON.parse(raw),published=clock(p.published_at);
  return exact(p,['schema','original_report_sha256','capsule_sha256','report_sha256','cache_bytes_sha256','origin','generated_at','valid_until','published_at','automatic_actuation','receipt_sha256'])&&p.schema==='earthship-confirmed-scenario-view/v1'&&p.automatic_actuation===false&&[p.capsule_sha256,p.receipt_sha256,p.cache_bytes_sha256].every(hash)&&p.cache_bytes_sha256===cacheBytesSha256&&p.report_sha256===view.reportSha256&&p.original_report_sha256===view.originalReportSha256&&p.origin===view.origin&&p.generated_at===view.generatedAt&&p.valid_until===view.validUntil&&finite(published)&&clock(p.generated_at)<=published&&published<=nowMs&&nowMs<clock(p.valid_until);
 }catch{return false;}
}
