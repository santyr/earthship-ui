import {parseForecast10Day} from '../weather/forecastDetail.js';
import {HOUSEHOLD_TIMEZONE} from '../site.js';

const shape=(v,keys)=>v&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).length===keys.length&&keys.every(k=>Object.hasOwn(v,k));
const fields=s=>s.split(' ');
const pin=v=>typeof v==='string'&&/^[a-f0-9]{64}$/.test(v);
const time=v=>typeof v==='string'&&/(?:Z|[+-]\d{2}:\d{2})$/.test(v)&&Number.isFinite(Date.parse(v));
const ms=v=>time(v)?Date.parse(v):NaN;
const number=v=>v===null||typeof v==='number'&&Number.isFinite(v);
const sorted=v=>v.every((n,i)=>!i||v[i-1]<=n);
const normalized=new WeakMap();
const productionDetails=new WeakMap();
const productionLineages=new WeakMap();
const unavailable=reason=>Object.freeze({status:'unavailable',reason,legacyFallbackAllowed:false,generatedAtMs:null,timezone:HOUSEHOLD_TIMEZONE,days:Object.freeze([])});
const missing=unavailable('Shared weather unavailable');
const expired=unavailable('Shared weather expired');

// Wire hashes are checked before this lossless internal-reference expansion.
// Keep the wire object untouched so identity, caching and expiry stay original.
function expandProduction(p){
 if(p?.schema!=='earthship-selected-weather-model-lineage/v2')return p;
 if(!shape(p,fields('schema issue_id provider_id inputs_available_at contexts models points references selected_row_count total_row_count issued local_coverage_qualified probability_claim automatic_actuation'))
  ||!Array.isArray(p.references)||p.references.length>32||!Array.isArray(p.points)||p.points.length>500)return null;
 const keys=[];
 for(const r of p.references){
  if(!shape(r,fields('source_id model_id admission_id'))||!pin(r.source_id)||['model_id','admission_id'].some(k=>r[k]!==null&&!pin(r[k])))return null;
  keys.push([r.source_id,r.model_id??'',r.admission_id??''].join(':'));
 }
 if(keys.some((key,i)=>i>0&&keys[i-1]>=key))return null;
 const used=new Set(),points=[];
 for(const r of p.points){
  if(!shape(r,fields('kind at profile reference value reason raw local'))||!Number.isInteger(r.reference)||r.reference<0||r.reference>=p.references.length)return null;
  const {reference,...rest}=r;used.add(reference);points.push({...rest,...p.references[reference]});
 }
 if(used.size!==p.references.length)return null;
 const {references,...rest}=p;
 return {...rest,schema:'earthship-selected-weather-model-lineage/v1',points};
}

