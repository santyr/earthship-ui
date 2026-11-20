"""Matched multiday outcomes, including honest availability and missing evidence."""
from copy import deepcopy
from datetime import timedelta
from uuid import UUID
import json
import pytest
from household.codec import identity,canonical
from household.state_fields import normalize_observation
from household.energy_configuration import prepare_energy_configuration
from household.battery_outcomes import build_endpoint_source
from household_ac_load_window import build_hour_source
from local_measurement_test_support import bms_evidence
from test_household_ac_load_sources import raw as ac_raw,EPOCH as AC_EPOCH
from test_household_state_horizons import case,rebind_snapshot,ORIGIN,BANK,TOPOLOGY
from household.multiday_energy import evaluate_multiday_energy

SOC_EPOCH=str(UUID(int=1))


def setup(*,hours=72,population='prospective_candidate'):
    state,source=case()
    for role,key,unit,value,epoch in [('battery_soc','energy/battery_bank/reported_soc/bms_aggregate','percent',80.,SOC_EPOCH),
        ('estimated_load_w','energy/household/ac_power/inverter_output','W',1000.,AC_EPOCH)]:
        spec=dict(key=key,value_type='number',unit=unit,source_id=role,source_epoch=epoch,hardware_epoch=None,mapping_epoch='d'*64,transform_version='identity/v1',temporal_kind='point',max_age_seconds=120)
        row=dict(value=value,reason=None,source_id=role,observed_at=ORIGIN.isoformat(),received_at=ORIGIN.isoformat(),valid_until=(ORIGIN+timedelta(seconds=120)).isoformat(),source_ref='e'*64,evidence_class='native_observation')
        state['snapshot']['fields'][key]=normalize_observation(row,field_spec=spec,available_at=ORIGIN.isoformat())
    rebind_snapshot(state)
    candidate=evaluate_multiday_energy(state=state,load_source=source,now=state['published_at'],runtime_id='c'*64,cache={},guard=lambda:None,cutoff_soc_pct=10.)
    assessed=ORIGIN+timedelta(hours=hours,minutes=6)
    at=assessed-timedelta(seconds=2)
    config=prepare_energy_configuration(bank_config_raw=json.dumps(BANK),ac_policy_raw=json.dumps(TOPOLOGY),bank_available_at=at,topology_available_at=at,as_of=at,created_at=at).to_dict()
    availability=dict(schema='earthship-multiday-candidate-availability/v1',candidate_id=candidate['candidate_id'],available_at=(ORIGIN+timedelta(seconds=3)).isoformat(),source_ref='f'*64,population=population)
    return dict(candidate=candidate,state=state,load_source=source,forecast_runtime_id='c'*64,availability=availability,
        outcome_configuration=config,hour_sources={},endpoint_sources={},assessed_at=assessed)


def observed(args,h=6,*,sparse=False,soc=50.):
    target=ORIGIN+timedelta(hours=h);start=target-timedelta(hours=1)
    rows=[(start+timedelta(seconds=30*i),ac_raw(start+timedelta(seconds=30*i),i+1)) for i in range(1 if sparse else 120)]
    args['hour_sources'][str(h)]=build_hour_source(rows=rows,start=start,end=target,requested_at=target+timedelta(minutes=5),received_at=target+timedelta(minutes=5,seconds=1),item_id=613)
    args['endpoint_sources'][str(h)]=build_endpoint_source(rows=[(target-timedelta(seconds=2),bms_evidence(target-timedelta(seconds=20),soc=soc))],target_at=target,
        requested_at=target+timedelta(minutes=5),received_at=target+timedelta(minutes=5,seconds=1),item_id=6)


def score(args):
    from household.multiday_outcomes import seal_multiday_outcomes,outcome_runtime_manifest
    return seal_multiday_outcomes(**args,runtime_manifest=outcome_runtime_manifest())


def test_v2_outcome_replay_uses_retained_forecast_snapshot():
    from test_household_multiday_receipt import newer_snapshot_state
    from household.multiday_outcomes import replay_multiday_outcomes,outcome_runtime_manifest
    args=setup();original=deepcopy(args['state']['snapshot']);args['state']=newer_snapshot_state(args['state'])
    args['forecast_snapshot']=original
    args['candidate']=evaluate_multiday_energy(state=args['state'],load_source=args['load_source'],forecast_snapshot=original,
        now=args['state']['published_at'],runtime_id=args['forecast_runtime_id'],cache={},guard=lambda:None,cutoff_soc_pct=10.)
    args['availability']['candidate_id']=args['candidate']['candidate_id'];observed(args,48)
    result=score(args)
    assert result['output']['by_horizon']['48']['load']['status']=='scored'
    assert replay_multiday_outcomes(result,**{k:args[k] for k in ('candidate','state','load_source','forecast_runtime_id','forecast_snapshot')},
        runtime_manifest=outcome_runtime_manifest())==result


