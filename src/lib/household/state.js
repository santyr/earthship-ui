import {wireTree,verifyWireIdentity} from './stateIntegrity.js';
import {parseSourceTimestamp} from '../openhab/timestamp.js';
import { uniqueObjectKeys } from './observation.js';
import {validateSharedWeather} from './weather.js';
export const HOUSEHOLD_STATE_MAX_BYTES=512*1024;
const keys='schema state_id previous_state_id generation_sequence published_at assembled_at producer_revision snapshot forecast advisories applicability history learning_status component_status model_actuation_authority automatic_actuation'.split(' ');
const shape=(v,names)=>v&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).length===names.length&&names.every(k=>Object.hasOwn(v,k));
const digest=v=>typeof v==='string'&&/^[a-f0-9]{64}$/.test(v);
const fieldKeys='key kind value unit temporal_kind interval_start interval_end observed_at received_at available_at valid_until last_changed_at source_ref source_id source_epoch hardware_epoch mapping_epoch producer_id dependencies status reason uncertainty value_type max_age_seconds transform_version'.split(' ');
const productKeys='schema product_id target entity_id physical_scope unit temporal_kind origin computed_at available_at valid_until horizon_end input_snapshot_id scenario_id parent_ids model_id feature_set_id configuration_id quality reason intervals uncertainty initial_value'.split(' ');
const subset=(v,names)=>v&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).every(k=>names.includes(k));
const freeze=value=>{if(value&&typeof value==='object'){Object.values(value).forEach(freeze);Object.freeze(value);}return value;};
const time=v=>typeof v==='string'&&/(?:Z|[+-]\d{2}:\d{2})$/.test(v)&&parseSourceTimestamp(v,Number.MAX_SAFE_INTEGER)!==null;
const adviceKeys='schema advisory_id bundle_id input_snapshot_id scenario_id outlook evaluated_at policy_id suggestions reasons valid_until automatic_actuation'.split(' ');
const outlookKeys='status reason minimum_soc_pct minimum_at first_cutoff_at valid_until improvement_started_at improvement_issues last_valid_status last_valid_issue_id'.split(' ');
const outlookStatuses=['unavailable','on_track','plan_ahead','conserve','cutoff_risk','actual_critical'];
const reasonCode=v=>typeof v==='string'&&/^[a-z][a-z0-9_]{0,95}$/.test(v);
const reference=v=>typeof v==='string'&&v.length>0&&v.length<=128;
// The producer uses Python datetime precision. Date.parse alone loses
// microsecond gaps and overlaps when their endpoints share a millisecond.
function productClock(value) {
 if (!time(value)) return null;
 const fraction = /\.(\d+)/.exec(value)?.[1] ?? '';
 return BigInt(Date.parse(value))*1000n + BigInt(fraction.slice(3,6).padEnd(3,'0'));
}
const semanticField = /^([a-z][a-z0-9_]{0,63}\/){3}[a-z][a-z0-9_]{0,63}$/;
function validSnapshotContext(s, assembledAt) {
 const known = productClock(s.known_at), asOf = productClock(s.as_of);
 if (known === null || asOf === null || known > assembledAt || asOf > assembledAt ||
     typeof s.code_revision !== 'string' || !/^[a-f0-9]{40}$/.test(s.code_revision) ||
     !digest(s.config_revision) || !shape(s.entity_registry, ['epoch']) ||
     typeof s.entity_registry.epoch !== 'string') return false;
 const context = s.operating_context;
 if (!subset(context, ['original_snapshot_id', 'bank_configuration']) ||
     (Object.hasOwn(context, 'original_snapshot_id') && !digest(context.original_snapshot_id))) return false;
 const bank = context.bank_configuration;
 if (bank == null) return true;
 if (bank.status === 'unavailable') return shape(bank, ['status', 'reason']) && reasonCode(bank.reason);
 const available = productClock(bank.available_at);
 return shape(bank, ['status', 'epoch_id', 'nominal_bank_kwh', 'source_ref', 'available_at']) &&
   bank.status === 'declared' && reference(bank.epoch_id) && digest(bank.source_ref) &&
   Number.isFinite(bank.nominal_bank_kwh) && bank.nominal_bank_kwh > 0 && bank.nominal_bank_kwh <= 10000 &&
   available !== null && available <= known;
}