/** Called only after root, bundle and weather wire identities have passed. */
export function validateSharedWeather(v,b){
 const fitted=v?.schema==='earthship-selected-weather-view/v2';
 const keys=fields('schema weather_id input_snapshot_id scenario_id origin known_at computed_at available_at valid_until native_forecast_id native_source_id parent_ids detail');
 if(fitted)keys.push('production');
 if(!shape(v,keys)||!['earthship-selected-weather-view/v1','earthship-selected-weather-view/v2'].includes(v.schema)
  ||['weather_id','input_snapshot_id','native_forecast_id','native_source_id'].some(k=>!pin(v[k]))
  ||['input_snapshot_id','scenario_id','origin'].some(k=>v[k]!==b[k]))return false;
 const known=ms(v.known_at),origin=ms(v.origin),until=ms(v.valid_until);
 if(!(known<=origin&&origin<=ms(v.computed_at)&&ms(v.computed_at)<=ms(v.available_at)&&ms(v.available_at)<until&&until<=origin+900000
  &&ms(v.computed_at)<=ms(b.computed_at)&&ms(v.available_at)<=ms(b.available_at)&&until<=ms(b.valid_until)))return false;
 const d=v.detail;const detailKeys=fields('version generatedAt timezone provider providerSnapshotSha256 providerStatus providerReason source issueSha256 solarSource learningNamespace releaseAuthorized days profiles');
 detailKeys.push(fitted?'productionModel':'model');
 if(!shape(d,detailKeys)||d.version!==(fitted?3:1)||d.provider!=='weathernext3'||d.timezone!==HOUSEHOLD_TIMEZONE||ms(d.generatedAt)!==origin||!pin(d.providerSnapshotSha256)||d.releaseAuthorized!==false
  ||d.learningNamespace!==(fitted?'weathernext3-selected-production-v1':'weathernext3-temperature-v1')||!shape(d.profiles,['nearTerm','extended']))return false;
 if(!fitted&&(!shape(d.model,['status','sha256','parent_artifacts'])||d.model.status!=='UNTRAINED'||d.model.sha256!==null||!Array.isArray(d.model.parent_artifacts)||d.model.parent_artifacts.length))return false;
 const parents=new Set();
 for(const [name,p] of Object.entries(d.profiles)){
  if(!shape(p,fields('status reason source issueSha256 requiredHorizonSeconds'))||p.requiredHorizonSeconds!==(name==='nearTerm'?24:336)*3600)return false;
  if(p.status==='AVAILABLE'){
   const s=p.source;
   if(!shape(s,fields('snapshot_sha256 run_id initialized_at first_seen_at ingestion_completed_at'))||!pin(s.snapshot_sha256)||!pin(p.issueSha256)||p.reason!==null||typeof s.run_id!=='string'||s.run_id.length>128
    ||!(ms(s.initialized_at)<=ms(s.first_seen_at)&&ms(s.first_seen_at)<=ms(s.ingestion_completed_at)&&ms(s.ingestion_completed_at)<=known&&origin<=ms(s.initialized_at)+86400000)
    ||name==='nearTerm'&&s.snapshot_sha256!==v.native_source_id)return false;
   parents.add(s.snapshot_sha256);
  }else if(p.status!=='UNAVAILABLE'||!['NO_ELIGIBLE_SOURCE','INVALID_SOURCE','ARCHIVE_UNAVAILABLE'].includes(p.reason)||p.source!==null||p.issueSha256!==null)return false;
 }
 const ext=d.profiles.extended,near=d.profiles.nearTerm;
 const status=[ext,near].some(p=>p.status==='AVAILABLE')?'AVAILABLE':'UNAVAILABLE';
 if(d.providerStatus!==status||d.providerReason!==(status==='AVAILABLE'?null:ext.reason)||d.issueSha256!==ext.issueSha256||JSON.stringify(d.source)!==JSON.stringify(ext.source))return false;
 const solar=d.solarSource;
 if(!shape(solar,fields('status reason sourceSha256 recordedAt availableAt')))return false;
 if(solar.status==='AVAILABLE'){
  if(!pin(solar.sourceSha256)||solar.reason!==null||!(ms(solar.recordedAt)<=ms(solar.availableAt)&&ms(solar.availableAt)<=known))return false;
 }else if(solar.status!=='UNAVAILABLE'||!['NOT_PROVIDED','UNAVAILABLE_OR_INCOMPATIBLE'].includes(solar.reason)||['sourceSha256','recordedAt','availableAt'].some(k=>solar[k]!==null))return false;
 if(!Array.isArray(d.days)||d.days.length>10||(status==='UNAVAILABLE')!==(d.days.length===0))return false;
 let previous=null,previousDay=null;const nearEnd=Math.ceil((origin+86400000)/3600000)*3600000;const shown=[];
 const localDate=new Intl.DateTimeFormat('en-CA',{timeZone:HOUSEHOLD_TIMEZONE,year:'numeric',month:'2-digit',day:'2-digit'}).format(origin);
 for(const day of d.days){
  if(!shape(day,['date','label','summary','hours'])||!/^\d{4}-\d{2}-\d{2}$/.test(day.date)||typeof day.label!=='string'||day.label.length>16||!Array.isArray(day.hours)||day.hours.length>25)return false;
  const dayMs=Date.parse(day.date+'T00:00:00Z');if(!Number.isFinite(dayMs)||new Date(dayMs).toISOString().slice(0,10)!==day.date||previousDay!==null&&dayMs!==previousDay+86400000||day.date<localDate||dayMs>Date.parse(localDate+'T00:00:00Z')+10*86400000)return false;
  previousDay=dayMs;
  const s=day.summary;
  const summaryKeys=fields('highF lowF precipPct precipSumIn weatherCode pvKwh cloudPct daylightSeconds forecastProfile');
  if(fitted)summaryKeys.push('temperatureScope','temperatureStatistic');
  const remaining=fields('precipitationScope precipitationFromAt precipitationThroughAt precipitationForecastProfile');
  if(!shape(s,summaryKeys)&&!shape(s,[...summaryKeys,...remaining]))return false;
  if(['precipPct','weatherCode','pvKwh'].some(k=>s[k]!==null)||solar.status==='UNAVAILABLE'&&s.daylightSeconds!==null
   ||['highF','lowF','precipSumIn','cloudPct','daylightSeconds'].some(k=>!number(s[k]))||s.highF!==null&&s.lowF!==null&&s.highF<s.lowF
   ||s.precipSumIn!==null&&s.precipSumIn<0||s.cloudPct!==null&&(s.cloudPct<0||s.cloudPct>100)||s.daylightSeconds!==null&&(s.daylightSeconds<0||s.daylightSeconds>86400)
   ||s.forecastProfile!==(ext.status==='AVAILABLE'?'extended':'nearTerm'))return false;
  if(fitted&&(s.temperatureScope!==(day.date===localDate?'remaining':'full_day')||s.temperatureStatistic!=='extrema_of_hourly_point_forecasts'))return false;
  if(Object.hasOwn(s,'precipitationScope')&&(s.precipitationScope!=='remaining'||!['extended','nearTerm','mixed'].includes(s.precipitationForecastProfile)||!(origin<=ms(s.precipitationFromAt)&&ms(s.precipitationFromAt)<ms(s.precipitationThroughAt))))return false;
  for(const h of day.hours){
   const keys=fields(fitted?'at isDay tempF precipIn cloudPct radiationWm2 windMph':'at isDay tempF precipPct precipIn cloudPct radiationWm2 windMph weatherCode');
   if(Object.hasOwn(h,'forecastProfile'))keys.push('forecastProfile');if(fitted&&Object.hasOwn(h,'windMeanMph'))keys.push('windMeanMph');
   const at=ms(h.at),profile=h.forecastProfile??'extended';
   if(!shape(h,keys)||!(at>origin)||previous!==null&&at!==previous+3600000||!['extended','nearTerm'].includes(profile)||d.profiles[profile].status!=='AVAILABLE'
    ||(profile==='nearTerm')!==(near.status==='AVAILABLE'&&at<=nearEnd)||h.isDay!==null&&(typeof h.isDay!=='boolean'||solar.status!=='AVAILABLE')
    ||h.weatherCode!=null||h.precipPct!=null||['tempF','precipIn','cloudPct','radiationWm2','windMph'].some(k=>!number(h[k]))
    ||['precipIn','cloudPct','radiationWm2','windMph'].some(k=>h[k]!==null&&h[k]<0)||h.cloudPct>100)return false;
   if(Object.hasOwn(h,'windMeanMph')&&(h.windMeanMph===null||!number(h.windMeanMph)||h.windMeanMph<0))return false;
   previous=at;shown.push(['temperature_point',h.at,profile,h.tempF]);if(Object.hasOwn(h,'windMeanMph'))shown.push(['wind_hour_mean',h.at,profile,h.windMeanMph]);
  }
 }
 if(fitted){
  const p=expandProduction(v.production),pm=d.productionModel;
  if(!shape(p,fields('schema issue_id provider_id inputs_available_at contexts models points selected_row_count total_row_count issued local_coverage_qualified probability_claim automatic_actuation'))||p.schema!=='earthship-selected-weather-model-lineage/v1'
   ||!pin(p.issue_id)||p.provider_id!==d.providerSnapshotSha256||['issued','local_coverage_qualified','probability_claim','automatic_actuation'].some(k=>p[k]!==false)
   ||!(known<=ms(p.inputs_available_at)&&ms(p.inputs_available_at)<=origin)||!p.contexts||typeof p.contexts!=='object'||Array.isArray(p.contexts)||Object.keys(p.contexts).some(k=>!['temperature','wind'].includes(k)))return false;
  if(!shape(pm,fields('issueSha256 status localCoverageQualified probabilityClaim temperatureStatistic windStatistic'))||pm.issueSha256!==p.issue_id||pm.localCoverageQualified!==false||pm.probabilityClaim!==false
   ||pm.temperatureStatistic!=='model_point_with_declared_raw_fallback'||pm.windStatistic!=='native_instantaneous_with_separate_local_hour_mean')return false;
  if(['selected_row_count','total_row_count'].some(k=>!Number.isInteger(p[k])||p[k]<0||p[k]>1344)||p.selected_row_count>p.total_row_count
   ||pm.status!==(p.selected_row_count&&p.selected_row_count===p.total_row_count?'ACTIVE':p.selected_row_count?'MIXED_WITH_RAW_FALLBACK':'RAW_FALLBACK'))return false;
  parents.add(p.issue_id);
  for(const [kind,c] of Object.entries(p.contexts)){
   if(!shape(c,fields('context_id semantics sampled_at available_at'))||!pin(c.context_id))return false;
   if(kind==='temperature'?(c.semantics!=='native_temperature_metadata'||!(ms(c.sampled_at)<=ms(c.available_at)&&ms(c.available_at)<=ms(p.inputs_available_at))):(c.semantics!=='fixed_wind_reader_policy'||ms(c.sampled_at)!==origin||ms(c.available_at)!==origin))return false;
   parents.add(c.context_id);
  }
  if(!Array.isArray(p.models)||p.models.length>12||!Array.isArray(p.points)||p.points.length>500||p.points.length!==shown.length)return false;
  const models=new Map();
  for(const m of p.models){
   if(!shape(m,fields('kind model_id bundle_id admission_id procedure_id fit_completed_at admitted_at valid_until method_family support'))||!['temperature','wind'].includes(m.kind)||!p.contexts[m.kind]||models.has(m.model_id)
    ||['model_id','bundle_id','admission_id','procedure_id'].some(k=>!pin(m[k]))||!(ms(m.fit_completed_at)<=ms(m.admitted_at)&&ms(m.admitted_at)<=ms(p.inputs_available_at)&&until<=ms(m.valid_until))
    ||!shape(m.support,['targets','local_dates'])||Object.values(m.support).some(n=>!Number.isInteger(n)||n<1||n>1e9)||typeof m.method_family!=='string'||!/^[a-z][a-z0-9_]{0,127}$/.test(m.method_family)
    ||m.kind==='temperature'&&origin>ms(p.contexts.temperature.sampled_at)+120000)return false;
   models.set(m.model_id,m);for(const k of ['model_id','bundle_id','admission_id','procedure_id'])parents.add(m[k]);
  }
  if(Boolean(models.size)!==Boolean(p.selected_row_count))return false;
  for(let i=0;i<p.points.length;i++){
   const r=p.points[i];if(!shape(r,fields('kind at profile source_id model_id admission_id value reason raw local'))||JSON.stringify([r.kind,r.at,r.profile,r.value])!==JSON.stringify(shown[i])||r.source_id!==d.profiles[r.profile].source?.snapshot_sha256
    ||!shape(r.raw,fields('mean p10 p50 p90 statistic'))||['mean','p10','p50','p90'].some(k=>!number(r.raw[k]))||!sorted(['p10','p50','p90'].map(k=>r.raw[k]).filter(n=>n!==null))||r.raw.statistic!==(r.kind==='temperature_point'?'native_point':'native_boundary_mean_hour_approximation'))return false;
   if(r.model_id===null){if(r.local!==null||r.kind!=='temperature_point'||r.admission_id!==null||typeof r.reason!=='string'||!/^[a-z][a-z0-9_]{0,127}$/.test(r.reason))return false;}
   else{
    const m=models.get(r.model_id),l=r.local;
    if(!m||m.kind!==(r.kind==='temperature_point'?'temperature':'wind')||r.admission_id!==m.admission_id||r.reason!==null||!shape(l,fields('point_estimate point_estimate_kind quantiles'))
     ||typeof l.point_estimate!=='number'||!Number.isFinite(l.point_estimate)||!['model_mean','model_median'].includes(l.point_estimate_kind)||!Array.isArray(l.quantiles)||l.quantiles.length!==5||l.quantiles.some(n=>typeof n!=='number'||!Number.isFinite(n))||!sorted(l.quantiles)
     ||Math.abs((r.kind==='temperature_point'?l.point_estimate*9/5+32:l.point_estimate*(3600/1609.344))-r.value)>1e-10
     ||r.kind==='wind_hour_mean'&&ms(r.at)-3600000<origin)return false;
   }
  }
  productionLineages.set(v,p);
 }
 if(!Array.isArray(v.parent_ids)||v.parent_ids.length>64||JSON.stringify(v.parent_ids)!==JSON.stringify([v.native_forecast_id,...[...parents].sort()]))return false;
 const parsed=parseForecast10Day(JSON.stringify(d),{nowMs:ms(v.available_at)});
 if(status==='AVAILABLE'?parsed.status!=='ready':parsed.reason!=='WeatherNext forecast unavailable')return false;
 normalized.set(v,Object.freeze({...parsed,bundleId:b.bundle_id,weatherId:v.weather_id,scenarioId:b.scenario_id,inputSnapshotId:v.input_snapshot_id,legacyFallbackAllowed:false}));
 return true;
}