@pytest.mark.parametrize('shape', ['terminal','conflicting_epochs','unavailable_alias','later_epoch','missing_terminal','before_topology'])
def test_load_score_uses_original_qualified_inverter_stream(shape):
    from test_household_multiday_receipt import newer_snapshot_state
    args=setup()
    state=args['state']
    fields=state['snapshot']['fields']
    alias='energy/household/ac_power/inverter_output'
    terminal='energy/inverter/ac_power/output_terminal'
    fields[terminal]={**fields[alias],'key':terminal,'source_id':'inverter_output_w','producer_id':'inverter_output_w'}
    if shape=='conflicting_epochs':
        fields[alias]['source_epoch']=str(UUID(int=2))
    elif shape=='unavailable_alias':
        fields[alias].update(status='unavailable',value=None,reason='source_unavailable')
    else:
        del fields[alias]
    if shape=='missing_terminal':
        del fields[terminal]
    if shape=='before_topology':
        # The meter was sampled just before the declared topology began.
        fields[terminal]['observed_at']=(ORIGIN-timedelta(seconds=1)).isoformat()
        policy=deepcopy(TOPOLOGY)
        policy['topology']['effective_from']=ORIGIN.isoformat()
        args['load_source']['configuration']=prepare_energy_configuration(
            bank_config_raw=json.dumps(BANK),ac_policy_raw=json.dumps(policy),
            bank_available_at=ORIGIN,topology_available_at=ORIGIN,as_of=ORIGIN,created_at=ORIGIN).to_dict()
    rebind_snapshot(state)
    original=deepcopy(state['snapshot'])
    if shape=='later_epoch':
        state=newer_snapshot_state(state)
        state['snapshot']['fields'][terminal]['source_epoch']=str(UUID(int=3))
        state['snapshot']['snapshot_id']=identity({k:v for k,v in state['snapshot'].items() if k!='snapshot_id'})
        state['state_id']=identity({k:v for k,v in state.items() if k!='state_id'})
    args.update(state=state,forecast_snapshot=original)
    args['candidate']=evaluate_multiday_energy(state=state,load_source=args['load_source'],forecast_snapshot=original,
        now=state['published_at'],runtime_id=args['forecast_runtime_id'],cache={},guard=lambda:None,cutoff_soc_pct=10.)
    args['availability']['candidate_id']=args['candidate']['candidate_id']
    observed(args,48)
    result=score(args)['output']
    expected=shape in ('terminal','later_epoch')
    assert result['cohort']['ac_source_epoch']==(AC_EPOCH if expected else None)
    assert result['by_horizon']['48']['load']['status']==('scored' if expected else 'source_unavailable')


def test_matching_48_and_72_hour_outcomes_report_separate_errors_and_hold_reference():
    args=setup();observed(args,48);observed(args,72,soc=25);before=deepcopy(args)
    result=score(args)
    assert args==before
    for h,actual in [('48',50.),('72',25.)]:
        row=result['output']['by_horizon'][h]
        assert row['load']['status']=='scored' and row['load']['coverage']==1
        assert row['load']['error_kwh']==pytest.approx(-.6)
        assert row['soc']['status']=='scored' and row['soc']['actual_soc_pct']==actual
        predicted=args['candidate']['storage']['trajectory'][int(h)-1]['nominal_soc_pct']
        assert row['soc']['errors_pct']['multiday_nominal']==pytest.approx(predicted-actual)
        assert row['soc']['errors_pct']['hold_initial_soc']==80-actual
    assert result['output']['predictive_qualification']=='not_established'
    assert result['output']['automatic_actuation'] is False
    from household.multiday_outcomes import replay_multiday_outcomes,outcome_runtime_manifest
    assert replay_multiday_outcomes(result,candidate=args['candidate'],state=args['state'],load_source=args['load_source'],forecast_runtime_id=args['forecast_runtime_id'],runtime_manifest=outcome_runtime_manifest())==result


def test_missing_and_sparse_future_evidence_are_exclusions_not_zero_outcomes():
    args=setup();observed(args,48,sparse=True)
    result=score(args)['output']['by_horizon']
    assert result['48']['load']['status']=='insufficient_coverage' and result['48']['load']['error_kwh'] is None
    assert result['48']['soc']['status']=='scored'
    assert result['72']['load']['status']=='pending_source' and result['72']['soc']['status']=='pending_source'


def test_future_horizon_does_not_score_or_accept_immature_sources():
    args=setup(hours=6);result=score(args)
    assert result['output']['by_horizon']['72']['soc']['status']=='not_mature'
    observed(args,72)
    with pytest.raises(ValueError,match='immature'):score(args)


