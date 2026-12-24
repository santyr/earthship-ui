"""Versioned typed fields over the existing immutable snapshot. No acquisition."""
from math import isfinite
import re
from .codec import canonical, loads
from .snapshot import HouseholdSnapshot
from .control_contracts import instant

SCHEMA='earthship-household-snapshot/v7'
KEY=re.compile(r'[a-z][a-z0-9_]{0,63}(?:/[a-z][a-z0-9_]{0,63}){3}\Z')
DIGEST=re.compile(r'[0-9a-f]{64}\Z')
NATIVE={'native_observation','physical_feedback'}
UNITS={'number':{'degF','degC','percent','W','kW','kWh','V','A','W/m2','m/s','ppm','litre'},'boolean':{'boolean'},'enum':{'enum'}}
SPEC_KEYS={'key','value_type','unit','source_id','source_epoch','hardware_epoch','mapping_epoch','transform_version',
           'temporal_kind','max_age_seconds','minimum','maximum','enum_values','kind'}
FIELD_KEYS={'key','kind','value','unit','temporal_kind','interval_start','interval_end','observed_at','received_at',
 'available_at','valid_until','last_changed_at','source_ref','source_id','source_epoch','hardware_epoch','mapping_epoch',
 'producer_id','dependencies','status','reason','uncertainty','value_type','max_age_seconds','transform_version'}

def detached(value):return loads(canonical(value))
def clock(value):
    if not isinstance(value,str):raise ValueError('offset timestamp required')
    return instant(value)
def _validate_last_change(changed_at, observed_at):
    if changed_at is not None and (observed_at is None or clock(changed_at) > clock(observed_at)):
        raise ValueError('last change must be at or before the native observation')

def normalize_observation(raw_receipt, *, field_spec, available_at):
    s=detached(field_spec);r=detached(raw_receipt)
    if set(s)-SPEC_KEYS or not KEY.fullmatch(s.get('key','')):raise ValueError('closed semantic field specification required')
    for name in ('unit','source_id','transform_version'):
        if not isinstance(s.get(name),str) or not 1<=len(s[name])<=128:raise ValueError('explicit field binding required')
    for name in ('source_epoch','hardware_epoch','mapping_epoch'):
        if name not in s:raise ValueError('explicit or unknown epoch required')
        if s.get(name) is not None and (not isinstance(s[name],str) or not 1<=len(s[name])<=128):raise ValueError('explicit or unknown epoch required')
    if s.get('value_type') not in UNITS or s['unit'] not in UNITS[s['value_type']] or s['transform_version'] not in ('identity/v1','legacy_receipt/v1','charger_stage_context/v1'):raise ValueError('unsupported unit or transform')
    if s['value_type'] not in ('number','boolean','enum') or s['temporal_kind'] not in ('point','interval_mean','interval_total','enum_state'):raise ValueError('unsupported field type')
    for name in ('minimum','maximum'):
        if name in s and (type(s[name]) not in (int,float) or not isfinite(s[name])):raise ValueError('finite numeric range policy required')
    if s['value_type']=='enum' and (not isinstance(s.get('enum_values'),list) or not 1<=len(s['enum_values'])<=64 or any(not isinstance(v,str) or not 1<=len(v)<=128 for v in s['enum_values']) or len(s['enum_values'])!=len(set(s['enum_values']))):raise ValueError('closed documented enum vocabulary required')
    if type(s['max_age_seconds']) is not int or not 0<s['max_age_seconds']<=86400:raise ValueError('bounded native freshness required')
    if r.get('source_id')!=s['source_id'] or (r.get('source_ref') is not None and not DIGEST.fullmatch(r['source_ref'])):raise ValueError('source binding differs')
    # Adapters may supply already normalized receipt semantics. Do not silently
    # relabel a different unit, entity or physical scope with the registry's
    # selected meaning. Older receipts rely on the existing explicit binding.
    _,entity,_,scope=s['key'].split('/')
    bindings = {key: s[key] for key in (
        'key', 'unit', 'value_type', 'temporal_kind', 'transform_version',
        'source_epoch', 'hardware_epoch', 'mapping_epoch')}
    bindings.update(entity_id=entity, physical_scope=scope, kind=s.get('kind', 'measurement'))
    for name, expected in bindings.items():
        if name in r and r[name] != expected:
            raise ValueError('receipt '+name+' differs from selected field')
    # The adapter can learn of a receipt later, never before the receipt existed.
    if r.get('available_at') is not None and (
            available_at is None or clock(available_at) < clock(r['available_at'])):
        raise ValueError('available_at precedes original source availability')
    times={k:r.get(k) for k in ('observed_at','received_at','valid_until')};times['available_at']=available_at
    for v in times.values():
        if v is not None:clock(v)
    if any(v is None for v in times.values()) and (r.get('value') is not None or not r.get('reason')):raise ValueError('unknown native clocks require explicit unavailability')
    if all(v is not None for v in times.values()) and (clock(times['observed_at'])>clock(times['received_at']) or clock(times['received_at'])>clock(available_at) or clock(times['valid_until'])<=clock(times['observed_at'])):raise ValueError('source clocks inconsistent')
    value=r.get('value');reason=r.get('reason');kind=s.get('kind','measurement')
    if kind not in ('measurement','operator_report','derived_estimate'):raise ValueError('unsupported evidence kind')
    if kind=='measurement' and r.get('evidence_class') not in NATIVE:
        if value is not None or reason is None:reason='not_physical_observation'
        value=None
    if value is None:
        if not isinstance(reason,str) or not reason:raise ValueError('missing value requires reason')
    elif reason is not None:raise ValueError('available value cannot have missing reason')
    elif s['value_type']=='number':
        if type(value) not in (int,float) or not isfinite(value) or not s.get('minimum',float('-inf'))<=value<=s.get('maximum',float('inf')):raise ValueError('finite physical number required')
    elif s['value_type']=='boolean':
        if type(value) is not bool:raise ValueError('Boolean required')
    elif not isinstance(value,str) or value not in s.get('enum_values',[]):raise ValueError('documented enum required')
    start=r.get('interval_start');end=r.get('interval_end')
    if s['temporal_kind'] in ('interval_mean','interval_total'):
        if not clock(start)<clock(end)<=clock(times['observed_at']):raise ValueError('explicit completed interval required')
    elif start is not None or end is not None:raise ValueError('point has no interval')
    changed=r.get('last_changed_at')
    _validate_last_change(changed, times['observed_at'])
    dependencies=r.get('dependencies',[])
    if not isinstance(dependencies,list) or len(dependencies)>64 or any(not DIGEST.fullmatch(x) for x in dependencies):raise ValueError('bounded dependency references required')
    if kind=='derived_estimate' and not dependencies:raise ValueError('estimate requires dependencies')
    return dict(key=s['key'],kind=kind,value=value,unit=s['unit'],temporal_kind=s['temporal_kind'],interval_start=start,interval_end=end,
      **times,last_changed_at=changed,source_ref=r.get('source_ref'),source_id=s['source_id'],source_epoch=s['source_epoch'],
      hardware_epoch=s['hardware_epoch'],mapping_epoch=s['mapping_epoch'],producer_id=r.get('producer_id',s['source_id']),
      dependencies=dependencies,status='available' if value is not None else 'unavailable',reason=reason,uncertainty=r.get('uncertainty'),
      value_type=s['value_type'],max_age_seconds=s['max_age_seconds'],transform_version=s['transform_version'])

