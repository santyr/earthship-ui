"""Versioned matched outcomes for published independent energy forecasts.

Reuse qualified AC/BMS outcome accounting and original retained predictions.
No forecast inference, source query, legacy plan or action qualification.
"""
from pathlib import Path
from hashlib import sha256
from .codec import canonical,loads,identity
from .state_fields import clock,DIGEST
from .shared_energy_origin import read_shared_energy_origin,POPULATION
from household.battery_outcomes import HORIZONS
from household_calibrated_outcomes import _score_rows,FLAGS

SCHEMA='earthship-shared-independent-energy-outcome/v1'
MAX_BYTES=5*1024**2
FIELDS={'schema','inputs','runtime_manifest','output','receipt_sha256'}


def runtime_manifest():
    root=Path(__file__).resolve().parents[1]
    names=('household/shared_energy_outcomes.py','household/shared_energy_origin.py','household/state_confirmation.py',
        'household/shared_energy_schedule.py','household/shared_energy_performance.py','household_calibrated_score.py',
        'household/codec.py','household/state_fields.py','household/state_contracts.py','household/forecast_contracts.py',
        'household/forecast_views.py','household/forecast_originals.py','household/weather_originals.py',
        'household/state_publication.py','household/state_storage.py','household/control_contracts.py','household/evidence.py',
        'household_calibrated_outcomes.py','household_ac_load_window.py','household_ac_load_model.py',
        'household/battery_outcomes.py')
    result={'openhab/scripts/'+n:sha256((root/n).read_bytes()).hexdigest() for n in names}
    import earthship_energy.power_evidence as companion
    for name in ('power_evidence.py','power_intervals.py','bms_evidence.py','ac_evidence.py'):
        result['companion/'+name]=sha256((Path(companion.__file__).parent/name).read_bytes()).hexdigest()
    return result


def seal_shared_outcomes(*,store,state_id,hour_sources,endpoint_sources,assessed_at,guard):
    assessed=clock(assessed_at.isoformat());guard()
    for sources in (hour_sources,endpoint_sources):
        if not isinstance(sources,dict) or not set(sources)<={str(h) for h in HORIZONS}:raise ValueError('closed shared outcome source map required')
    source=read_shared_energy_origin(store,state_id,guard=guard)
    if assessed<clock(source['publication_confirmed_at']):raise ValueError('assessment precedes actual original publication')
    hours=loads(canonical(hour_sources));endpoints=loads(canonical(endpoint_sources));origin=source['origin']
    rows=_score_rows(origin,hour_sources=hours,endpoint_sources=endpoints,assessed=assessed)
    guard()
    value=dict(schema=SCHEMA,inputs=dict(forecast_origin=source,assessed_at=assessed.isoformat(),
        hour_sources=hours,endpoint_sources=endpoints),runtime_manifest=runtime_manifest(),
        output=dict(issued_at=origin['issued_at'],cohort_id=origin['cohort_id'],
            forecast_population=POPULATION,by_horizon=rows,
            load_evaluation='hour_ending_at_lead_time_over_qualified_covered_intervals',
            pv_energy_accuracy='unavailable_unmatched_meter_scope',**FLAGS))
    value['receipt_sha256']=identity(value)
    return validate_shared_score(loads(canonical(value)))


def validate_shared_score(value):
    try:return _validate_shared_score(value)
    except (KeyError,TypeError,AttributeError,IndexError) as error:
        raise ValueError('malformed original shared outcome receipt') from error


def _validate_shared_score(value):
    if (not isinstance(value,dict) or set(value)!=FIELDS or value['schema']!=SCHEMA or
            len(canonical(value))>MAX_BYTES or value['receipt_sha256']!=identity({k:v for k,v in value.items() if k!='receipt_sha256'})):
        raise ValueError('closed unchanged shared outcome receipt required')
    inputs=value['inputs'];out=value['output'];source=inputs.get('forecast_origin',{})
    if (set(inputs)!={'forecast_origin','assessed_at','hour_sources','endpoint_sources'} or
            source.get('schema')!='earthship-confirmed-shared-energy-origin/v1' or
            source.get('origin_id')!=identity({k:v for k,v in source.items() if k!='origin_id'}) or
            source.get('forecast_population')!=POPULATION or source.get('automatic_actuation') is not False or source.get('physical_calibration_qualified') is not False):
        raise ValueError('original published shared score origin required')
    runtime=value['runtime_manifest']
    if (not isinstance(runtime,dict) or not 1<=len(runtime)<=128 or any(not isinstance(k,str) or not isinstance(v,str) or not DIGEST.fullmatch(v) for k,v in runtime.items())):
        raise ValueError('bounded original shared scoring runtime required')
    for key in ('state_id','snapshot_id','input_snapshot_id','bundle_id','preparation_id','publication_confirmation_id','origin_id'):
        if not isinstance(source[key],str) or not DIGEST.fullmatch(source[key]):raise ValueError('fixed original shared score identities required')
    origin=source['origin'];assessed=clock(inputs['assessed_at'])
    if (origin['cohort_id']!=identity(origin['cohort']) or origin['cohort'].get('forecast_population')!=POPULATION or
            origin['cohort'].get('load_power_unit')!='W' or origin['cohort'].get('load_energy_unit')!='kWh' or
            assessed<clock(source['publication_confirmed_at']) or any(out[k] is not False for k in FLAGS) or
            set(out)!={'issued_at','cohort_id','forecast_population','by_horizon','load_evaluation','pv_energy_accuracy',*FLAGS} or
            out['issued_at']!=origin['issued_at'] or out['cohort_id']!=origin['cohort_id'] or out['forecast_population']!=POPULATION or
            out['load_evaluation']!='hour_ending_at_lead_time_over_qualified_covered_intervals' or
            out['pv_energy_accuracy']!='unavailable_unmatched_meter_scope'):
        raise ValueError('matched observational shared outcome scope required')
    for sources in (inputs['hour_sources'],inputs['endpoint_sources']):
        if not isinstance(sources,dict) or not set(sources)<={str(h) for h in HORIZONS}:raise ValueError('closed shared outcome source map required')
    expected=_score_rows(origin,hour_sources=inputs['hour_sources'],endpoint_sources=inputs['endpoint_sources'],assessed=assessed)
    if canonical(expected)!=canonical(out['by_horizon']):raise ValueError('original shared outcome arithmetic differs')
    return value


def replay_shared_outcomes(value,*,store,guard):
    validate_shared_score(value)
    if value['runtime_manifest']!=runtime_manifest():raise ValueError('original shared scoring runtime required')
    inputs=value['inputs'];source=inputs['forecast_origin']
    expected=seal_shared_outcomes(store=store,state_id=source['state_id'],hour_sources=inputs['hour_sources'],
        endpoint_sources=inputs['endpoint_sources'],assessed_at=clock(inputs['assessed_at']),guard=guard)
    if canonical(expected)!=canonical(value):raise ValueError('original shared publication/outcome replay differs')
    return expected