def test_as_served_load_window_excludes_late_candidate_but_future_endpoint_remains_valid():
    args=setup(hours=1);observed(args,1)
    result=score(args)['output']['by_horizon']['1']
    assert result['load']['status']=='availability_excluded'
    assert result['load']['reason']=='candidate_not_available_before_window'
    assert result['soc']['status']=='scored'


def test_retrospective_population_is_explicit_and_cannot_merge_with_prospective():
    prospective=setup(hours=1);observed(prospective,1)
    retrospective=deepcopy(prospective);retrospective['availability']['population']='retrospective_original_inputs'
    a=score(prospective);b=score(retrospective)
    assert b['output']['by_horizon']['1']['load']['status']=='scored'
    assert a['output']['cohort_id']!=b['output']['cohort_id']
    assert b['output']['population']=='retrospective_original_inputs'


@pytest.mark.parametrize('damage',['candidate','source','runtime','future_availability','configuration','soc_epoch','ac_epoch'])
def test_changed_originals_or_unsupported_context_cannot_produce_an_accuracy_claim(damage):
    args=setup();observed(args,72)
    if damage=='candidate':
        args['candidate']['storage']['trajectory'][-1]['nominal_soc_pct']=99
        args['candidate']['candidate_id']=identity({k:v for k,v in args['candidate'].items() if k!='candidate_id'})
        args['availability']['candidate_id']=args['candidate']['candidate_id']
    elif damage=='source':args['load_source']['forecast']['total_ac_kwh']=0
    elif damage=='runtime':args['forecast_runtime_id']='a'*64
    elif damage=='future_availability':args['availability']['available_at']=(args['assessed_at']+timedelta(seconds=1)).isoformat()
    elif damage=='configuration':args['outcome_configuration']=None
    else:
        source=args['endpoint_sources']['72'] if damage=='soc_epoch' else args['hour_sources']['72']
        for row in source['rows']:
            packet=json.loads(row[1]);packet['streamEpoch']=str(UUID(int=42));row[1]=json.dumps(packet)
        source['source_sha256']=identity({k:v for k,v in source.items() if k!='source_sha256'})
    if damage in ('configuration','soc_epoch','ac_epoch'):
        result=score(args)['output']['by_horizon']['72']
        kind='load' if damage=='ac_epoch' else 'soc'
        assert result[kind]['status']=='source_unavailable'
        assert result[kind].get('error_kwh') is None and result[kind].get('errors_pct') is None
    else:
        with pytest.raises(ValueError):score(args)


def test_resealed_score_changes_refuse_original_replay():
    from household.multiday_outcomes import replay_multiday_outcomes,outcome_runtime_manifest
    args=setup();observed(args,72);result=score(args)
    result['output']['by_horizon']['72']['soc']['errors_pct']['hold_initial_soc']=0
    result['score_id']=identity({k:v for k,v in result.items() if k!='score_id'})
    with pytest.raises(ValueError):replay_multiday_outcomes(result,candidate=args['candidate'],state=args['state'],load_source=args['load_source'],forecast_runtime_id=args['forecast_runtime_id'],runtime_manifest=outcome_runtime_manifest())


def test_unknown_soc_source_does_not_erase_independent_qualified_load_score():
    args=setup();state=args['state'];state['snapshot']['fields'].pop('energy/battery_bank/reported_soc/bms_aggregate');rebind_snapshot(state)
    args['candidate']=evaluate_multiday_energy(state=state,load_source=args['load_source'],now=state['published_at'],runtime_id=args['forecast_runtime_id'],cache={},guard=lambda:None,cutoff_soc_pct=10.)
    args['availability']['candidate_id']=args['candidate']['candidate_id'];observed(args,72)
    row=score(args)['output']['by_horizon']['72']
    assert row['load']['status']=='scored' and row['soc']['status']=='source_unavailable'


@pytest.mark.parametrize('damage',['bank','topology','future'])
def test_changed_physical_configuration_cannot_pass_comparison_context(damage):
    args=setup();observed(args,72);config=args['outcome_configuration']
    if damage=='future':
        config['created_at']=(args['assessed_at']+timedelta(seconds=1)).isoformat()
    else:
        from hashlib import sha256
        key='bank_source' if damage=='bank' else 'load_topology_source';body=json.loads(config[key]['raw'])
        if damage=='bank':body['epochs'][1]['nominal_usable_kwh']=40.96
        else:body['topology']['basis']='unverified'
        config[key]['raw']=json.dumps(body);config[key]['sha256']=sha256(config[key]['raw'].encode()).hexdigest()
    config['configuration_sha256']=identity({k:v for k,v in config.items() if k!='configuration_sha256'})
    if damage=='future':
        with pytest.raises(ValueError):score(args)
    else:
        result=score(args)['output']['by_horizon']['72']
        assert result['load']['status']=='source_unavailable'
        assert result['soc']['status']==('source_unavailable' if damage=='bank' else 'scored')