// Mirror the publisher's closed group contract, including groups whose
// required fields are missing. Use original clocks at Python precision.
function validSnapshotGroups({ temporal_policy: policy, completeness, fields }) {
 if (!shape(policy, ['groups']) || !policy.groups || typeof policy.groups !== 'object' ||
     Array.isArray(policy.groups)) return false;
 const names = Object.keys(policy.groups);
 if (names.length > 32 || !shape(completeness, names)) return false;
 return names.every(name => {
   const group = policy.groups[name], result = completeness[name];
   if (!/^[a-z][a-z0-9_]{0,63}$/.test(name) || !shape(group, ['required_fields', 'max_skew_seconds']) ||
       !shape(result, ['available', 'reason'])) return false;
   const keys = group.required_fields, limit = group.max_skew_seconds;
   if (!Array.isArray(keys) || !keys.length || keys.length > 256 || new Set(keys).size !== keys.length ||
       !keys.every(k => typeof k === 'string' && semanticField.test(k)) ||
       !Number.isInteger(limit) || limit < 0 || limit > 86400) return false;
   let earliest = null, latest = null, available = true;
   for (const key of keys) {
     if (fields[key]?.status !== 'available') { available = false; break; }
     const at = productClock(fields[key].observed_at);
     if (earliest === null || at < earliest) earliest = at;
     if (latest === null || at > latest) latest = at;
   }
   available = available && latest - earliest <= BigInt(limit) * 1000000n;
   return result.available === available &&
     result.reason === (available ? null : 'required_source_unavailable_or_skewed');
 });
}
const units = new Map([
 ['number', ['degF','degC','percent','W','kW','kWh','V','A','W/m2','m/s','ppm','litre']],
 ['enum', ['enum']], ['boolean', ['boolean']],
]);
function validFieldMetadata(f, snapshot) {
 if (!units.get(f.value_type)?.includes(f.unit) || !Array.isArray(f.dependencies) ||
     f.dependencies.length > 64 || !f.dependencies.every(digest) ||
     (f.kind === 'derived_estimate' && !f.dependencies.length)) return false;
 if (f.uncertainty !== null || ![f.source_id, f.producer_id, f.transform_version].every(reference) ||
     ![f.source_epoch, f.hardware_epoch, f.mapping_epoch].every(x => x === null || reference(x))) return false;
 const observed = productClock(f.observed_at), received = productClock(f.received_at);
 const available = productClock(f.available_at), until = productClock(f.valid_until);
 if (f.last_changed_at !== null) {
   const changed = productClock(f.last_changed_at);
   if (changed === null || observed === null || changed > observed) return false;
 }
 if (['interval_mean', 'interval_total'].includes(f.temporal_kind)) {
   const start = productClock(f.interval_start), end = productClock(f.interval_end);
   if (start === null || end === null || observed === null || start >= end || end > observed) return false;
 } else if (!['point', 'enum_state'].includes(f.temporal_kind) ||
            f.interval_start !== null || f.interval_end !== null) return false;
 if (observed !== null && received !== null && observed > received ||
     received !== null && available !== null && received > available) return false;
 if (f.status === 'unavailable') return f.reason.length > 0 && f.reason.length <= 96;
 const asOf = productClock(snapshot.as_of);
 return f.source_epoch !== null && available <= productClock(snapshot.known_at) &&
   observed <= asOf && asOf < until && asOf - observed <= BigInt(f.max_age_seconds) * 1000000n &&
   (f.value_type !== 'enum' || f.value.length <= 128);
}
function validStatuses(statuses) {
 return statuses !== null && typeof statuses === 'object' && !Array.isArray(statuses) &&
   Object.entries(statuses).every(([key, status]) =>
     reasonCode(key) && shape(status, ['available', 'reason']) &&
     typeof status.available === 'boolean' &&
     (status.available ? status.reason === null : reasonCode(status.reason)));
}

