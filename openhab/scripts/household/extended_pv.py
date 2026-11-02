"""Extended PV on the selected issue/owner, with external original custody.

No source acquisition, geometry calculation, fitting, storage extension or
publication timer. Near-term native intervals remain literal; only the suffix
is reduced to exact UTC-hour energy sums for the bounded public product.
"""
from datetime import datetime, time, timedelta, timezone
from hashlib import sha256
from math import ceil, fsum, isfinite
from pathlib import Path
from zoneinfo import ZoneInfo
from .codec import canonical, identity, loads
from .control_contracts import instant

SCHEMA = 'earthship-selected-extended-pv-receipt/v1'
SUFFIX = '.extended-pv-v1.json'
MAX_BYTES = 8 * 1024**2
FIELDS = set('schema receipt_sha256 issued inputs output native_forecast automatic_actuation'.split())


def hourly_suffix(steps, *, start, end):
    """Aggregate without changing energy or interpolating native bins."""
    start, end = instant(start), instant(end)
    cursor = start; group = []; result = []; group_start = start
    boundary = min(end, start.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1))
    for row in steps:
        left, right = instant(row['start']), instant(row['end'])
        value = row['potential_pv_kwh']
        if (left != cursor or not left < right <= boundary or type(value) not in (int, float)
                or not isfinite(value) or value < 0):
            raise ValueError('complete native suffix and exact hour boundaries required')
        group.append(value); cursor = right
        if right == boundary:
            result.append(dict(start=group_start.isoformat(), end=right.isoformat(), value=fsum(group)))
            group = []; group_start = right; boundary = min(end, right + timedelta(hours=1))
    if cursor != end or group or not result:
        raise ValueError('complete extended suffix required')
    return result


def _forecast(snapshot, original, end):
    from weather_learning.native_forecast import make_native_component_forecast
    from weather_learning.config import Site
    return make_native_component_forecast(snapshot,
        origin=instant(original['origin']), available_by=instant(original['available_by']),
        horizon_hours=ceil((end-instant(original['origin'])).total_seconds()/3600), site=Site(**original['site']))


def _selected_source(component, selection, snapshot):
    from weather_learning.selected_publication import load_selected_publication_forecast, _FrozenArchive
    original=component['native_forecast'];provider=selection['provider']
    snapshot_pin=snapshot.get('snapshot_sha256',identity(snapshot))
    if (set(selection)!=set('weather_id evidence_id provider near_snapshot_sha256 extended_snapshot_sha256 plan_receipt_sha256'.split())
            or selection['near_snapshot_sha256']!=original['snapshot_sha256']
            or selection['extended_snapshot_sha256']!=snapshot_pin
            or selection['plan_receipt_sha256']!=component['inputs']['plan_receipt_sha256']
            or provider.get('extended_status')!='AVAILABLE'
            or provider['source']['snapshot_sha256']!=snapshot_pin
            or provider['near_term']['source']['snapshot_sha256']!=original['snapshot_sha256']):
        raise ValueError('same centrally selected extended weather segment required')
    rebuilt=load_selected_publication_forecast(_FrozenArchive(snapshot,instant(original['available_by'])),native_forecast=original)
    if canonical(rebuilt.to_dict())!=canonical(provider):
        raise ValueError('original composite weather selection differs')
    return snapshot


def prepare(component, *, component_path, owner, calendar, weather_evidence, weather_view, now):
    from .weather_originals import validate_weather_original
    validate_weather_original(weather_evidence,weather_view)
    provider=weather_evidence['provider'];pin=provider['source']['snapshot_sha256']
    snapshot=weather_evidence['production']['source_originals'][pin]
    selection=dict(weather_id=weather_evidence['weather_id'],evidence_id=weather_evidence['evidence_id'],
        provider=provider,near_snapshot_sha256=weather_evidence['native_forecast']['snapshot_sha256'],
        extended_snapshot_sha256=pin,plan_receipt_sha256=weather_evidence['plan_receipt_sha256'])
    return _prepare(component,component_path=component_path,owner=owner,calendar=calendar,
        selection=selection,snapshot=snapshot,now=now)