export function selectSharedWeather(state,{nowMs=Date.now()}={}){
 const b=state?.forecast,v=b?.weather;
 if(!v||!normalized.has(v)||!Number.isFinite(nowMs))return missing;
 if(ms(v.valid_until)<=nowMs||ms(b.valid_until)<=nowMs)return expired;
 if(state.applicability?.products?.weather?.available===false)return missing;
 return normalized.get(v);
}

export function sharedProductionDetails(state,{issueSha256,nowMs=Date.now()}={}){
 const weather=selectSharedWeather(state,{nowMs});const v=state?.forecast?.weather,p=productionLineages.get(v);
 if(weather.status!=='ready'||!p||p.issue_id!==issueSha256)return {state:'unavailable',rows:[],models:{}};
 if(!productionDetails.has(v))productionDetails.set(v,Object.freeze({state:'ready',generatedAt:v.origin,rows:p.points.map(r=>({kind:r.kind==='temperature_point'?'temperature':'wind',target_end:r.at,raw:r.raw,
  local:r.local?{...r.local,model_sha256:r.model_id}:null,reason:r.reason})),models:Object.fromEntries(p.models.map(m=>[m.model_id,{actual_completed_at:m.fit_completed_at,procedure_sha256:m.procedure_id,support:m.support}]))}));
 return productionDetails.get(v);
}