// Checkpoint references describe retained history, never a new history source.
function validHistory(history, statuses) {
 const keys = ['event_count', 'event_watermark', 'outcome_count', 'outcome_watermark'];
 if (!subset(history, keys)) return false;
 for (const [key, value] of Object.entries(history)) {
   if (key.endsWith('_count') ? !Number.isSafeInteger(value) || value < 0 : value !== null && !digest(value)) return false;
 }
 if (statuses.history_checkpoint &&
     (!statuses.history_checkpoint.available || !shape(history, keys) || history.event_watermark === null)) return false;
 if (statuses.outcome_checkpoint) {
   // state_outcome_checkpoint.py stores up to 64 pages of 24 reports.
   return statuses.outcome_checkpoint.available && !!statuses.history_checkpoint &&
     history.outcome_count > 0 && history.outcome_count <= 64 * 24 && history.outcome_watermark !== null;
 }
 return (history.outcome_count ?? 0) === 0 && history.outcome_watermark == null;
}

function validStateMetadata({ history, learning_status: learning, component_status: statuses, applicability }) {
 if (!validStatuses(statuses) || statuses.observation_original?.available === false ||
     !validHistory(history, statuses)) return false;
 if (!shape(learning, ['promotion_allowed', 'reason']) || learning.promotion_allowed !== false ||
     !reasonCode(learning.reason)) return false;
 return subset(applicability, ['forecast_input_snapshot_id', 'current_snapshot_id', 'same_snapshot', 'products']) &&
   (!Object.hasOwn(applicability, 'products') || validStatuses(applicability.products)) &&
   (!Object.hasOwn(applicability, 'same_snapshot') || typeof applicability.same_snapshot === 'boolean') &&
   ['forecast_input_snapshot_id', 'current_snapshot_id'].every(key =>
     !Object.hasOwn(applicability, key) || digest(applicability[key]));
}

function validProductMetadata(p) {
 if (p.schema !== 'earthship-forecast-product/v1' || !digest(p.feature_set_id) || !digest(p.configuration_id) ||
     !Array.isArray(p.parent_ids) || p.parent_ids.length > 64 || !p.parent_ids.every(digest) ||
     ![p.target, p.entity_id, p.physical_scope, p.unit, p.model_id].every(reference) ||
     !['point', 'interval_total', 'interval_mean'].includes(p.temporal_kind) ||
     (p.initial_value !== null && !Number.isFinite(p.initial_value)) ||
     (p.reason !== null && !reasonCode(p.reason))) return false;
 if (!shape(p.uncertainty, ['qualification', 'assumptions']) || !reference(p.uncertainty.qualification)) return false;
 const a = p.uncertainty.assumptions;
 return subset(a, ['nominal_bank_kwh', 'charge_completion_modeled', 'bank_epoch_id']) &&
   (!Object.hasOwn(a, 'nominal_bank_kwh') ||
     (Number.isFinite(a.nominal_bank_kwh) && a.nominal_bank_kwh > 0 && a.nominal_bank_kwh <= 10000)) &&
   (!Object.hasOwn(a, 'charge_completion_modeled') || typeof a.charge_completion_modeled === 'boolean') &&
   (a.bank_epoch_id == null || reference(a.bank_epoch_id));
}

