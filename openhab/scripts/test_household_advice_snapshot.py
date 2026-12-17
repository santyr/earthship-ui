"""Original thermal trajectories with a distinct current snapshot; no inference."""
from copy import deepcopy
from datetime import timedelta
import pytest
from household.codec import identity
from household.state_fields import clock,build_household_snapshot,normalize_observation
from household.forecast_contracts import seal_product,seal_bundle
from household.state_scenarios import retained_thermal_baseline
from household.advisories import coordinate_advice
from test_household_state_baseline_scenarios import arguments


def snapshot(original,*,fields=None,context=None,advance=0,**changes):
    return build_household_snapshot(observations=list(original['fields'].values()) if fields is None else fields,estimates=[],
        entity_registry=original['entity_registry'],operating_context=original['operating_context'] if context is None else context,
        as_of=(clock(original['as_of'])+timedelta(seconds=advance)).isoformat(),
        known_at=(clock(original['known_at'])+timedelta(seconds=advance)).isoformat(),
        temporal_policy=original['temporal_policy'],code_revision=changes.get('code_revision',original['code_revision']),
        config_revision=changes.get('config_revision',original['config_revision'])).to_dict()


def observation(key,*,value,unit,at,source='test-source',epoch='e'*64):
    spec=dict(key=key,value_type='number',unit=unit,source_id=source,source_epoch=epoch,hardware_epoch=None,
        mapping_epoch='d'*64,transform_version='identity/v1',temporal_kind='point',max_age_seconds=120)
    row=dict(value=value,reason=None,source_id=source,observed_at=at,received_at=at,valid_until=(clock(at)+timedelta(seconds=120)).isoformat(),
        source_ref='c'*64,evidence_class='native_observation')
    return normalize_observation(row,field_spec=spec,available_at=at)


def case(*,sensor=False):
    args=arguments();original=args['snapshot']
    if sensor:
        field=observation('thermal/hallway/air_temperature/sensor_location',value=71.,unit='degF',at=original['as_of'])
        original=snapshot(original,fields=[*original['fields'].values(),field]);bundle=args['forecast_bundle']
        bundle['products']=[seal_product({**{k:v for k,v in p.items() if k not in ('schema','product_id')},
            'input_snapshot_id':original['snapshot_id']}) for p in bundle['products']]
        pv=next(p for p in bundle['products'] if p['target']=='potential_pv')
        bundle['products']=[seal_product({**{k:v for k,v in p.items() if k not in ('schema','product_id')},'parent_ids':[pv['product_id']]})
            if p['target']=='remaining_day_potential_pv' else p for p in bundle['products']]
        args['forecast_bundle']=seal_bundle({**{k:v for k,v in bundle.items() if k not in ('schema','bundle_id')},'input_snapshot_id':original['snapshot_id']})
    context=deepcopy(original['operating_context']);context['bank_configuration']={'status':'unavailable','reason':'test_context_only'}
    current=snapshot(original,context=context,advance=1)
    return {**args,'snapshot':current,'forecast_snapshot':original}


def test_explicit_original_preserves_forecast_numbers_clocks_and_policy():
    args=case();before=deepcopy(args)
    assert args['snapshot']['snapshot_id']!=args['forecast_snapshot']['snapshot_id']
    result=retained_thermal_baseline(**args)
    old=retained_thermal_baseline(**{k:v for k,v in args.items() if k!='forecast_snapshot'})
    assert old['reason']=='current_snapshot_differs_from_forecast'
    assert result['schema']=='earthship-retained-thermal-baseline/v2' and result['status']=='available'
    assert result['current_snapshot_id']==args['snapshot']['snapshot_id']
    assert result['input_snapshot_id']==args['forecast_snapshot']['snapshot_id']
    expected=retained_thermal_baseline(**{**{k:v for k,v in args.items() if k!='forecast_snapshot'},'snapshot':args['forecast_snapshot']})
    for key in ('minimum_f','maximum_f','minimum_at','maximum_at','suggestions','valid_until','available_at'):
        assert result[key]==expected[key]
    assert args==before and result['automatic_actuation'] is False and result['actions']==[]


@pytest.mark.parametrize('damage',['foreign','future','older_current','code','configuration','sensor','expiry','policy'])
def test_reference_does_not_bypass_current_applicability_or_expiry(damage):
    args=case(sensor=True)
    if damage=='foreign':args['forecast_snapshot']=snapshot(args['forecast_snapshot'],context={'original_snapshot_id':'f'*64})
    elif damage=='future':args['forecast_snapshot']=snapshot(args['forecast_snapshot'],advance=121)
    elif damage=='older_current':args['snapshot']=snapshot(args['snapshot'],advance=-2)
    elif damage=='code':args['snapshot']=snapshot(args['snapshot'],code_revision='f'*40)
    elif damage=='configuration':args['snapshot']=snapshot(args['snapshot'],config_revision='f'*64)
    elif damage=='sensor':
        field=deepcopy(next(iter(args['snapshot']['fields'].values())));field['source_epoch']='f'*64
        args['snapshot']=snapshot(args['snapshot'],fields=[field])
    elif damage=='expiry':args['now']=args['forecast_bundle']['valid_until']
    else:args['policy']['existing_thermal_preferences']['enabled']=False
    result=retained_thermal_baseline(**args)
    assert result['status']=='unavailable' and result['suggestions']==[]


def test_current_fresh_critical_battery_precedes_retained_thermal_forecast():
    args=case();current=args['snapshot']
    field=observation('energy/battery_bank/reported_soc/bms_aggregate',value=11.,unit='percent',at=current['as_of'])
    args['snapshot']=snapshot(current,fields=[*current['fields'].values(),field])
    report=coordinate_advice(**args,candidate_scenarios=[],capability_registry={},previous_report=None)
    assert report['outlook']['status']=='actual_critical'
    assert report['suggestions'] and all(s['domains']==['energy'] for s in report['suggestions'])
    assert 'retained_baseline_comfort_comparison' not in report['reasons']


def test_new_original_advice_context_replays_without_current_data_reads(tmp_path):
    import json
    from household.state_policy import read_effective_advice_policy_context
    from household.state_publication import assemble_household_state
    from household.state_advice_originals import prepare_advice_original,replay_advice_original
    args=case();path=tmp_path/'preferences.json'
    path.write_text(json.dumps(dict(schema='earthship-provisional-advice-preferences/v1',enabled=True,
        comfort_min_f=70,comfort_max_f=76,timezone='America/Denver')));path.chmod(0o600)
    policy,context,guard=read_effective_advice_policy_context(tmp_path/'missing.json',thermal_preferences_path=path,now=args['now'])
    args['policy']=policy
    report=coordinate_advice(**args,candidate_scenarios=[],capability_registry={},previous_report=None)
    state=assemble_household_state(snapshot=args['snapshot'],forecast=args['forecast_bundle'],advisories=report,
        history={},applicability={},previous_state=None,now=args['now'])
    capsule=prepare_advice_original(state,policy_context=context,previous_state=None,forecast_snapshot=args['forecast_snapshot'])
    assert capsule['schema']=='earthship-household-advice-original/v3'
    path.write_bytes(b'{}')
    with pytest.raises(ValueError):guard()
    assert replay_advice_original(capsule,state=state)==report
    modified=deepcopy(capsule);modified['inputs']['forecast_snapshot']=args['snapshot']
    modified['evidence_id']=identity({k:v for k,v in modified.items() if k!='evidence_id'})
    with pytest.raises(ValueError,match='forecast snapshot'):replay_advice_original(modified,state=state)
