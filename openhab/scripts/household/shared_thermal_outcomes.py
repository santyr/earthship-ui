"""Source-backed errors for actual confirmed shared thermal predictions.

Reuse the native endpoint and same-local-clock comparator rules. No query,
forecast computation, legacy delivery conversion or model promotion occurs here.
"""
from datetime import timedelta
from pathlib import Path
from hashlib import sha256
from .codec import canonical,loads,identity
from .state_fields import clock
from .shared_thermal_origin import read_shared_thermal_origin,POPULATION,HORIZONS

SCHEMA='earthship-shared-independent-thermal-outcome/v1'
MAX_BYTES=2*1024**2


def runtime_manifest():
    root=Path(__file__).resolve().parents[1]
    names=('household/shared_thermal_outcomes.py','household/shared_thermal_origin.py',
        'household/state_confirmation.py','household/forecast_originals.py','household/weather_originals.py',
        'household/codec.py','household/state_fields.py','household/forecast_views.py',
        'native_thermal_score.py','thermal_model/recent_cycles.py','thermal_model/temperature_history.py',
        'thermal_model/runtime_bundle.py','thermal_model/forcing_capture.py','thermal_model/origin_capture.py',
        'weather_temperature_sources.py','weather_temperature_source_segments.py',
        'weather_temperature_history.py','weather_temperature_evidence.py')
    return {'openhab/scripts/'+name:sha256((root/name).read_bytes()).hexdigest() for name in names}


def _queries(paths,guard):
    from thermal_model.runtime_bundle import _owned_bytes
    from weather_temperature_sources import MAX_CONTAINER_BYTES
    if not isinstance(paths,list) or not 1<=len(paths)<=64 or len(set(paths))!=len(paths):
        raise ValueError('bounded distinct original thermal queries required')
    rows=[];size=0
    for name in paths:
        guard();path=Path(name)
        if not path.is_absolute() or path.resolve()!=path:raise ValueError('resolved original thermal query required')
        raw=_owned_bytes(path,MAX_CONTAINER_BYTES);size+=len(raw)
        if size>64*1024**2:raise ValueError('bounded aggregate thermal query bytes required')
        rows.append(dict(path=str(path),sha256=sha256(raw).hexdigest()))
    return rows


def seal_shared_thermal_outcome(*,store,state_id,horizon_hours,outcome,recent_cycle_grid,source_paths,assessed_at,guard):
    from native_thermal_score import _query_binding
    from thermal_model.recent_cycles import compare_v2
    # Freeze all caller data before a guard callback can change it.
    packet=loads(canonical(dict(horizon_hours=horizon_hours,outcome=outcome,recent_cycle_grid=recent_cycle_grid)))
    paths=list(source_paths);assessed=clock(assessed_at.isoformat());runtime=runtime_manifest()
    if type(horizon_hours) is not int or horizon_hours not in HORIZONS:raise ValueError('supported shared thermal horizon required')
    origin=read_shared_thermal_origin(store,state_id,guard=guard);issue=clock(origin['origin']['issued_at'])
    target=issue+timedelta(hours=horizon_hours);cohort=origin['origin']['cohort'];epoch=cohort['air_sensor_epoch']
    if assessed<target+timedelta(minutes=5):raise ValueError('mature shared thermal outcome required')
    refs=_queries(paths,guard)
    binding=_query_binding(packet,paths,issue=issue,epoch=epoch,assessed=assessed,check_budget=guard)
    grid={clock(at):receipt for at,receipt in packet['recent_cycle_grid']}
    def historical(targets,at):
        guard()
        if at!=issue or any(t not in grid for t in targets):raise ValueError('complete original thermal comparator grid required')
        return [(t,None if grid[t] is None else {k:clock(v) if k in ('receivedAt','storedAt','validUntil') else v for k,v in grid[t].items()}) for t in targets]
    selected=origin['origin']['by_horizon'][str(horizon_hours)]
    recent=compare_v2(issue=issue,target=target,current_f=selected['predictions_f']['persistence'],grid_reader=historical,sensor_epoch=epoch)
    predictions={**selected['predictions_f'],'recent_cycle':recent['prediction_f']}
    actual=float(packet['outcome']['temperatureF'])
    output=dict(forecast_population=POPULATION,cohort_id=origin['origin']['cohort_id'],horizon_hours=horizon_hours,
        target_at=target.isoformat(),actual_air_f=actual,predictions_f=predictions,
        errors_f={k:None if v is None else v-actual for k,v in predictions.items()},recent_cycle=recent,
        physical_calibration_qualified=False,causal_benefit_qualified=False,automatic_actuation=False)
    guard()
    if _queries(paths,guard)!=refs or runtime_manifest()!=runtime:raise ValueError('original thermal score sources changed')
    value=dict(schema=SCHEMA,inputs=dict(forecast_origin=origin,assessed_at=assessed.isoformat(),
        **packet,query_sources=refs),query_binding=binding,runtime_manifest=runtime,output=output)
    value['receipt_sha256']=identity(value)
    if len(canonical(value))>MAX_BYTES:raise ValueError('bounded shared thermal outcome required')
    return loads(canonical(value))


def replay_shared_thermal_outcome(value,*,store,guard):
    value=loads(canonical(value))
    if (set(value)!={'schema','inputs','query_binding','runtime_manifest','output','receipt_sha256'} or
            value['schema']!=SCHEMA or len(canonical(value))>MAX_BYTES or
            value['receipt_sha256']!=identity({k:v for k,v in value.items() if k!='receipt_sha256'}) or
            value['runtime_manifest']!=runtime_manifest()):raise ValueError('original shared thermal score/runtime required')
    i=value['inputs']
    if set(i)!={'forecast_origin','assessed_at','horizon_hours','outcome','recent_cycle_grid','query_sources'}:
        raise ValueError('closed original shared thermal outcome inputs required')
    expected=seal_shared_thermal_outcome(store=store,state_id=i['forecast_origin']['state_id'],horizon_hours=i['horizon_hours'],
        outcome=i['outcome'],recent_cycle_grid=i['recent_cycle_grid'],source_paths=[r['path'] for r in i['query_sources']],
        assessed_at=clock(i['assessed_at']),guard=guard)
    if expected!=value:raise ValueError('original shared thermal outcome replay differs')
    return expected