def _calendar_positions(source, *, forecast, expected_native_runtime=None, read_original=None):
    """Reopen pinned old originals; current selection is irrelevant to replay."""
    from household_observation import _private_file
    from site_daylight import validate_calendar, MAX_BYTES as CALENDAR_BYTES
    if (source.get('schema') != 'earthship-selected-native-calendar-input/v1'
            or source.get('source_id') != identity({k:v for k,v in source.items() if k!='source_id'})
            or source.get('automatic_actuation') is not False):
        raise ValueError('original selected calendar source required')
    packets = source['packets']
    if not isinstance(packets, list) or not 1 <= len(packets) <= 10:
        raise ValueError('bounded calendar originals required')
    positions = []; dates = []; runtime = expected_native_runtime
    for ref in packets:
        path = Path(ref['path'])
        if not path.is_absolute() or '..' in path.parts or read_original is None and path.resolve()!=path:
            raise ValueError('resolved calendar original required')
        raw = _private_file(path, CALENDAR_BYTES)[0] if read_original is None else read_original(path,CALENDAR_BYTES)
        value = loads(raw)
        if sha256(raw).hexdigest()!=ref['original_file_sha256']:
            raise ValueError('literal calendar original differs')
        series = validate_calendar(value, day=ref['day'], artifact_sha256=source['artifact_sha256'],
            runtime_sha256=source['runtime_sha256'], producer_sources=source['producer_sources'],
            now=instant(forecast['available_by']), expected_site={**{k:forecast['site'][k] for k in ('latitude','longitude')}, 'altitude_m':None},
            expected_native_runtime=runtime)
        descriptor = series.descriptor(); packet = series.to_dict()
        runtime = packet['native_runtime']
        if (ref['preparation_sha256']!=value['preparation_sha256'] or ref['geometry_sha256']!=series.sha256
                or ref['geometry_bytes_sha256']!=value['geometry_bytes_sha256']
                or ref['available_at']!=descriptor['available_at']
                or ref['requested_at']!=packet['request']['requested_at'] or ref['prepared_at']!=value['prepared_at']):
            raise ValueError('original calendar clocks or identities differ')
        positions.extend(r for c in packet['caches'] for r in c['positions']); dates.append(ref['day'])
    if dates!=sorted(set(dates)) or any(instant(a['at'])>=instant(b['at']) for a,b in zip(positions,positions[1:])):
        raise ValueError('ordered unique calendar coverage required')
    return positions


def _project(owner, *, forecast, positions, start, end):
    from .forecast_graph import evaluate_forecast_products
    selected = dict(extended_forcing=forecast, extended_positions=positions,
        extended_window=dict(start=start.isoformat(), end=end.isoformat()),
        extended_selection=identity(dict(profile=owner.profile, calibration=owner.body)))
    def project(d):
        return owner.project(forecast=d['extended_forcing'], positions=d['extended_positions'],
            start=instant(d['extended_window']['start']), end=instant(d['extended_window']['end']))
    result = evaluate_forecast_products(selected_inputs=selected, initial_state={},
        scenarios=[dict(scenario_id='baseline',inputs={})], configuration={},
        models={'extended_pv':dict(model_id='selected_component_extended_pv/v1',runtime_id=owner.profile['runtime_sha256'],
            dependencies=list(selected), evaluate=project)}, cache=owner.numerical_cache, guard=owner.verify)['baseline']['extended_pv']
    if result['status']!='available':raise ValueError('selected extended PV graph unavailable')
    return result['value']


