"""Selected future PV reuse with immutable numerical originals and bounded custody.

The current weather admission is always checked. Only numerical dependencies
form the reusable key; original issue/source/availability lineage stays outside
it. No independent source selection, geometry acquisition, fitting or timer.
"""
from datetime import datetime,time,timedelta,timezone
from hashlib import sha256
from pathlib import Path
from zoneinfo import ZoneInfo
from .codec import canonical,identity,loads
from .control_contracts import instant
from . import extended_pv as legacy
from .pv_original_capsule import encode,decode,MAX_CAPSULE,MAX_ORIGINAL

SCHEMA='earthship-selected-extended-pv-receipt/v2'
SUFFIX='.extended-pv-v2.json'
BACKBONE_SCHEMA='earthship-selected-future-pv-backbone/v1'
BACKBONE_SUFFIX='.future-pv-backbone-v1.json'
BODY_FIELDS=set('schema backbone_id key descriptor profile calendar_source native_forecast assessed_at computed_at available_at availability_scope window automatic_actuation'.split())
FIELDS=legacy.FIELDS
INPUT_FIELDS=set('component calendar_source native_runtime near_term_receipt_sha256 near_term_steps_sha256 native_snapshot_sha256 weather_selection available_by assessed_at owner_profile_sha256 runtime_sha256 backbone physics_key backbone_reused'.split())
OUTPUT_FIELDS=set('origin start end calibration_sha256 model_id forecast_sha256 intervals aggregation physical_calibration_qualified computed_at'.split())


def window_start(origin,join,zone):
    origin,join=instant(origin),instant(join)
    midnight=datetime.combine(origin.astimezone(ZoneInfo(zone)).date()+timedelta(days=1),time.min,ZoneInfo(zone)).astimezone(timezone.utc)
    return min(midnight,join.replace(minute=0,second=0,microsecond=0))


def _selection(owner):
    return dict(profile_sha256=sha256(owner.raw).hexdigest(),runtime_sha256=owner.profile['runtime_sha256'],
        numerical_environment=numerical_environment(),
        calibration_sha256=owner.body['calibration_sha256'],model_id=owner.body['model']['model_sha256'],
        model_body_sha256=identity(owner.body),gain=owner.body['model']['gain'],ready_at=owner.body['ready_at'],
        expires_at=owner.body['expires_at'],timezone=owner.context['timezone'],solar_grid_sha256=owner.context['solar_grid_sha256'],
        physical_sources={k:sha256(v[1]).hexdigest() for k,v in owner.configurations.items()})


def numerical_environment():
    """Bind the interpreter and loaded scalar-math implementation, not uptime.

    Component projection uses Python scalar arithmetic and math. Preserve the
    loaded binaries as well as source identities across an interpreter/libm
    upgrade; a new environment requires a new numerical original.
    """
    import math,platform,sys
    paths={Path(sys.executable).resolve()}
    if getattr(math,'__file__',None):paths.add(Path(math.__file__).resolve())
    for line in Path('/proc/self/maps').read_text().splitlines():
        parts=line.split(maxsplit=5)
        if len(parts)!=6 or not parts[5].startswith('/'):continue
        path=Path(parts[5])
        if path.name.startswith(('libm.so','libpython')):paths.add(path.resolve())
    binaries={}
    for path in sorted(paths):
        digest=sha256();size=0
        with path.open('rb') as stream:
            while block:=stream.read(1024**2):
                size+=len(block)
                if size>128*1024**2:raise ValueError('bounded scalar numerical binary required')
                digest.update(block)
        binaries[str(path)]=digest.hexdigest()
    return dict(python=sys.version,architecture=platform.machine(),float_mantissa_bits=sys.float_info.mant_dig,
        float_rounds=sys.float_info.rounds,binary_sha256s=binaries)


def regime(selection,forecast):
    origin=instant(forecast['origin'])
    if origin<instant(selection['ready_at']):return 'registered_model_not_yet_available'
    if origin>=instant(selection['expires_at']):return 'registered_model_expired'
    if (forecast['site']['timezone']!=selection['timezone'] or
            forecast['rows'][0]['solar']['grid_sha256']!=selection['solar_grid_sha256']):return 'registered_solar_grid_unavailable'
    return None