def validate_field(f):
    if not isinstance(f,dict) or set(f)!=FIELD_KEYS or not KEY.fullmatch(f.get('key','')):raise ValueError('closed semantic observation required')
    if f['kind'] not in ('measurement','operator_report','derived_estimate') or f['status'] not in ('available','unavailable'):raise ValueError('explicit evidence class required')
    if f['value_type'] not in UNITS or f['unit'] not in UNITS[f['value_type']]:raise ValueError('typed observation required')
    value=f['value']
    if f['status']=='unavailable':
        if value is not None or not isinstance(f['reason'],str) or not 1<=len(f['reason'])<=96:raise ValueError('missing value and reason required')
    elif value is None or f['reason'] is not None:raise ValueError('available observation requires a value and no reason')
    elif f['value_type']=='number' and (type(value) not in (int,float) or not isfinite(value)):raise ValueError('finite numeric field required')
    elif f['value_type']=='boolean' and type(value) is not bool:raise ValueError('Boolean field required')
    elif f['value_type']=='enum' and (not isinstance(value,str) or len(value)>128):raise ValueError('bounded enum required')
    for name in ('observed_at','received_at','available_at','valid_until'):
        if f[name] is not None:clock(f[name])
    _validate_last_change(f['last_changed_at'], f['observed_at'])
    if f['status']=='available' and (any(f[k] is None for k in ('observed_at','received_at','available_at','valid_until')) or f['source_ref'] is None):raise ValueError('available field requires complete clocks and original reference')
    if all(f[k] is not None for k in ('observed_at','received_at','available_at','valid_until')) and (not clock(f['observed_at'])<=clock(f['received_at'])<=clock(f['available_at']) or clock(f['valid_until'])<=clock(f['observed_at'])):raise ValueError('source clocks inconsistent')
    if f['source_ref'] is not None and not DIGEST.fullmatch(f['source_ref']):raise ValueError('original reference invalid')
    if type(f['max_age_seconds']) is not int or not 0<f['max_age_seconds']<=86400:raise ValueError('bounded source identity/freshness required')
    for name in ('source_id','producer_id','transform_version','unit'):
        if not isinstance(f[name],str) or not 1<=len(f[name])<=128:raise ValueError('explicit field provenance required')
    for name in ('source_epoch','hardware_epoch','mapping_epoch'):
        if f[name] is not None and (not isinstance(f[name],str) or not 1<=len(f[name])<=128):raise ValueError('explicit or unknown epoch required')
    if f['status']=='available' and f['source_epoch'] is None:raise ValueError('available field requires a source epoch')
    if f['temporal_kind'] not in ('point','enum_state','interval_mean','interval_total'):raise ValueError('temporal semantics required')
    if f['temporal_kind'] in ('interval_mean','interval_total'):
        if not clock(f['interval_start'])<clock(f['interval_end'])<=clock(f['observed_at']):raise ValueError('interval clocks differ')
    elif f['interval_start'] is not None or f['interval_end'] is not None:raise ValueError('point has no interval')
    if not isinstance(f['dependencies'],list) or len(f['dependencies'])>64 or any(not DIGEST.fullmatch(x) for x in f['dependencies']):raise ValueError('bounded dependency identities required')
    if f['kind']=='derived_estimate' and not f['dependencies']:raise ValueError('estimate dependencies required')
    if f['uncertainty'] is not None:raise ValueError('uncertainty requires a versioned bounded contract')
    return f