function validProductGrid(p) {
 const origin = productClock(p.origin), horizon = productClock(p.horizon_end);
 const computed = productClock(p.computed_at), available = productClock(p.available_at), expiry = productClock(p.valid_until);
 if ([origin,horizon,computed,available,expiry].includes(null) ||
     origin >= horizon || origin > computed || computed > available || available >= expiry) return false;
 if (!['conditional','qualified','unavailable'].includes(p.quality) ||
     (p.quality === 'unavailable') !== (p.reason !== null)) return false;
 let previous = null;
 for (const row of p.intervals) {
   if (!shape(row,['start','end','value']) || !Number.isFinite(row.value)) return false;
   const start = productClock(row.start), end = productClock(row.end);
   if (start === null || end === null || start >= end || start < origin || end > horizon ||
       (previous !== null && start !== previous)) return false;
   previous = end;
 }
 return true;
}
function validAdvisory(a,b,publishedAt){
 if(!shape(a,adviceKeys)||a.schema!=='earthship-household-advisory/v1'||a.automatic_actuation!==false||!b
  ||!digest(a.advisory_id)||!digest(a.policy_id)||!digest(a.bundle_id)||!digest(a.input_snapshot_id)||!time(b.valid_until)||a.bundle_id!==b.bundle_id||a.input_snapshot_id!==b.input_snapshot_id
  ||a.scenario_id!==null&&a.scenario_id!==b.scenario_id||!time(a.evaluated_at)||!time(a.valid_until)
  ||!time(publishedAt)||productClock(a.evaluated_at)>productClock(publishedAt)||productClock(a.valid_until)>productClock(b.valid_until))return false;
 if(!Array.isArray(a.suggestions)||a.suggestions.length>8||a.suggestions.some(s=>!shape(s,['text','domains'])
  ||typeof s.text!=='string'||s.text.length>512||!Array.isArray(s.domains)||s.domains.some(d=>!['energy','thermal','ventilation','shades'].includes(d)))
  ||!Array.isArray(a.reasons)||a.reasons.length>32||a.reasons.some(r=>!reasonCode(r)))return false;
 const o=a.outlook;
 return shape(o,outlookKeys)&&outlookStatuses.includes(o.status)&&reasonCode(o.reason)&&o.valid_until===a.valid_until
  &&(o.minimum_soc_pct===null||typeof o.minimum_soc_pct==='number'&&Number.isFinite(o.minimum_soc_pct)&&o.minimum_soc_pct>=0&&o.minimum_soc_pct<=100)
  &&['minimum_at','first_cutoff_at','improvement_started_at'].every(k=>o[k]===null||time(o[k]))
  &&Array.isArray(o.improvement_issues)&&o.improvement_issues.length<=2&&o.improvement_issues.every(reference)
  &&(o.last_valid_status===null||outlookStatuses.includes(o.last_valid_status))&&(o.last_valid_issue_id===null||reference(o.last_valid_issue_id));
}
/** Validate the original canonical wire bytes, including Python numeric encoding.
 * Re-serializing JSON in JS would change 1.0 to 1 and break original identities.
 */
