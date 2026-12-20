"""Retained selected products, not another thermal forecast or action model."""
from copy import deepcopy
from pathlib import Path
import json
import pytest
from household.forecast_contracts import seal_product,seal_bundle
from household.state_scenarios import retained_thermal_baseline

NOW='2026-10-31T12:01:00Z'

def arguments():
    state=json.loads((Path(__file__).resolve().parents[2]/'tests/fixtures/shared-state-full-forecast.json').read_bytes())
    # This older synthetic fixture predates the actual hallway/model-state binding.
    # Reseal that software fixture explicitly; never relabel an operational product.
    bundle=state['forecast']
    bundle['products']=[seal_product({**{k:v for k,v in p.items() if k not in ('schema','product_id')},'entity_id':'hallway','physical_scope':'model_state'}) if p['target']=='air_temperature' else p for p in bundle['products']]
    state['forecast']=seal_bundle({k:v for k,v in bundle.items() if k not in ('schema','bundle_id')})
    pref=dict(enabled=True,comfort_f={'low':70,'high':76},timezone='America/Denver',source_ref='a'*64,
        source_schema='earthship-provisional-advice-preferences/v1',available_at='2026-10-31T12:00:00Z',
        authority='existing_human_thermal_comparison_only',automatic_actuation=False)
    return dict(snapshot=state['snapshot'],forecast_bundle=state['forecast'],policy=dict(approved=False,existing_thermal_preferences=pref),now=NOW)


def test_selected_baseline_uses_original_products_and_no_action_benefit():
    args=arguments();before=deepcopy(args)
    result=retained_thermal_baseline(**args)
    assert result['status']=='available'
    assert result['scenario_id']=='baseline' and result['actions']==[]
    assert result['bundle_id']==args['forecast_bundle']['bundle_id']
    assert result['input_snapshot_id']==args['snapshot']['snapshot_id']
    assert result['product_id']==next(p['product_id'] for p in args['forecast_bundle']['products'] if p['target']=='air_temperature')
    assert result['minimum_f']==68.5 and result['maximum_f']==80
    assert result['thermal_preference_source_ref']=='a'*64
    assert result['action_effects_qualified'] is False and result['automatic_actuation'] is False
    assert 'below 70' in result['suggestions'][0]['text'] and 'above 76' in result['suggestions'][0]['text']
    assert result['suggestions'][0]['domains']==['thermal']
    assert args==before


@pytest.mark.parametrize('damage',['disabled','truthy','missing','future','authority','current_snapshot','expired'])
def test_missing_or_unqualified_context_never_becomes_a_supported_comparison(damage):
    args=arguments();pref=args['policy']['existing_thermal_preferences']
    if damage=='disabled':pref['enabled']=False
    elif damage=='truthy':pref['enabled']='yes'
    elif damage=='missing':args['policy']={'approved':False}
    elif damage=='future':pref['available_at']='2026-10-31T12:02:00Z'
    elif damage=='authority':pref['authority']='equipment_permission'
    elif damage=='current_snapshot':args['snapshot']['snapshot_id']='f'*64
    else:args['now']=args['forecast_bundle']['valid_until']
    result=retained_thermal_baseline(**args)
    assert result['status']=='unavailable' and result['suggestions']==[]


def test_cannot_read_a_changed_selected_product_under_original_identity():
    args=arguments();p=next(p for p in args['forecast_bundle']['products'] if p['target']=='air_temperature');p['intervals'][0]['value']+=5
    with pytest.raises(ValueError):retained_thermal_baseline(**args)


def test_no_thermal_product_is_explicit_not_zero():
    from household.forecast_contracts import seal_bundle
    args=arguments();b=args['forecast_bundle'];b['products']=[p for p in b['products'] if p['target']!='air_temperature']
    args['forecast_bundle']=seal_bundle({k:v for k,v in b.items() if k not in ('bundle_id','schema')})
    result=retained_thermal_baseline(**args)
    assert result['status']=='unavailable' and result['reason']=='selected_thermal_product_unavailable'
    assert result['minimum_f'] is None and result['maximum_f'] is None


def coordinated(args):
    from household.advisories import coordinate_advice
    return coordinate_advice(**args,candidate_scenarios=[],capability_registry={},previous_report=None)


def test_coordinator_connects_same_bundle_thermal_without_energy_approval():
    args=arguments();result=coordinated(args)
    assert result['scenario_id']=='baseline'
    assert result['bundle_id']==args['forecast_bundle']['bundle_id']
    assert result['suggestions']==retained_thermal_baseline(**args)['suggestions']
    assert result['outlook']['status']=='cutoff_risk' and result['outlook']['reason']=='projected_cutoff'
    assert all(s['domains']==['thermal'] for s in result['suggestions'])
    assert 'thermal_action_effects_unqualified' in result['reasons']
    assert 'pending_energy_policy' in result['reasons']
    assert result['valid_until']==retained_thermal_baseline(**args)['valid_until']
    assert args['policy']['approved'] is False