def descriptor(selection,forecast,positions,native_runtime,start,end):
    from .weather_originals import _original_validation_input,_original_validation_result,_remember_original_validation
    start,end=instant(start),instant(end)
    key,originals=_original_validation_input('extended_pv_descriptor',[selection,forecast,positions,native_runtime,start.isoformat(),end.isoformat()])
    encoded=_original_validation_result(key)
    if encoded is not None:return loads(encoded)
    result=_descriptor(*originals)
    _remember_original_validation(key,canonical(result))
    return result


def _descriptor(selection,forecast,positions,native_runtime,start,end):
    """Point brackets and native hourly energies actually consumed by this window."""
    from weather_learning.native_forecast import validate_native_forecast
    from weather_learning.native_solar_forecast import SCHEMA as FORCING_SCHEMA
    validate_native_forecast(forecast);start,end=instant(start),instant(end)
    if (forecast['schema']!=FORCING_SCHEMA or start.minute or start.second or start.microsecond
            or end.minute or end.second or end.microsecond or not instant(forecast['origin'])<=start<end):
        raise ValueError('complete future source-hour window required')
    rows=[r for r in forecast['rows'] if start<=instant(r['at'])<=end]
    expected=[(start+timedelta(hours=i)).isoformat() for i in range(int((end-start).total_seconds()/3600)+1)]
    if [r['at'] for r in rows]!=expected:raise ValueError('complete numerical weather brackets required')
    forcing=[]
    for i,r in enumerate(rows):
        # The first point contributes temperature/wind interpolation, not the
        # preceding source-hour radiation. Digest/issue wrappers are provenance.
        solar=None if i==0 else {k:r['solar'][k] for k in ('schema','start','end','total_j_m2','direct_j_m2','period_seconds','statistic','grid_sha256')}
        forcing.append(dict(at=r['at'],temp_f=r['tempF'],wind_mph=r['windMph'],solar=solar,
            radiation_wm2=None if i==0 else r['radiationWm2']))
    points=[r for r in positions if start<instant(r['at'])<=end]
    expected_points=[(start+timedelta(minutes=5*i)).isoformat() for i in range(1,int((end-start).total_seconds()/300)+1)]
    if [r['at'] for r in points]!=expected_points:raise ValueError('complete numerical native positions required')
    return dict(schema='earthship-future-pv-numerical-dependencies/v1',selection=loads(canonical(selection)),regime=regime(selection,forecast),
        site=loads(canonical(forecast['site'])),solar_contract=forecast['solar_input_contract'],start=start.isoformat(),end=end.isoformat(),
        native_runtime_sha256=identity(native_runtime),forcing_sha256=identity(forcing),positions_sha256=identity(points))


def _reference(path):
    from component_household_receipt import file_reference
    return file_reference(path,limit=MAX_CAPSULE)


def read_original(ref):
    from household_observation import _private_file
    if not isinstance(ref,dict) or set(ref)!={'path','bytes_sha256','document_sha256'}:raise ValueError('closed PV original reference required')
    path=Path(ref['path'])
    if not path.is_absolute() or path.resolve()!=path:raise ValueError('resolved original PV capsule required')
    raw=_private_file(path,MAX_CAPSULE)[0]
    if sha256(raw).hexdigest()!=ref['bytes_sha256'] or identity(loads(raw))!=ref['document_sha256']:
        raise ValueError('literal original PV capsule differs')
    return decode(raw)


def _body(value):
    if (not isinstance(value,dict) or set(value)!=BODY_FIELDS or value['schema']!=BACKBONE_SCHEMA
            or value['automatic_actuation'] is not False or len(canonical(value))>MAX_ORIGINAL
            or value['backbone_id']!=identity({k:v for k,v in value.items() if k!='backbone_id'})
            or value['key']!=identity(value['descriptor'])):raise ValueError('closed original future backbone required')
    d=value['descriptor'];f=value['native_forecast'];w=value['window']
    if (w['window_sha256']!=identity({k:v for k,v in w.items() if k!='window_sha256'})
            or w['calibration_sha256']!=d['selection']['calibration_sha256'] or w['reason']!=d['regime']
            or w['mode']!=('selected_native_gain' if d['regime'] is None else 'native_components_raw_fallback')
            or value['availability_scope']!='original_model_result_in_memory' or value['available_at']!=value['computed_at']
            or not instant(f['origin'])<=instant(value['assessed_at'])<=instant(value['computed_at'])<=instant(f['origin'])+timedelta(seconds=85)):
        raise ValueError('original backbone model or clocks differ')
    for projection in ('raw_projection','projection'):
        p=w[projection]
        if (p['projection_sha256']!=identity({k:v for k,v in p.items() if k!='projection_sha256'})
                or p['forecast_sha256']!=f['forecast_sha256'] or p['origin']!=d['start'] or p['through']!=d['end']):
            raise ValueError('original backbone projection differs')
    return value