export async function parseHouseholdState(raw,{nowMs=Date.now()}={}){
 try{
  if(typeof raw!=='string'||new TextEncoder().encode(raw).length>HOUSEHOLD_STATE_MAX_BYTES||!Number.isFinite(nowMs))return null;
  uniqueObjectKeys(raw);const v=JSON.parse(raw);
  if(!shape(v,keys)||v.schema!=='earthship-household-state/v1'||v.model_actuation_authority!=='none'||v.automatic_actuation!==false
   ||!digest(v.state_id)||v.previous_state_id!==null&&!digest(v.previous_state_id)||!Number.isSafeInteger(v.generation_sequence)||v.generation_sequence<1
   ||!time(v.assembled_at)||!time(v.published_at)||productClock(v.assembled_at)>productClock(v.published_at)||Date.parse(v.published_at)>nowMs
   ||!/^[a-f0-9]{40}$/.test(v.producer_revision))return null;
  const wire=wireTree(raw);
  if(!await verifyWireIdentity(raw,wire,'state_id',v.state_id))return null;
  const s=v.snapshot;
  if(!shape(s,'schema snapshot_id as_of known_at code_revision config_revision fields entity_registry operating_context temporal_policy completeness planner_authority'.split(' '))||s.schema!=='earthship-household-snapshot/v7'||!digest(s.snapshot_id)||s.planner_authority!=='none'||!s.fields||Object.keys(s.fields).length>256)return null;
  if(!await verifyWireIdentity(raw,wire.fields.get('snapshot'),'snapshot_id',s.snapshot_id))return null;
  if(!validSnapshotContext(s,productClock(v.assembled_at))||typeof s.fields!=="object"||Array.isArray(s.fields))return null;
  for(const [key,f] of Object.entries(s.fields)){
   if(!shape(f,fieldKeys)||f.key!==key||!semanticField.test(key)
    ||!['measurement','operator_report','derived_estimate'].includes(f.kind)||!['available','unavailable'].includes(f.status)
    ||f.source_ref!==null&&!digest(f.source_ref)||['observed_at','received_at','available_at','valid_until'].some(k=>f[k]!==null&&!time(f[k]))
    ||!Number.isInteger(f.max_age_seconds)||f.max_age_seconds<=0||f.max_age_seconds>86400)return null;
   if(f.status==='unavailable'?(f.value!==null||typeof f.reason!=='string'):(f.reason!==null||f.value===null))return null;
   if(f.status==='available'&&(!digest(f.source_ref)||['observed_at','received_at','available_at','valid_until'].some(k=>f[k]===null)))return null;
   if(f.status==='available'&&(f.value_type==='number'?(typeof f.value!=='number'||!Number.isFinite(f.value)):f.value_type==='boolean'?typeof f.value!=='boolean':f.value_type==='enum'?typeof f.value!=='string':true))return null;
   if(!validFieldMetadata(f,s))return null;
  }
  if(!validSnapshotGroups(s))return null;
  if(!validStateMetadata(v))return null;
  const b=v.forecast;
  if(b!==null){
   const bundleKeys='schema bundle_id input_snapshot_id selection_id scenario_id origin computed_at available_at valid_until products component_status'.split(' ');
   if(b.schema==='earthship-forecast-bundle/v2')bundleKeys.push('weather');
   if(!shape(b,bundleKeys)||!validStatuses(b.component_status)||!reference(b.scenario_id)||!['earthship-forecast-bundle/v1','earthship-forecast-bundle/v2'].includes(b.schema)||!digest(b.bundle_id)||!digest(b.input_snapshot_id)||!digest(b.selection_id)
    ||!time(b.origin)||!time(b.computed_at)||!time(b.available_at)||!time(b.valid_until)||productClock(b.origin)>productClock(b.computed_at)||productClock(b.computed_at)>productClock(b.available_at)||productClock(b.available_at)>=productClock(b.valid_until)||productClock(b.available_at)>productClock(v.published_at)||!Array.isArray(b.products)||b.products.length>64)return null;
   const bundleWire=wire.fields.get('forecast');
   if(!await verifyWireIdentity(raw,bundleWire,'bundle_id',b.bundle_id))return null;
   if(b.schema==='earthship-forecast-bundle/v2'){
    const weatherWire=bundleWire.fields.get('weather'),detailWire=weatherWire.fields.get('detail');
    if(new TextEncoder().encode(raw.slice(detailWire.start,detailWire.end)).length>65536
     ||!await verifyWireIdentity(raw,weatherWire,'weather_id',b.weather.weather_id)||!validateSharedWeather(b.weather,b))return null;
    const w = b.weather;
    const [known, origin, computed, available, until] =
      [w.known_at, w.origin, w.computed_at, w.available_at, w.valid_until].map(productClock);
    if ([known, origin, computed, available, until].includes(null) ||
        !(known <= origin && origin <= computed && computed <= available && available < until) ||
        until > origin + 900000000n || productClock(w.detail.generatedAt) !== origin ||
        ['computed_at', 'available_at', 'valid_until'].some(k => productClock(w[k]) > productClock(b[k]))) return null;
   }
   if(v.applicability.forecast_input_snapshot_id!==b.input_snapshot_id||v.applicability.current_snapshot_id!==s.snapshot_id||v.applicability.same_snapshot!==(b.input_snapshot_id===s.snapshot_id))return null;
   const selected=new Set();let productIndex=0;
   for(const p of b.products){
    const key=JSON.stringify([p.target,p.entity_id,p.physical_scope,p.unit,p.scenario_id]);
    if(!shape(p,productKeys)||!validProductMetadata(p)||selected.has(key)||p.input_snapshot_id!==b.input_snapshot_id||p.scenario_id!==b.scenario_id||p.origin!==b.origin
     ||!digest(p.product_id)||!Array.isArray(p.intervals)||p.intervals.length>576||!validProductGrid(p))return null;
    if(!await verifyWireIdentity(raw,bundleWire.fields.get('products').children[productIndex++],'product_id',p.product_id))return null;
    selected.add(key);
   }
  }
  const remaining=b?.products.find(p=>p.target==='remaining_day_potential_pv');
  const pv=b?.products.find(p=>p.target==='potential_pv');
  if(remaining&&(!pv||remaining.parent_ids.length!==1||remaining.parent_ids[0]!==pv.product_id))return null;
  if(v.advisories!==null&&!validAdvisory(v.advisories,b,v.published_at))return null;
  if(v.advisories!==null&&!await verifyWireIdentity(raw,wire.fields.get('advisories'),'advisory_id',v.advisories.advisory_id))return null;
  return freeze(v);
 }catch{return null;}
}
export function selectHouseholdDomain(state,{domain,nowMs=Date.now()}={}){
 if(!state)return null;
 return Object.fromEntries(Object.entries(state.snapshot.fields).filter(([key])=>key.split('/')[0]===domain).map(([key,f])=>[key,
  Date.parse(f.valid_until)<=nowMs||nowMs-Date.parse(f.observed_at)>f.max_age_seconds*1000?{...f,value:null,status:'unavailable',reason:'expired_source'}:f]));
}
// The publisher clips only the last native PV step at local midnight.
// A matching parent ID alone cannot establish that the child conserved energy.
// Compare each step so offsetting errors cannot cancel in the day total.
function matchesPvRemainder(parent, child) {
 if (!parent || child.parent_ids?.length !== 1 || child.parent_ids[0] !== parent.product_id ||
     child.origin !== parent.origin || !child.intervals.length ||
     child.intervals.length > parent.intervals.length) return false;
 const until = productClock(child.horizon_end);
 if (until === null || until % 1000000n !== 0n) return false;
 let cursor = productClock(parent.origin);
 for (let i = 0; i < child.intervals.length; i++) {
   const source = parent.intervals[i], row = child.intervals[i];
   const start = productClock(source.start), end = productClock(source.end);
   if (start === null || end === null || start !== cursor || start >= until || end <= start ||
       !Number.isFinite(source.value) || source.value < 0 || !Number.isFinite(row.value) || row.value < 0) return false;
   cursor = end < until ? end : until;
   if (productClock(row.start) !== start || productClock(row.end) !== cursor) return false;
   const expected = source.value * (Number(cursor - start) / Number(end - start));
   // The Python issuer multiplies by elapsed seconds before dividing.
   if (Math.abs(row.value - expected) > 8 * Number.EPSILON * expected) return false;
 }
 return cursor === until;
}
export function selectForecastProduct(state,{product,scenarioId,start,end,nowMs=Date.now()}={}){
 const b=state?.forecast;
 if(state?.applicability?.products?.[product]?.available===false)return null;
 if(!Number.isFinite(nowMs)||!b||Date.parse(b.available_at)>nowMs||Date.parse(b.valid_until)<=nowMs||scenarioId!==undefined&&scenarioId!==b.scenario_id)return null;
 const matches=b.products.filter(p=>p.target===product);
 if(matches.length!==1)return null;
 const p=matches[0];
 if(product==='remaining_day_potential_pv' &&
    !matchesPvRemainder(selectForecastProduct(state,{product:'potential_pv',scenarioId,nowMs}),p))return null;
 if(product==='reported_soc' && (p.entity_id!=='battery_bank' || p.physical_scope!=='nominal_storage' ||
    p.unit!=='percent' || p.temporal_kind!=='point'))return null;
 if(p.quality==='unavailable'||Date.parse(p.available_at)>nowMs||Date.parse(p.valid_until)<=nowMs)return null;
 if(p.temporal_kind!=='point'&&((start&&!p.intervals.some(r=>Date.parse(r.start)===Date.parse(start)))||(end&&!p.intervals.some(r=>Date.parse(r.end)===Date.parse(end)))))return null;
 if(start&&Date.parse(start)<Date.parse(p.origin)||end&&Date.parse(end)>Date.parse(p.horizon_end))return null;
 return {...p,intervals:p.intervals.filter(r=>(!start||Date.parse(r.start)>=Date.parse(start))&&(!end||Date.parse(r.end)<=Date.parse(end)))};
}
export function selectHouseholdAdvice(state,{domain,nowMs=Date.now()}={}){
 const a=state?.advisories;
 if(state?.applicability?.products?.advisories?.available===false)return null;
 if(!Number.isFinite(nowMs)||!a||!validAdvisory(a,state?.forecast,state?.published_at)||Date.parse(a.valid_until)<=nowMs
  ||Date.parse(state.forecast.valid_until)<=nowMs||Date.parse(a.evaluated_at)>nowMs)return null;
 return {...a,suggestions:a.suggestions.filter(s=>!domain||s.domains?.includes(domain))};
}