def prepare_context(component, *, owner, calendar, selection, snapshot, now):
    """Prepare one original suffix from the near-term receipt's exact raw packet."""
    from component_household_receipt import validate as validate_component, file_reference
    validate_component(component);owner.verify();now=instant(now)
    original=component['native_forecast'];out=component['output'];origin=instant(out['issued_at'])
    if (out['calibration_sha256']!=owner.body['calibration_sha256']
            or out['calibration_model_sha256']!=owner.body['model']['model_sha256']
            or component['runtime_manifest']!=__import__('weather_learning.production_pv_runtime',fromlist=['runtime_manifest']).runtime_manifest()
            or not origin<=now<=origin+timedelta(seconds=85)):
        raise ValueError('same current selected PV owner required')
    start=instant(out['steps'][-1]['end'])
    if start!=origin+timedelta(hours=24):raise ValueError('literal complete near-term PV prefix required')
    # Match the original near-term astronomy engine as well as model/site.
    # Reopening retained parent bytes does not acquire or recalculate geometry.
    from component_household_receipt import read_reference
    from .weather_context import _decode_original,_context_limit
    plan=read_reference(component['inputs']['context']['original_references']['plan'],limit=2*1024**2)
    document=plan['inputs']['snapshot']
    weather=plan['inputs']['source_contexts'][document['snapshot_id']]['weather_inputs']
    if (weather['weather_sha256']!=document['weather_context_sha256']
            or identity({k:v for k,v in weather.items() if k!='weather_sha256'})!=weather['weather_sha256']):
        raise ValueError('original numerical weather parent differs')
    capture=_decode_original(weather['original_capture'],maximum=_context_limit(weather))
    if capture['inputs']['forecast']['snapshot_sha256']!=original['snapshot_sha256']:
        raise ValueError('original native geometry parent differs')
    source=calendar['source'];positions=_calendar_positions(source,forecast=original,expected_native_runtime=capture['geometry']['native_runtime'])
    # Intersect complete source hours before derivation; never select a newer
    # archive packet to fill a missing extension or backdate calendar custody.
    from weather_learning.native_forecast import _snapshot,_decode
    from weather_learning.native_solar_forecast import REQUIRED
    snapshot=_selected_source(component,selection,snapshot)
    times=None
    for variable in REQUIRED:
        supported={instant(p['valid_at']) for p in snapshot['points'] if p['variable']==variable and p['statistic']=='mean' and p['value'] is not None}
        times=supported if times is None else times & supported
    last=origin.replace(minute=0,second=0,microsecond=0)
    if last not in times:raise ValueError('original source hour unavailable')
    while last+timedelta(hours=1) in times:last+=timedelta(hours=1)
    zone=ZoneInfo(original['site']['timezone']);ends=[]
    for ref in source['packets']:
        day=datetime.fromisoformat(ref['day']).date()
        end=datetime.combine(day+timedelta(days=1),time.min,zone).astimezone(timezone.utc)
        if start<end<=last and end<=origin+timedelta(hours=336):ends.append(end)
    if not ends:raise ValueError('complete extended local day unavailable')
    end=max(ends);forecast=_forecast(snapshot,original,end)
    return dict(now=now,source=source,forecast=forecast,positions=positions,origin=origin,start=start,end=end,
        native_runtime=capture['geometry']['native_runtime'])


def _prepare(component, *, component_path, owner, calendar, selection, snapshot, now):
    from component_household_receipt import file_reference
    context=prepare_context(component,owner=owner,calendar=calendar,selection=selection,snapshot=snapshot,now=now)
    now,source,forecast,positions,origin,start,end=(context[k] for k in ('now','source','forecast','positions','origin','start','end'))
    out=component['output'];original=component['native_forecast']
    window=_project(owner,forecast=forecast,positions=positions,start=start,end=end)
    suffix=hourly_suffix(window['projection']['steps'],start=start.isoformat(),end=end.isoformat())
    if len(out['steps'])+len(suffix)>576:raise ValueError('extended public PV grid exhausted')
    reference=file_reference(component_path,limit=2*1024**2)
    if reference['document_sha256']!=identity(component):raise ValueError('literal near-term component original differs')
    receipt=dict(schema=SCHEMA,issued=False,inputs=dict(component=reference,calendar_source=source,
        near_term_receipt_sha256=component['receipt_sha256'],near_term_steps_sha256=identity(out['steps']),
        native_snapshot_sha256=original['snapshot_sha256'],weather_selection=selection,available_by=original['available_by'],
        assessed_at=now.isoformat(),owner_profile_sha256=sha256(owner.raw).hexdigest(),
        runtime_sha256=owner.profile['runtime_sha256']),native_forecast=forecast,
        output=dict(origin=origin.isoformat(),start=start.isoformat(),end=end.isoformat(),
            calibration_sha256=out['calibration_sha256'],model_id=out['calibration_model_sha256'],
            forecast_sha256=forecast['forecast_sha256'],component_window=window,intervals=suffix,
            aggregation='exact_native_energy_by_utc_hour/v1',physical_calibration_qualified=False),automatic_actuation=False)
    receipt['receipt_sha256']=identity(receipt)
    validate(receipt,component=component,now=now.isoformat());owner.verify();return loads(canonical(receipt))