def _backbone(context,owner,store,reserve,guard):
    from household_observation import _directory
    from household_ac_load_store import _immutable
    from component_household_receipt import file_reference
    if owner._origin is not None and owner._origin!=context['origin']:raise ValueError('one original owner opportunity required')
    owner._origin=context['origin'];owner.verify();guard();store=Path(store);_directory(store)
    f=context['forecast'];start=window_start(f['origin'],context['start'].isoformat(),f['site']['timezone']);end=context['end']
    d=descriptor(_selection(owner),f,context['positions'],context['native_runtime'],start.isoformat(),end.isoformat());key=identity(d)
    path=store/(key+BACKBONE_SUFFIX)
    if path.exists():
        value=_body(read_original(_reference(path)))
        if value['descriptor']!=d or instant(value['native_forecast']['origin'])>context['origin'] or instant(value['available_at'])>context['now']:
            raise ValueError('future or different numerical backbone refused')
        # Admit its old input custody independently of the new issue. Current
        # numerical equivalence does not replace its original source clocks.
        old_positions=legacy._calendar_positions(value['calendar_source'],forecast=value['native_forecast'],expected_native_runtime=context['native_runtime'])
        if descriptor(_selection(owner),value['native_forecast'],old_positions,context['native_runtime'],d['start'],d['end'])!=d:
            raise ValueError('original backbone numerical dependencies changed')
        reused=True
    else:
        window=legacy._project(owner,forecast=f,positions=context['positions'],start=start,end=end)
        computed=owner.clock().isoformat()
        value=dict(schema=BACKBONE_SCHEMA,key=key,descriptor=d,profile=file_reference(owner.path,limit=32768),
            calendar_source=context['source'],native_forecast=f,assessed_at=context['now'].isoformat(),computed_at=computed,available_at=computed,availability_scope='original_model_result_in_memory',
            window=window,automatic_actuation=False)
        value['backbone_id']=identity(value);_body(value);raw=encode(value)
        owner.verify();guard();reserve(len(raw));_immutable(path,raw);reused=False
    if value['window']['projection']['calibrated_segments']>0:owner._used=True
    owner.verify();guard()
    return value,_reference(path),reused


def slice_steps(backbone,start,end):
    """Preserve incumbent floating operation order at a partial native join."""
    b=_body(backbone);start,end=instant(start),instant(end);cursor=start;steps=[]
    gain=b['descriptor']['selection']['gain'];window=b['window']
    for row in window['raw_projection']['segments']:
        left,right=max(start,instant(row['start'])),min(end,instant(row['end']))
        if left>=right:continue
        if left!=cursor:raise ValueError('complete native backbone slice required')
        value=row['potential_dc_w']*((right-left).total_seconds()/3600000)
        if window['mode']=='selected_native_gain' and row['method']=='native_components':value*=gain
        steps.append(dict(start=left.isoformat(),end=right.isoformat(),potential_pv_kwh=value));cursor=right
    if cursor!=end:raise ValueError('complete native backbone end required')
    return steps


def _seal(component,component_path,owner,context,selection,backbone,ref,reused,computed):
    from component_household_receipt import file_reference
    out=component['output'];original=component['native_forecast']
    suffix=legacy.hourly_suffix(slice_steps(backbone,context['start'].isoformat(),context['end'].isoformat()),
        start=context['start'].isoformat(),end=context['end'].isoformat())
    reference=file_reference(component_path,limit=2*1024**2)
    if reference['document_sha256']!=identity(component):raise ValueError('literal near-term component original differs')
    result=dict(schema=SCHEMA,issued=False,automatic_actuation=False,native_forecast=context['forecast'],
        inputs=dict(component=reference,calendar_source=context['source'],native_runtime=context['native_runtime'],
            near_term_receipt_sha256=component['receipt_sha256'],near_term_steps_sha256=identity(out['steps']),
            native_snapshot_sha256=original['snapshot_sha256'],weather_selection=selection,available_by=original['available_by'],
            assessed_at=context['now'].isoformat(),owner_profile_sha256=sha256(owner.raw).hexdigest(),runtime_sha256=owner.profile['runtime_sha256'],
            backbone=ref,physics_key=backbone['key'],backbone_reused=reused),
        output=dict(origin=context['origin'].isoformat(),start=context['start'].isoformat(),end=context['end'].isoformat(),
            calibration_sha256=out['calibration_sha256'],model_id=out['calibration_model_sha256'],forecast_sha256=context['forecast']['forecast_sha256'],
            intervals=suffix,aggregation='exact_native_energy_by_utc_hour/v1',physical_calibration_qualified=False,computed_at=owner.clock().isoformat() if computed is None else computed))
    result['receipt_sha256']=identity(result)
    return result


