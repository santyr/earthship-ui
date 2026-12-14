"""Observation-only metrics for the separately sampled shared thermal cohort.

Recheck retained arithmetic and comparator receipts without querying sources or
executing a forecast. Exact raw-query replay remains a separate verification.
"""
from datetime import timedelta
from math import fsum
from zoneinfo import ZoneInfo
from .codec import canonical,identity
from .state_fields import clock,DIGEST
from .shared_thermal_origin import POPULATION,HORIZONS
from .shared_thermal_outcomes import SCHEMA as SCORE_SCHEMA,MAX_BYTES

SCHEMA='earthship-shared-thermal-performance/v1'
POLICY='first_confirmed_independent_origin_per_utc_hour/v1'
MODELS=('model','persistence','recent_cycle')
MAX_REPORT=32768


MODEL_TIMING_SCHEMA='earthship-thermal-fit-times/v1'


def _matches_timing(value, artifact, as_of):
    """Optional display evidence never grants selection, confidence or freshness."""
    fields = {'schema', 'artifact_sha256', 'receipt_sha256', 'training_end', 'created_at', 'verified_at'}
    if (not isinstance(value, dict) or set(value) != fields or value['schema'] != MODEL_TIMING_SCHEMA
            or value['artifact_sha256'] != artifact
            or not all(isinstance(value[k], str) and DIGEST.fullmatch(value[k])
                       for k in ('artifact_sha256', 'receipt_sha256'))):
        return False
    try:
        return clock(value['training_end']) <= clock(value['created_at']) <= clock(value['verified_at']) <= as_of
    except (ValueError, OverflowError):
        return False


def selected_model_timing(settings, *, assessed_at):
    """Project clocks from the exact receipt and fit already pinned by the serving owner.

    This is a read of two bounded local files. It cannot validate a fit for
    serving. Missing or incompatible display evidence leaves scoring intact.
    """
    from hashlib import sha256
    import native_thermal_artifact as artifacts
    import native_model_serving_receipt as serving
    try:
        raw, receipt = artifacts._read(settings['model_receipt_path'], serving.MAX_BYTES)
        if (sha256(raw).hexdigest() != settings['model_receipt_sha256']
                or set(receipt) != serving.FIELDS or receipt['schema'] != serving.SCHEMA
                or receipt['release_authorized'] is not False
                or artifacts.digest(receipt, 'receipt_sha256') != receipt['receipt_sha256']
                or any(receipt[k] != settings[k] for k in ('artifact_sha256','runtime_sha256','candidate_path'))):
            return None
        raw, candidate = artifacts._read(settings['candidate_path'], serving.MAX_BYTES)
        if (sha256(raw).hexdigest() != receipt['candidate_file_sha256']
                or set(candidate) != artifacts.FIELDS or candidate['schema'] not in artifacts.SCHEMAS
                or artifacts.digest(candidate, 'artifact_sha256') != settings['artifact_sha256']
                or candidate['artifact_sha256'] != settings['artifact_sha256']
                or candidate['runtime_sha256'] != settings['runtime_sha256']
                or artifacts.digest(candidate['fit']) != receipt['fit_sha256']):
            return None
        value = dict(schema=MODEL_TIMING_SCHEMA, artifact_sha256=settings['artifact_sha256'],
                     receipt_sha256=settings['model_receipt_sha256'], training_end=candidate['fit']['training_end'],
                     created_at=candidate['created_at'], verified_at=receipt['verified_at'])
        return value if _matches_timing(value, settings['artifact_sha256'], assessed_at) else None
    except (OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError):
        return None


def validate_score(value):
    try:return _validate_score(value)
    except (KeyError,TypeError,AttributeError,IndexError) as error:
        raise ValueError('malformed retained shared thermal score') from error