def validate(receipt, *, component, now):
    if (not isinstance(receipt,dict) or set(receipt)!=FIELDS or receipt['schema']!=SCHEMA
            or receipt['issued'] is not False or receipt['automatic_actuation'] is not False
            or receipt['receipt_sha256']!=identity({k:v for k,v in receipt.items() if k!='receipt_sha256'})
            or len(canonical(receipt))>MAX_BYTES):raise ValueError('closed original extended PV receipt required')
    i=receipt['inputs'];o=receipt['output'];near=component['output'];f=component['native_forecast']
    if (set(i)!=set('component calendar_source near_term_receipt_sha256 near_term_steps_sha256 native_snapshot_sha256 weather_selection available_by assessed_at owner_profile_sha256 runtime_sha256'.split())
            or set(o)!=set('origin start end calibration_sha256 model_id forecast_sha256 component_window intervals aggregation physical_calibration_qualified'.split())):
        raise ValueError('closed extended PV dependencies required')
    if (i['near_term_receipt_sha256']!=component['receipt_sha256'] or i['component']['document_sha256']!=identity(component)
            or i['near_term_steps_sha256']!=identity(near['steps']) or i['native_snapshot_sha256']!=f['snapshot_sha256']
            or i['available_by']!=f['available_by'] or o['origin']!=near['issued_at']
            or i['runtime_sha256']!=identity(component['runtime_manifest'])
            or i['owner_profile_sha256']!=component['inputs']['owner_profile']['bytes_sha256']
            or i['calendar_source']['selection']!={k:component['inputs']['context']['producer'][k] for k in ('stage','deployment_sha256')}
            or o['model_id']!=near['calibration_model_sha256'] or o['calibration_sha256']!=near['calibration_sha256']
            or o['aggregation']!='exact_native_energy_by_utc_hour/v1' or o['physical_calibration_qualified'] is not False
            or instant(o['start'])!=instant(near['steps'][-1]['end'])
            or not instant(o['origin'])<=instant(i['assessed_at'])<=instant(now)<instant(o['origin'])+timedelta(minutes=15)):
        raise ValueError('same original selected extended PV context required')
    if (instant(o['start'])!=instant(o['origin'])+timedelta(hours=24)
            or not instant(o['start'])<instant(o['end'])<=instant(o['origin'])+timedelta(hours=336)
            or instant(o['end']).astimezone(ZoneInfo(f['site']['timezone'])).time()!=time.min
            or o['component_window']['calibration_sha256']!=o['calibration_sha256']
            or o['component_window']['projection']['forecast_sha256']!=o['forecast_sha256']
            or instant(o['component_window']['projection']['origin'])!=instant(o['start'])
            or instant(o['component_window']['projection']['through'])!=instant(o['end'])):
        raise ValueError('exact same-owner extended coverage required')
    from weather_learning.native_forecast import validate_native_forecast
    forcing=validate_native_forecast(receipt['native_forecast'])
    if (forcing['origin']!=f['origin'] or forcing['available_by']!=f['available_by']
            or forcing['snapshot_sha256']!=i['weather_selection']['extended_snapshot_sha256']
            or forcing['forecast_sha256']!=o['forecast_sha256']
            or forcing['site']!=f['site']):raise ValueError('original selected extended forcing differs')
    expected=hourly_suffix(o['component_window']['projection']['steps'],start=o['start'],end=o['end'])
    if canonical(expected)!=canonical(o['intervals']) or len(near['steps'])+len(expected)>576:
        raise ValueError('extended energy aggregation differs')
    return receipt


def replay(receipt, *, owner):
    """Independent numerical replay uses old literal references and frozen time."""
    from component_household_receipt import read_reference
    component=read_reference(receipt['inputs']['component'],limit=2*1024**2)
    source=receipt['inputs']['calendar_source']
    from weather_learning.native_forecast import _snapshot,_decode
    rebuilt=_prepare(component,component_path=receipt['inputs']['component']['path'],owner=owner,
        calendar={'source':source},selection=receipt['inputs']['weather_selection'],
        snapshot=_snapshot(_decode(receipt['native_forecast']['source_original'])),now=receipt['inputs']['assessed_at'])
    if canonical(rebuilt)!=canonical(receipt):raise ValueError('original extended PV replay differs')
    return receipt


def verify_originals(receipt):
    """Cheap final byte checks for the existing publication guard."""
    from household_observation import _private_file
    from site_daylight import MAX_BYTES as CALENDAR_BYTES
    component=receipt['inputs']['component'];packets=receipt['inputs']['calendar_source']['packets']
    if not isinstance(packets,list) or not 1<=len(packets)<=10:raise ValueError('bounded original calendar references required')
    for ref,limit,key in [(component,2*1024**2,'bytes_sha256'),*((r,CALENDAR_BYTES,'original_file_sha256') for r in packets)]:
        path=Path(ref['path'])
        if not path.is_absolute() or path.resolve()!=path:raise ValueError('resolved original extended PV input required')
        if sha256(_private_file(path,limit)[0]).hexdigest()!=ref[key]:raise ValueError('original extended PV input changed before publication')
    return True