def prepare(component,*,component_path,owner,calendar,weather_evidence,weather_view,now,store,reserve,guard=lambda:None):
    from .weather_originals import validate_weather_original
    validate_weather_original(weather_evidence,weather_view)
    p=weather_evidence['provider'];pin=p['source']['snapshot_sha256'];snapshot=weather_evidence['production']['source_originals'][pin]
    selection=dict(weather_id=weather_evidence['weather_id'],evidence_id=weather_evidence['evidence_id'],provider=p,
        near_snapshot_sha256=weather_evidence['native_forecast']['snapshot_sha256'],extended_snapshot_sha256=pin,
        plan_receipt_sha256=weather_evidence['plan_receipt_sha256'])
    context=legacy.prepare_context(component,owner=owner,calendar=calendar,selection=selection,snapshot=snapshot,now=now)
    backbone,ref,reused=_backbone(context,owner,store,reserve,guard)
    result=_seal(component,component_path,owner,context,selection,backbone,ref,reused,None)
    validate(result,component=component,now=owner.clock().isoformat());owner.verify();guard()
    return result


def validate(receipt,*,component,now):
    if (not isinstance(receipt,dict) or set(receipt)!=FIELDS or receipt['schema']!=SCHEMA
            or receipt['issued'] is not False or receipt['automatic_actuation'] is not False
            or len(canonical(receipt))>MAX_ORIGINAL or receipt['receipt_sha256']!=identity({k:v for k,v in receipt.items() if k!='receipt_sha256'})):
        raise ValueError('closed identified backbone extension required')
    i=receipt['inputs'];o=receipt['output'];near=component['output'];f=component['native_forecast']
    if set(i)!=INPUT_FIELDS or set(o)!=OUTPUT_FIELDS or type(i['backbone_reused']) is not bool:
        raise ValueError('closed backbone extension dependencies required')
    b=_body(read_original(i['backbone']));s=b['descriptor']['selection']
    if (i['near_term_receipt_sha256']!=component['receipt_sha256'] or i['component']['document_sha256']!=identity(component)
            or i['near_term_steps_sha256']!=identity(near['steps']) or i['native_snapshot_sha256']!=f['snapshot_sha256']
            or i['available_by']!=f['available_by'] or o['origin']!=near['issued_at']
            or i['runtime_sha256']!=identity(component['runtime_manifest']) or s['runtime_sha256']!=i['runtime_sha256']
            or i['owner_profile_sha256']!=component['inputs']['owner_profile']['bytes_sha256'] or s['profile_sha256']!=i['owner_profile_sha256']
            or i['calendar_source']['selection']!={k:component['inputs']['context']['producer'][k] for k in ('stage','deployment_sha256')}
            or o['model_id']!=near['calibration_model_sha256'] or s['model_id']!=o['model_id']
            or o['calibration_sha256']!=near['calibration_sha256'] or s['calibration_sha256']!=o['calibration_sha256']
            or o['aggregation']!='exact_native_energy_by_utc_hour/v1' or o['physical_calibration_qualified'] is not False
            or instant(o['start'])!=instant(near['steps'][-1]['end']) or instant(o['start'])!=instant(o['origin'])+timedelta(hours=24)
            or not instant(o['origin'])<=instant(i['assessed_at'])<=instant(o['computed_at'])<=instant(now)<instant(o['origin'])+timedelta(minutes=15)
            or instant(b['computed_at'])>instant(o['computed_at']) or i['physics_key']!=b['key']):
        raise ValueError('same original selected backbone context required')
    if (not instant(o['start'])<instant(o['end'])<=instant(o['origin'])+timedelta(hours=336)
            or instant(o['end']).astimezone(ZoneInfo(f['site']['timezone'])).time()!=time.min):
        raise ValueError('complete bounded extended local days required')
    if i['backbone_reused']:
        if instant(b['available_at'])>instant(i['assessed_at']) or instant(b['native_forecast']['origin'])>instant(o['origin']):
            raise ValueError('future backbone unavailable at issue assessment')
    elif b['native_forecast']['origin']!=o['origin'] or b['assessed_at']!=i['assessed_at']:
        raise ValueError('original backbone creation opportunity differs')
    positions=legacy._calendar_positions(i['calendar_source'],forecast=f,expected_native_runtime=i['native_runtime'])
    expected_start=window_start(o['origin'],o['start'],f['site']['timezone']).isoformat()
    d=descriptor(s,receipt['native_forecast'],positions,i['native_runtime'],expected_start,o['end'])
    if d!=b['descriptor'] or receipt['native_forecast']['forecast_sha256']!=o['forecast_sha256']:
        raise ValueError('current selected numerical dependencies differ from backbone')
    if (receipt['native_forecast']['origin']!=f['origin'] or receipt['native_forecast']['available_by']!=f['available_by']
            or receipt['native_forecast']['snapshot_sha256']!=i['weather_selection']['extended_snapshot_sha256']):
        raise ValueError('current selected original forcing differs')
    expected=legacy.hourly_suffix(slice_steps(b,o['start'],o['end']),start=o['start'],end=o['end'])
    if canonical(expected)!=canonical(o['intervals']) or len(near['steps'])+len(expected)>576:
        raise ValueError('exact backbone energy aggregation differs')
    return receipt