def test_thermal_comparison_never_overrides_fresh_critical_charge():
    args=arguments();args['snapshot']['fields']['energy/battery_bank/reported_soc/bms_aggregate']=dict(
        value=12,status='available',available_at=NOW,observed_at=NOW,valid_until='2026-10-31T12:02:00Z',max_age_seconds=120)
    result=coordinated(args)
    assert result['outlook']['status']=='actual_critical' and result['scenario_id'] is None
    assert len(result['suggestions'])==1 and result['suggestions'][0]['domains']==['energy']
    assert 'essential' in result['suggestions'][0]['text']


def test_thermal_opt_in_cannot_make_a_safe_energy_forecast_green():
    args=arguments();bundle=args['forecast_bundle'];products=[]
    for p in bundle['products']:
        if p['target']=='reported_soc':
            p=seal_product({**{k:v for k,v in p.items() if k not in ('schema','product_id')},'initial_value':80,
                'intervals':[{**r,'value':80} for r in p['intervals']]})
        products.append(p)
    args['forecast_bundle']=seal_bundle({**{k:v for k,v in bundle.items() if k not in ('schema','bundle_id')},'products':products})
    result=coordinated(args)
    assert result['outlook']['status']=='unavailable' and result['outlook']['reason']=='reserve_policy_unset'
    assert result['suggestions'] and all(s['domains']==['thermal'] for s in result['suggestions'])


@pytest.mark.parametrize('edge',['head','tail'])
def test_incomplete_native_grid_cannot_claim_comfort_through_supported_horizon(edge):
    args=arguments();bundle=args['forecast_bundle'];products=[]
    for p in bundle['products']:
        if p['target']=='air_temperature':
            rows=p['intervals'][1:] if edge=='head' else p['intervals'][:-1]
            p=seal_product({**{k:v for k,v in p.items() if k not in ('schema','product_id')},'intervals':rows})
        products.append(p)
    args['forecast_bundle']=seal_bundle({**{k:v for k,v in bundle.items() if k not in ('schema','bundle_id')},'products':products})
    result=retained_thermal_baseline(**args)
    assert result['status']=='unavailable' and result['reason']=='selected_thermal_trajectory_incomplete'


def test_visible_scope_and_local_timezone_do_not_merge_rooms_or_dst_hours():
    text=retained_thermal_baseline(**arguments())['suggestions'][0]['text']
    assert 'hallway' in text and ('MDT' in text or 'MST' in text)


def test_approved_shared_comfort_supersedes_provisional_limits_and_caps_expiry():
    args=arguments();args['policy'].update(approved=True,policy_id='b'*64,comfort_f={'low':60,'high':65},valid_until='2026-10-31T12:10:00Z')
    result=retained_thermal_baseline(**args)
    assert result['status']=='available' and result['thermal_preference_source_ref']=='b'*64
    assert 'above 65' in result['suggestions'][0]['text'] and 'below 70' not in result['suggestions'][0]['text']
    assert result['valid_until']=='2026-10-31T12:10:00+00:00'


def test_expired_shared_comfort_does_not_silently_restore_provisional_band():
    args=arguments();args['policy'].update(approved=False,policy_id='b'*64,comfort_f={'low':60,'high':65},valid_until=NOW)
    result=retained_thermal_baseline(**args)
    assert result['status']=='unavailable' and result['reason']=='shared_thermal_policy_expired'


def test_pending_shared_comfort_does_not_fall_back_to_old_preferences():
    args=arguments();args['policy'].update(approved=False,policy_id='b'*64,comfort_f={'low':60,'high':65},valid_until='2026-10-31T12:10:00Z')
    result=retained_thermal_baseline(**args)
    assert result['status']=='unavailable' and result['reason']=='shared_thermal_policy_pending'


def test_view_withdrawal_is_explicit_and_does_not_clear_critical_charge():
    from household.advisories import coordinate_advice
    args=arguments();args['snapshot']['fields']['energy/battery_bank/reported_soc/bms_aggregate']=dict(
        value=12,status='available',available_at=NOW,observed_at=NOW,valid_until='2026-10-31T12:02:00Z',max_age_seconds=120)
    result=coordinate_advice(**args,candidate_scenarios=[],capability_registry={},previous_report=None,baseline_thermal_enabled=False)
    assert result['outlook']['status']=='actual_critical'
    assert len(result['suggestions'])==1 and result['suggestions'][0]['domains']==['energy']
    with pytest.raises(ValueError,match='selection'):
        coordinate_advice(**arguments(),candidate_scenarios=[],capability_registry={},previous_report=None,baseline_thermal_enabled='yes')


@pytest.mark.parametrize('reason', ['thermal_forecast_configuration_changed',
                                    'thermal_forecast_sensor_identity_changed'])
def test_explain_thermal_transition_without_changing_advice_or_expiry(monkeypatch, reason):
    from household import state_scenarios
    monkeypatch.setattr(state_scenarios, 'retained_thermal_baseline',
                        lambda **kwargs: dict(status='unavailable', reason=reason))
    args = arguments()
    old = coordinated({**args, '_explain_thermal': False})
    current = coordinated({**args, "_explain_thermal": True})
    assert reason in current['reasons'] and reason not in old['reasons']
    assert not current['suggestions']
    assert {k: v for k, v in current.items() if k not in ('advisory_id', 'reasons')} == {
        k: v for k, v in old.items() if k not in ('advisory_id', 'reasons')}
    args['policy']['existing_thermal_preferences']['enabled'] = False
    assert reason not in coordinated(args)['reasons']
