"""Extended PV over original common inputs and the existing future-PV kernels."""
from datetime import datetime,time,timedelta,timezone
from hashlib import sha256
from pathlib import Path
from zoneinfo import ZoneInfo
from .codec import canonical,identity,loads
from .state_fields import clock
from . import extended_pv as legacy
from . import extended_pv_backbone as kernels
from .pv_original_capsule import encode,decode,MAX_CAPSULE,MAX_ORIGINAL

SCHEMA='earthship-independent-extended-pv/v1'
RECORD='earthship-independent-future-pv-original/v1'
SUFFIX='.independent-future-pv-v1.json'
FIELDS=set('schema receipt_sha256 inputs output automatic_actuation'.split())
INPUTS=set('inputs_id energy_receipt_sha256 near_steps_sha256 weather_inputs_id weather_evidence_id backbone backbone_input_retention physics_key backbone_reused assessed_at'.split())
OUTPUT=set('origin start end intervals computed_at model_id calibration_sha256 aggregation physical_calibration_qualified'.split())


def context(frozen,weather,*,assessed_at):
    from .frozen_weather import _read_projection,_remember_projection
    key=canonical(dict(forecast=sha256(frozen.content).hexdigest(),weather=sha256(weather.content).hexdigest(),assessed_at=assessed_at))
    encoded=_read_projection('extended_context',key)
    if encoded is not None:
        result=loads(encoded)
        for name in ('origin','now','start','end'):result[name]=clock(result[name])
        return result
    result=_context(frozen,weather,assessed_at=assessed_at)
    _remember_projection('extended_context',key,canonical(result))
    return result


def _context(frozen,weather,*,assessed_at):
    frozen.validate_weather(weather);data=frozen.to_dict()
    if data['schema']!='earthship-frozen-forecast-intake/v3' or data['extended_geometry'] is None or data['component_selection'] is None:
        raise ValueError('original selected extended geometry and PV owner required')
    w=weather.to_dict();provider=w['provider'];native=w['native_forecast']
    if provider.get('extended_status')!='AVAILABLE':raise ValueError('original selected extended weather required')
    snapshot=w['source_originals'][provider['source']['snapshot_sha256']]
    origin=clock(native['origin']);now=clock(assessed_at);start=origin+timedelta(hours=24)
    if not origin<=now<=origin+timedelta(seconds=85):raise ValueError('original extended PV opportunity required')
    from weather_learning.native_solar_forecast import REQUIRED
    times=None
    for variable in REQUIRED:
        supported={clock(p['valid_at']) for p in snapshot['points'] if p['variable']==variable and p['statistic']=='mean' and p['value'] is not None}
        times=supported if times is None else times&supported
    last=origin.replace(minute=0,second=0,microsecond=0)
    if last not in times:raise ValueError('original extended source hour unavailable')
    while last+timedelta(hours=1) in times:last+=timedelta(hours=1)
    zone=ZoneInfo(native['site']['timezone']);source=data['extended_geometry']['source'];ends=[]
    for ref in source['packets']:
        end=datetime.combine(datetime.fromisoformat(ref['day']).date()+timedelta(days=1),time.min,zone).astimezone(timezone.utc)
        if start<end<=last and end<=origin+timedelta(hours=336):ends.append(end)
    if not ends:raise ValueError('complete original extended local day unavailable')
    end=max(ends);forecast=legacy._forecast(snapshot,native,end)
    first=source['packets'][0]
    packet=loads(data['extended_geometry']['originals'][first['path']])
    return dict(origin=origin,now=now,start=start,end=end,forecast=forecast,source=source,
        positions=frozen.positions(weather,extended=True),native_runtime=packet['geometry']['native_runtime'])


def read_record(reference):
    from household_observation import _private_file
    if not isinstance(reference,dict) or set(reference)!={'path','bytes_sha256','record_id'}:
        raise ValueError('closed independent future PV reference required')
    path=Path(reference['path'])
    if not path.is_absolute() or path.resolve()!=path:raise ValueError('resolved independent PV original required')
    raw=_private_file(path,MAX_CAPSULE)[0]
    if sha256(raw).hexdigest()!=reference['bytes_sha256']:raise ValueError('literal independent PV original differs')
    record=decode(raw)
    if (set(record)!={'schema','record_id','input_retention','backbone'} or record['schema']!=RECORD or
            record['record_id']!=reference['record_id'] or record['record_id']!=identity({k:v for k,v in record.items() if k!='record_id'})):
        raise ValueError('identified independent future PV original required')
    kernels._body(record['backbone'])
    return record