def verify_originals(receipt):
    legacy.verify_originals(receipt)
    b=_body(read_original(receipt['inputs']['backbone']))
    # A reused backbone keeps its own original geometry/profile custody too.
    from component_household_receipt import read_reference
    read_reference(b['profile'],limit=32768)
    from household_observation import _private_file
    from site_daylight import MAX_BYTES
    for r in b['calendar_source']['packets']:
        if sha256(_private_file(Path(r['path']),MAX_BYTES)[0]).hexdigest()!=r['original_file_sha256']:
            raise ValueError('original backbone geometry changed before publication')
    return True


def replay(receipt,*,owner):
    from component_household_receipt import read_reference
    from weather_learning.production_pv_runtime import ComponentOwner
    from weather_learning.native_forecast import _snapshot,_decode
    component=read_reference(receipt['inputs']['component'],limit=2*1024**2)
    i=receipt['inputs'];b=_body(read_original(i['backbone']));read_reference(b['profile'],limit=32768)
    anchor=ComponentOwner(b['profile']['path'],expected_sha256=b['profile']['bytes_sha256'],clock=lambda:instant(b['assessed_at']))
    points=legacy._calendar_positions(b['calendar_source'],forecast=b['native_forecast'],expected_native_runtime=i['native_runtime'])
    d=descriptor(_selection(anchor),b['native_forecast'],points,i['native_runtime'],b['descriptor']['start'],b['descriptor']['end'])
    if d!=b['descriptor']:raise ValueError('original backbone admission differs')
    window=legacy._project(anchor,forecast=b['native_forecast'],positions=points,start=instant(d['start']),end=instant(d['end']))
    if canonical(window)!=canonical(b['window']):raise ValueError('independent backbone numerical replay differs')
    context=legacy.prepare_context(component,owner=owner,calendar={'source':i['calendar_source']},selection=i['weather_selection'],
        snapshot=_snapshot(_decode(receipt['native_forecast']['source_original'])),now=i['assessed_at'])
    if descriptor(_selection(owner),context['forecast'],context['positions'],context['native_runtime'],d['start'],d['end'])!=d:
        raise ValueError('replayed current numerical dependencies differ')
    rebuilt=_seal(component,i['component']['path'],owner,context,i['weather_selection'],b,i['backbone'],i['backbone_reused'],receipt['output']['computed_at'])
    validate(rebuilt,component=component,now=receipt['output']['computed_at']);verify_originals(rebuilt)
    if canonical(rebuilt)!=canonical(receipt):raise ValueError('original backbone extension replay differs')
    return receipt