def build_household_snapshot(*,observations,estimates,entity_registry,operating_context,as_of,known_at,temporal_policy,code_revision,config_revision):
    a,k=clock(as_of),clock(known_at)
    if not re.fullmatch('[0-9a-f]{40}',code_revision) or not DIGEST.fullmatch(config_revision):raise ValueError('explicit source/config identities required')
    if not isinstance(observations,list) or not isinstance(estimates,list) or len(observations)+len(estimates)>256:raise ValueError('bounded fields required')
    if (not isinstance(temporal_policy,dict) or set(temporal_policy)!={'groups'}
            or not isinstance(temporal_policy['groups'],dict) or len(temporal_policy['groups'])>32):
        raise ValueError('closed bounded temporal policy required')
    fields={}
    for original in observations+estimates:
        f=validate_field(detached(original))
        if set(f)!=FIELD_KEYS or not KEY.fullmatch(f['key']) or f['key'] in fields:raise ValueError('one validated owner per field required')
        for name in ('observed_at','received_at','available_at','valid_until'):
            if f[name] is not None:clock(f[name])
        reason=f['reason']
        if f['available_at'] is not None and clock(f['available_at'])>k or f['observed_at'] is not None and clock(f['observed_at'])>a:reason='future_source'
        elif f['status']=='available' and (a>=clock(f['valid_until']) or (a-clock(f['observed_at'])).total_seconds()>f['max_age_seconds']):reason='expired_source'
        if reason is not None:f.update(value=None,status='unavailable',reason=reason)
        fields[f['key']]=f
    completeness={}
    for group,policy in temporal_policy['groups'].items():
        if (not isinstance(group,str) or not re.fullmatch('[a-z][a-z0-9_]{0,63}',group)
                or not isinstance(policy,dict) or set(policy)!={'required_fields','max_skew_seconds'}):
            raise ValueError('closed field group required')
        keys=policy['required_fields'];limit=policy['max_skew_seconds']
        if (not isinstance(keys,list) or not 1<=len(keys)<=256
                or any(not isinstance(key,str) or not KEY.fullmatch(key) for key in keys)
                or len(set(keys))!=len(keys)):
            raise ValueError('group requires bounded unique semantic fields')
        if type(limit) is not int or not 0<=limit<=86400:raise ValueError('explicit group skew required')
        good=all(x in fields and fields[x]['status']=='available' for x in keys)
        if good:
            clocks=[clock(fields[x]['observed_at']) for x in keys];good=(max(clocks)-min(clocks)).total_seconds()<=limit
        completeness[group]=dict(available=good,reason=None if good else 'required_source_unavailable_or_skewed')
    content=dict(schema=SCHEMA,as_of=as_of,known_at=known_at,code_revision=code_revision,config_revision=config_revision,
      fields=fields,entity_registry=entity_registry,operating_context=operating_context,temporal_policy=temporal_policy,
      completeness=completeness,planner_authority='none')
    return HouseholdSnapshot(canonical(content))

def restore_shared_snapshot(document):
    v=detached(document);expected=v.pop('snapshot_id',None)
    if set(v)!={'schema','as_of','known_at','code_revision','config_revision','fields','entity_registry','operating_context','temporal_policy','completeness','planner_authority'} or v['schema']!=SCHEMA or v['planner_authority']!='none':raise ValueError('closed shared snapshot required')
    clock(v['as_of']);clock(v['known_at'])
    if len(v['fields'])>256:raise ValueError('bounded fields required')
    for key,f in v['fields'].items():
        validate_field(f)
        if f['key']!=key:raise ValueError('semantic field key differs')
    s=HouseholdSnapshot(canonical(v))
    if s.snapshot_id!=expected:raise ValueError('snapshot integrity differs')
    rebuilt=build_household_snapshot(observations=list(v['fields'].values()),estimates=[],entity_registry=v['entity_registry'],operating_context=v['operating_context'],as_of=v['as_of'],known_at=v['known_at'],temporal_policy=v['temporal_policy'],code_revision=v['code_revision'],config_revision=v['config_revision'])
    if rebuilt.content!=s.content:raise ValueError('snapshot semantics differ')
    return s