def record_inputs(record,*,store):
    from .weather_originals import read_forecast_inputs,read_weather_inputs
    frozen=read_forecast_inputs(store,record['input_retention']);data=frozen.to_dict()
    weather=read_weather_inputs(store,data['weather_retention'])
    b=record['backbone'];c=context(frozen,weather,assessed_at=b['assessed_at']);d=b['descriptor']
    selection=data['component_selection']
    profile=loads(selection['profile_raw']);model=loads(selection['model_raw'])
    expected=dict(profile_sha256=sha256(selection['profile_raw'].encode()).hexdigest(),runtime_sha256=profile['runtime_sha256'],
        calibration_sha256=model['calibration_sha256'],model_id=model['model']['model_sha256'],model_body_sha256=identity(model),
        gain=model['model']['gain'],ready_at=model['ready_at'],expires_at=model['expires_at'],
        timezone=model['context']['timezone'],solar_grid_sha256=model['context']['solar_grid_sha256'],
        physical_sources={k:sha256(v['raw'].encode()).hexdigest() for k,v in selection['sources'].items()})
    if (b['native_forecast']!=c['forecast'] or b['calendar_source']!=c['source'] or
            set(d['selection'])!=set(expected)|{'numerical_environment'} or
            any(d['selection'].get(k)!=v for k,v in expected.items()) or
            d['selection']['profile_sha256']!=sha256(selection['profile_raw'].encode()).hexdigest() or
            b['profile']['bytes_sha256']!=d['selection']['profile_sha256'] or
            kernels.descriptor(d['selection'],c['forecast'],c['positions'],c['native_runtime'],d['start'],d['end'])!=d):
        raise ValueError('original independent future PV dependencies differ')
    return frozen,weather


def prepare(*,frozen,input_retention,weather,weather_evidence,weather_view,energy,owner,store,shared_store,reserve,clock_now,guard):
    from .weather_originals import validate_weather_original,read_forecast_inputs
    from component_household_receipt import file_reference
    from household_ac_load_store import _immutable
    from household_observation import _directory,_private_file
    validate_weather_original(weather_evidence,weather_view)
    if weather_evidence.get('frozen_inputs')!=weather.to_dict():raise ValueError('same original selected weather preparation required')
    if read_forecast_inputs(shared_store,input_retention).content!=frozen.content:raise ValueError('retained independent extension inputs differ')
    c=context(frozen,weather,assessed_at=clock_now().isoformat());selection=kernels._selection(owner)
    if sha256(frozen.to_dict()['component_selection']['profile_raw'].encode()).hexdigest()!=selection['profile_sha256']:
        raise ValueError('original captured PV owner required')
    owner.verify();guard()
    if owner._origin is not None and owner._origin!=c['origin']:raise ValueError('one original PV opportunity required')
    owner._origin=c['origin']
    start=kernels.window_start(c['forecast']['origin'],c['start'].isoformat(),c['forecast']['site']['timezone'])
    descriptor=kernels.descriptor(selection,c['forecast'],c['positions'],c['native_runtime'],start.isoformat(),c['end'].isoformat())
    key=identity(descriptor);store=Path(store);_directory(store);path=store/(key+SUFFIX)
    if path.exists():
        raw=_private_file(path,MAX_CAPSULE)[0]
        body=decode(raw);reference=dict(path=str(path),bytes_sha256=sha256(raw).hexdigest(),record_id=body['record_id'])
        body=read_record(reference);record_inputs(body,store=shared_store);b=body['backbone']
        if b['descriptor']!=descriptor or clock(b['native_forecast']['origin'])>c['origin'] or clock(b['available_at'])>c['now']:
            raise ValueError('future or different independent PV backbone refused')
        reused=True
    else:
        window=legacy._project(owner,forecast=c['forecast'],positions=c['positions'],start=start,end=c['end'])
        computed=clock_now().isoformat()
        b=dict(schema=kernels.BACKBONE_SCHEMA,key=key,descriptor=descriptor,profile=file_reference(owner.path,limit=32768),
            calendar_source=c['source'],native_forecast=c['forecast'],assessed_at=c['now'].isoformat(),computed_at=computed,
            available_at=computed,availability_scope='original_model_result_in_memory',window=window,automatic_actuation=False)
        b['backbone_id']=identity(b);kernels._body(b)
        body=dict(schema=RECORD,input_retention=input_retention,backbone=b);body['record_id']=identity(body)
        raw=encode(body);owner.verify();guard();reserve(len(raw));_immutable(path,raw)
        reference=dict(path=str(path),bytes_sha256=sha256(raw).hexdigest(),record_id=body['record_id'])
        read_record(reference);reused=False
    if b['window']['projection']['calibrated_segments']>0:owner._used=True
    owner.verify();guard()
    rows=legacy.hourly_suffix(kernels.slice_steps(b,c['start'].isoformat(),c['end'].isoformat()),start=c['start'].isoformat(),end=c['end'].isoformat())
    result=dict(schema=SCHEMA,automatic_actuation=False,
        inputs=dict(inputs_id=frozen.to_dict()['inputs_id'],energy_receipt_sha256=energy['receipt_sha256'],near_steps_sha256=identity(energy['component']['steps']),
            weather_inputs_id=weather.to_dict()['inputs_id'],weather_evidence_id=weather_evidence['evidence_id'],backbone=reference,
            backbone_input_retention=body['input_retention'],physics_key=key,backbone_reused=reused,assessed_at=c['now'].isoformat()),
        output=dict(origin=c['origin'].isoformat(),start=c['start'].isoformat(),end=c['end'].isoformat(),intervals=rows,
            computed_at=clock_now().isoformat(),model_id=energy['component']['calibration_model_sha256'],
            calibration_sha256=energy['component']['calibration_sha256'],aggregation='exact_native_energy_by_utc_hour/v1',physical_calibration_qualified=False))
    result['receipt_sha256']=identity(result)
    validate(result,frozen=frozen,weather=weather,energy=energy,store=shared_store,weather_evidence_id=weather_evidence['evidence_id'])
    owner.verify();guard();return result


