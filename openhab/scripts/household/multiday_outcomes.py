"""Source-bound multiday outcome arithmetic; no queries, fitting or promotion.

The caller supplies verified original forecast/runtime and actual observation
capsules. Prospective availability and retrospective frozen-input populations
remain separate. Unknown meter/bank/stream context never passes a scoring gate.
"""
from pathlib import Path
from datetime import timedelta
from hashlib import sha256
import sys
from .codec import canonical,loads,identity
from .evidence import utc,epoch
from .state_fields import clock,DIGEST
from .multiday_energy import evaluate_multiday_energy
from .energy_configuration import PreparedEnergyConfiguration,_declared_bank,_topology
from .battery_outcomes import endpoint_value
from household_ac_load_window import account_hour
from household_ac_load_model import POLICY
from earthship_energy.ac_evidence import parse_ac_evidence

SCHEMA='earthship-multiday-energy-outcomes/v1'
HORIZONS=(1,6,12,24,48,72)
MAX_BYTES=8*1024**2
POPULATIONS=('prospective_candidate','retrospective_original_inputs')


def outcome_runtime_manifest():
    from .multiday_receipt import MAX_RUNTIME_SOURCE_FILES
    from household_snapshot import _household_source_paths,_read
    import earthship_energy
    root=Path(__file__).resolve().parents[1]
    roots=['household/multiday_outcomes.py','household_snapshot.py','household_ac_load_window.py',
        'household_ac_load_model.py','household_ac_load_extension.py','household_profiled_storage.py','household_pv_model.py','advisory_windows.py']
    paths={'openhab/scripts/'+str(p.relative_to(root)):p for p in _household_source_paths(roots,scripts=root,max_sources=MAX_RUNTIME_SOURCE_FILES)}
    companion=Path(earthship_energy.__file__).resolve().parent
    paths.update({'companion/earthship_energy/'+name:companion/name for name in
        ('__init__.py','bms_evidence.py','ac_evidence.py','power_evidence.py','power_intervals.py','trough_assessment.py')})
    if len(paths)>MAX_RUNTIME_SOURCE_FILES:raise ValueError('bounded outcome source closure required')
    result={name:sha256(_read(path,262144)).hexdigest() for name,path in paths.items()}
    result['runtime/python-executable']=sha256(_read(Path(sys.executable).resolve(),64*1024**2)).hexdigest()
    result['runtime/America-Denver-zoneinfo']=sha256(_read(Path('/usr/share/zoneinfo/America/Denver'),262144)).hexdigest()
    result['runtime/python-version']=identity(dict(version=sys.version))
    return result


def _epoch(state,key):
    field=state['snapshot']['fields'].get(key)
    role,unit={'energy/battery_bank/reported_soc/bms_aggregate':('battery_soc','percent'),
        'energy/household/ac_power/inverter_output':('estimated_load_w','W')}[key]
    if (field is None or field['kind']!='measurement' or field['status']!='available' or field['source_id']!=role
            or field['unit']!=unit or field['temporal_kind']!='point' or not isinstance(field['source_ref'],str) or not DIGEST.fullmatch(field['source_ref'])):return None
    try:return epoch(field['source_epoch'])
    except ValueError:return None


def seal_multiday_outcomes(*,candidate,state,load_source,forecast_runtime_id,availability,outcome_configuration,
                          hour_sources,endpoint_sources,assessed_at,runtime_manifest,guard=lambda:None,forecast_snapshot=None):
    def verify_forecast():
        repeated=evaluate_multiday_energy(state=state,load_source=load_source,now=candidate['evaluated_at'],
            runtime_id=forecast_runtime_id,cache={},guard=guard,cutoff_soc_pct=candidate['cutoff_soc_pct'],
            forecast_snapshot=forecast_snapshot)
        if canonical(repeated)!=canonical(candidate):raise ValueError('original multiday candidate replay differs')

    return _score_verified_candidate(candidate=candidate,state=state,load_source=load_source,
        forecast_runtime_id=forecast_runtime_id,availability=availability,outcome_configuration=outcome_configuration,
        hour_sources=hour_sources,endpoint_sources=endpoint_sources,assessed_at=assessed_at,
        runtime_manifest=runtime_manifest,guard=guard,verify_forecast=verify_forecast,forecast_snapshot=forecast_snapshot)