def _validate_score(value):
    from thermal_model.recent_cycles import compare_v2,temperature
    from thermal_model.temperature_history import _validate_sensor_receipt
    if (not isinstance(value,dict) or set(value)!={'schema','inputs','query_binding','runtime_manifest','output','receipt_sha256'} or
            value['schema']!=SCORE_SCHEMA or len(canonical(value))>MAX_BYTES or
            value['receipt_sha256']!=identity({k:v for k,v in value.items() if k!='receipt_sha256'})):
        raise ValueError('closed original shared thermal score required')
    packet=value['inputs'];source=packet['forecast_origin']
    if (set(packet)!={'forecast_origin','assessed_at','horizon_hours','outcome','recent_cycle_grid','query_sources'} or
            source['schema']!='earthship-confirmed-shared-thermal-origin/v1' or source['forecast_population']!=POPULATION or
            source['origin_id']!=identity({k:v for k,v in source.items() if k!='origin_id'}) or
            any(source[k] is not False for k in ('automatic_actuation','physical_calibration_qualified','causal_benefit_qualified'))):
        raise ValueError('original observational shared thermal origin required')
    runtime=value['runtime_manifest']
    if not isinstance(runtime,dict) or not 1<=len(runtime)<=128 or any(not isinstance(k,str) or not isinstance(v,str) or not DIGEST.fullmatch(v) for k,v in runtime.items()):
        raise ValueError('bounded original thermal runtime required')
    origin=source['origin'];cohort=origin['cohort'];h=packet['horizon_hours']
    if (origin['cohort_id']!=identity(cohort) or cohort['forecast_population']!=POPULATION or cohort['unit']!='degF' or
            type(h) is not int or h not in HORIZONS):raise ValueError('same thermal cohort and horizon required')
    issue=clock(origin['issued_at']);target=issue+timedelta(hours=h);assessed=clock(packet['assessed_at'])
    selected=origin['by_horizon'][str(h)]
    if assessed<target+timedelta(minutes=5) or clock(selected['target_at'])!=target:
        raise ValueError('mature original thermal target required')
    def receipt(v):return {k:clock(x) if k in ('receivedAt','storedAt','validUntil') else x for k,x in v.items()}
    actual_receipt=receipt(packet['outcome']);epoch=cohort['air_sensor_epoch']
    _validate_sensor_receipt(actual_receipt,target,sensor_epoch=epoch)
    grid_rows=packet['recent_cycle_grid']
    if not isinstance(grid_rows,list) or len(grid_rows)>64:raise ValueError('bounded thermal comparator grid required')
    grid={clock(at):None if v is None else receipt(v) for at,v in grid_rows}
    if len(grid)!=len(grid_rows):raise ValueError('distinct thermal comparator endpoints required')
    def historical(targets,at):
        if at!=issue or any(t not in grid for t in targets):raise ValueError('complete original comparator grid required')
        return [(t,grid[t]) for t in targets]
    recent=compare_v2(issue=issue,target=target,current_f=selected['predictions_f']['persistence'],grid_reader=historical,sensor_epoch=epoch)
    predictions={m:selected['predictions_f'][m] for m in ('model','persistence')}
    for prediction in predictions.values():temperature(prediction)
    predictions['recent_cycle']=recent['prediction_f'];actual=temperature(actual_receipt['temperatureF'])
    expected=dict(forecast_population=POPULATION,cohort_id=origin['cohort_id'],horizon_hours=h,target_at=target.isoformat(),
        actual_air_f=actual,predictions_f=predictions,errors_f={k:None if v is None else v-actual for k,v in predictions.items()},
        recent_cycle=recent,physical_calibration_qualified=False,causal_benefit_qualified=False,automatic_actuation=False)
    if canonical(value['output'])!=canonical(expected):raise ValueError('original shared thermal arithmetic differs')
    return value


def performance(rows,*,source,read_score,generated_at,guard,model_timing=None):
    now=clock(generated_at.isoformat());origin=source['origin'];cohort=origin['cohort_id']
    if source['forecast_population']!=POPULATION or clock(origin['issued_at'])>now:
        raise ValueError('original shared thermal report population required')
    accepted=[];seen=set();values={str(h):[] for h in HORIZONS}
    for n,row in enumerate(rows):
        guard()
        if n>=512:raise ValueError('bounded thermal report origins required')
        if row['cohort_id']!=cohort:continue
        issue=clock(row['issued_at']);hour=issue.replace(minute=0,second=0,microsecond=0)
        if not now-timedelta(days=7)<=issue<=now:raise ValueError('current thermal report window required')
        if hour in seen:raise ValueError('one thermal sampled origin per UTC hour required')
        seen.add(hour);accepted.append(issue)
        for h in HORIZONS:
            if row['horizons'][str(h)]['score_file_sha256'] is None:continue
            score=validate_score(read_score(row,h));s=score['inputs']['forecast_origin']
            if (any(s[k]!=row[k] for k in ('origin_id','state_id')) or s['origin']['cohort_id']!=cohort or
                    s['origin']['issued_at']!=row['issued_at'] or score['inputs']['horizon_hours']!=h or
                    clock(score['inputs']['assessed_at'])>now or now<issue+timedelta(hours=h,minutes=5)):
                raise ValueError('same mature indexed thermal score required')
            values[str(h)].append(score['output'])
    result={}
    for h in HORIZONS:
        attempted=sum(now>=at+timedelta(hours=h,minutes=5) for at in accepted)
        scores=values[str(h)];metrics={}
        for model in MODELS:
            errors=[s['errors_f'][model] for s in scores if s['errors_f'][model] is not None]
            metrics[model]=dict(count=len(errors),mae_f=None if not errors else fsum(abs(v) for v in errors)/len(errors),
                bias_f=None if not errors else fsum(errors)/len(errors))
        result[str(h)]=dict(attempted_count=attempted,scored_count=len(scores),pending_count=attempted-len(scores),models=metrics)
    report=dict(schema=SCHEMA,forecast_population=POPULATION,sampling_policy=POLICY,generated_at=now.isoformat(),
        valid_until=(now+timedelta(hours=1)).isoformat(),cohort_id=cohort,artifact_sha256=origin['cohort']['artifact_sha256'],
        independent_origin_days=len({at.astimezone(ZoneInfo('America/Denver')).date() for at in accepted}),
        first_issue=min(accepted).isoformat() if accepted else None,last_issue=max(accepted).isoformat() if accepted else None,
        by_horizon=result,physical_calibration_qualified=False,causal_benefit_qualified=False,automatic_actuation=False)
    if accepted and _matches_timing(model_timing, report['artifact_sha256'], min(accepted)):
        report['model_timing'] = dict(model_timing)
    report['view_sha256']=identity(report)
    if len(canonical(report))>MAX_REPORT:raise ValueError('bounded thermal performance view required')
    return report