def validate(receipt,*,frozen,weather,energy,store,weather_evidence_id):
    if (not isinstance(receipt,dict) or set(receipt)!=FIELDS or receipt['schema']!=SCHEMA or receipt['automatic_actuation'] is not False or
            len(canonical(receipt))>MAX_ORIGINAL or receipt['receipt_sha256']!=identity({k:v for k,v in receipt.items() if k!='receipt_sha256'})):
        raise ValueError('closed identified independent extended PV result required')
    i=receipt['inputs'];o=receipt['output']
    if set(i)!=INPUTS or set(o)!=OUTPUT or type(i['backbone_reused']) is not bool:raise ValueError('closed independent extended PV dependencies required')
    c=context(frozen,weather,assessed_at=i['assessed_at']);record=read_record(i['backbone']);record_inputs(record,store=store);b=record['backbone']
    near=energy['component'];s=b['descriptor']['selection']
    if (energy['receipt_sha256']!=identity({k:v for k,v in energy.items() if k!='receipt_sha256'}) or
            i['inputs_id']!=frozen.to_dict()['inputs_id'] or i['weather_inputs_id']!=weather.to_dict()['inputs_id'] or
            i['weather_evidence_id']!=weather_evidence_id or
            i['backbone_input_retention']!=record['input_retention'] or
            i['energy_receipt_sha256']!=energy['receipt_sha256'] or i['near_steps_sha256']!=identity(near['steps']) or
            o['origin']!=c['origin'].isoformat() or o['start']!=near['steps'][-1]['end'] or o['start']!=c['start'].isoformat() or
            o['end']!=c['end'].isoformat() or i['physics_key']!=b['key'] or
            s['profile_sha256']!=sha256(frozen.to_dict()['component_selection']['profile_raw'].encode()).hexdigest() or
            s['model_id']!=o['model_id'] or o['model_id']!=near['calibration_model_sha256'] or
            s['calibration_sha256']!=o['calibration_sha256'] or o['calibration_sha256']!=near['calibration_sha256'] or
            not c['origin']<=c['now']<=clock(o['computed_at'])<=c['origin']+timedelta(seconds=85) or
            clock(b['computed_at'])>clock(o['computed_at']) or clock(b['native_forecast']['origin'])>c['origin'] or
            i['backbone_reused'] and clock(b['available_at'])>c['now'] or
            o['aggregation']!='exact_native_energy_by_utc_hour/v1' or o['physical_calibration_qualified'] is not False or
            kernels.descriptor(s,c['forecast'],c['positions'],c['native_runtime'],b['descriptor']['start'],b['descriptor']['end'])!=b['descriptor']):
        raise ValueError('original common extended PV parents or clocks differ')
    rows=legacy.hourly_suffix(kernels.slice_steps(b,o['start'],o['end']),start=o['start'],end=o['end'])
    if canonical(rows)!=canonical(o['intervals']) or len(near['steps'])+len(rows)>576:
        raise ValueError('literal native extended PV suffix differs')
    return receipt


def replay(receipt,*,frozen,weather,energy,store,weather_evidence_id,guard=lambda:None):
    from weather_learning.production_pv_runtime import ComponentOwner
    validate(receipt,frozen=frozen,weather=weather,energy=energy,store=store,weather_evidence_id=weather_evidence_id)
    record=read_record(receipt['inputs']['backbone']);old,old_weather=record_inputs(record,store=store);b=record['backbone'];d=b['descriptor']
    owner=ComponentOwner.for_replay(old,clock=lambda:clock(b['computed_at']),guard=guard)
    if kernels._selection(owner)!=d['selection']:raise ValueError('original independent PV numerical environment required')
    actual=legacy._project(owner,forecast=b['native_forecast'],positions=old.positions(old_weather,extended=True),
        start=clock(d['start']),end=clock(d['end']))
    if canonical(actual)!=canonical(b['window']):raise ValueError('original independent extended PV numerical replay differs')
    guard();return receipt