def _score_verified_candidate(*,candidate,state,load_source,forecast_runtime_id,availability,outcome_configuration,
                              hour_sources,endpoint_sources,assessed_at,runtime_manifest,guard,verify_forecast,
                              forecast_snapshot=None):
    guard();actual_runtime=outcome_runtime_manifest()
    if runtime_manifest!=actual_runtime:raise ValueError('actual multiday outcome runtime differs')
    if (not isinstance(candidate,dict) or len(canonical(candidate))>1024**2 or candidate.get('schema') not in ('earthship-multiday-energy-candidate/v1','earthship-multiday-energy-candidate/v2')
            or candidate.get('candidate_id')!=identity({k:v for k,v in candidate.items() if k!='candidate_id'})):
        raise ValueError('bounded original identified multiday candidate required')
    if not isinstance(forecast_runtime_id,str) or not DIGEST.fullmatch(forecast_runtime_id) or candidate.get('runtime_id')!=forecast_runtime_id:
        raise ValueError('original multiday forecast runtime differs')
    assessed=utc(assessed_at)
    verify_forecast()
    fields={'schema','candidate_id','available_at','source_ref','population'}
    if (not isinstance(availability,dict) or set(availability)!=fields or availability['schema']!='earthship-multiday-candidate-availability/v1'
            or availability['candidate_id']!=candidate['candidate_id'] or availability['population'] not in POPULATIONS
            or not isinstance(availability['source_ref'],str) or not DIGEST.fullmatch(availability['source_ref'])):
        raise ValueError('original candidate availability and population required')
    available=clock(availability['available_at'])
    if not clock(candidate['evaluated_at'])<=available<=assessed:raise ValueError('candidate availability clock differs')
    names={str(h) for h in HORIZONS}
    for sources in (hour_sources,endpoint_sources):
        if not isinstance(sources,dict) or not set(sources)<=names:raise ValueError('bounded original horizon source map required')
    sources=loads(canonical(dict(hours=hour_sources,endpoints=endpoint_sources)))
    if len(canonical(sources))>MAX_BYTES-262144:raise ValueError('bounded multiday observation sources required')
    configuration=None
    if outcome_configuration is not None:
        configuration=PreparedEnergyConfiguration(canonical(outcome_configuration)).to_dict()
        if clock(configuration['created_at'])>assessed:raise ValueError('future outcome configuration')
    origin=clock(candidate['origin']);bank_context=state['snapshot']['operating_context'].get('bank_configuration',{})
    soc_epoch=_epoch(state,'energy/battery_bank/reported_soc/bms_aggregate')
    ac_epoch=_epoch(state,'energy/household/ac_power/inverter_output')
    cohort=dict(population=availability['population'],forecast_runtime_id=forecast_runtime_id,load_model_id=None if load_source is None else load_source['profile']['model_sha256'],
        bank_epoch=bank_context.get('epoch_id'),nominal_bank_kwh=bank_context.get('nominal_bank_kwh'),soc_source_epoch=soc_epoch,ac_source_epoch=ac_epoch,
        scenario_id=candidate['scenario_id'],model_rule=None if candidate['storage'] is None else candidate['storage']['model_rule'])
    pairs={};forecast_available=candidate['status']=='conditional'
    for h in HORIZONS:
        key=str(h);target=origin+timedelta(hours=h);start=target-timedelta(hours=1);mature=assessed>=target+timedelta(minutes=5)
        hour=sources['hours'].get(key);endpoint=sources['endpoints'].get(key)
        if not mature and (hour is not None or endpoint is not None):raise ValueError('immature multiday observation supplied')
        load=dict(status='not_mature',reason=None,actual_known_ac_kwh=None,covered_seconds=None,coverage=None,prediction_kwh=None,error_kwh=None,absolute_error_kwh=None)
        soc=dict(status='not_mature',reason=None,actual_soc_pct=None,predictions_pct=None,errors_pct=None,absolute_errors_pct=None)
        if mature:
            account=None if hour is None else account_hour(hour,assessed_at=assessed,start=start,end=target)
            measured,endpoint_reason=endpoint_value(endpoint,target=target,assessed=assessed,source_epoch=soc_epoch)
            bank=None if configuration is None else _declared_bank(configuration['bank_source']['raw'],target)
            topology=None if configuration is None else _topology(configuration['load_topology_source']['raw'],start)
            bank_ok=(bank is not None and bank['status']=='declared' and bank['epoch_id']==cohort['bank_epoch']
                and bank['nominal_usable_kwh']==cohort['nominal_bank_kwh'])
            topology_ok=(topology is not None and topology['status']=='attested' and
                (topology['effective_until'] is None or clock(topology['effective_until'])>=target))
            retrospective=availability['population']=='retrospective_original_inputs'
            load_reason=soc_reason=None
            if not forecast_available:load_reason=soc_reason='original_forecast_unavailable'
            elif not bank_ok:load_reason=soc_reason='outcome_bank_context_unavailable_or_changed'
            else:
                if not topology_ok:load_reason='outcome_topology_context_unavailable_or_changed'
                elif ac_epoch is None:load_reason='original_ac_source_epoch_unavailable'
                if soc_epoch is None:soc_reason='original_soc_source_epoch_unavailable'
            if load_reason is not None:load.update(status='source_unavailable',reason=load_reason)
            elif not retrospective and available>start:load.update(status='availability_excluded',reason='candidate_not_available_before_window')
            elif hour is None:load.update(status='pending_source',reason='hour_source_required')
            else:
                records=[parse_ac_evidence(raw,clock(at)) for at,raw in hour['rows'] if raw is not None]
                if any(record is not None and record.stream_epoch!=ac_epoch for record in records):load.update(status='source_unavailable',reason='ac_source_epoch_changed')
                elif account['status']!='accounted':load.update(status='source_unavailable',reason=account['reason'])
                else:
                    load.update(actual_known_ac_kwh=account['known_ac_kwh'],covered_seconds=account['covered_seconds'],coverage=account['coverage'])
                    if account['coverage']<POLICY['minimum_coverage']:load.update(status='insufficient_coverage',reason='qualified_hour_coverage_required')
                    else:
                        predicted=candidate['load']['trajectory'][h-1]['mean_ac_w']*account['covered_seconds']/3600000
                        error=predicted-account['known_ac_kwh'];load.update(status='scored',prediction_kwh=predicted,error_kwh=error,absolute_error_kwh=abs(error))
            if soc_reason is not None:soc.update(status='source_unavailable',reason=soc_reason)
            elif not retrospective and available>=target:soc.update(status='availability_excluded',reason='candidate_not_available_before_target')
            elif measured is None:soc.update(status='pending_source' if endpoint is None else 'source_unavailable',reason=endpoint_reason)
            else:
                predictions=dict(multiday_nominal=candidate['storage']['trajectory'][h-1]['nominal_soc_pct'],hold_initial_soc=candidate['storage']['initial_soc_pct'])
                errors={name:value-measured for name,value in predictions.items()}
                soc.update(status='scored',actual_soc_pct=measured,predictions_pct=predictions,errors_pct=errors,absolute_errors_pct={name:abs(value) for name,value in errors.items()})
        pairs[key]=dict(horizon_hours=h,window_start=start.isoformat(),target_at=target.isoformat(),load=load,soc=soc)
    result=dict(schema=SCHEMA,inputs=dict(candidate_id=candidate['candidate_id'],state_id=state['state_id'],load_source_id=candidate['load_source_id'],
        forecast_runtime_id=forecast_runtime_id,availability=availability,outcome_configuration=configuration,hour_sources=sources['hours'],endpoint_sources=sources['endpoints'],assessed_at=assessed.isoformat()),
        runtime_manifest=actual_runtime,output=dict(population=availability['population'],cohort=cohort,cohort_id=identity(cohort),by_horizon=pairs,
            load_evaluation='hour_ending_at_lead_time_over_qualified_covered_intervals',pv_energy_accuracy='unavailable_unmatched_meter_scope',
            predictive_qualification='not_established',causal_benefit_qualified=False,physical_calibration_qualified=False,promotion_allowed=False,automatic_actuation=False))
    result['score_id']=identity(result)
    if len(canonical(result))>MAX_BYTES:raise ValueError('bounded multiday outcome report required')
    guard()
    if outcome_runtime_manifest()!=actual_runtime:raise ValueError('outcome source runtime changed')
    return loads(canonical(result))


def replay_multiday_outcomes(value,*,candidate,state,load_source,forecast_runtime_id,runtime_manifest,guard=lambda:None,forecast_snapshot=None):
    if not isinstance(value,dict) or len(canonical(value))>MAX_BYTES or value.get('schema')!=SCHEMA or value.get('score_id')!=identity({k:v for k,v in value.items() if k!='score_id'}):
        raise ValueError('original identified multiday outcome required')
    inputs=value['inputs']
    repeated=seal_multiday_outcomes(candidate=candidate,state=state,load_source=load_source,forecast_runtime_id=forecast_runtime_id,
        availability=inputs['availability'],outcome_configuration=inputs['outcome_configuration'],hour_sources=inputs['hour_sources'],endpoint_sources=inputs['endpoint_sources'],
        assessed_at=clock(inputs['assessed_at']),runtime_manifest=runtime_manifest,guard=guard,forecast_snapshot=forecast_snapshot)
    if canonical(repeated)!=canonical(value):raise ValueError('original multiday outcome differs')
    return repeated
