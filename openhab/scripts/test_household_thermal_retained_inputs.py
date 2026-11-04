"""Mixed source classes remain predictive inputs, never physical action labels."""
from copy import deepcopy
import pytest
from household.codec import identity,canonical
from test_household_receiver_temperature_context import original,base,NOW,LATER
from test_household_state_thermal_actions import fixture,change

ROLES=['air','mass_proxy','outdoor']
DURATION=dict(lookback_seconds=120,maximum_gap_seconds=120)

def case():
    raw=original();snapshot=base(raw).to_dict();return raw,snapshot

def build(*,registry=None,rows=None,roles=None,unbound=None,reader=None,**kw):
    from household.thermal_retained_inputs import build_retained_action_candidate_inputs
    raw,snapshot=case();registry=[] if registry is None else registry;rows=[] if rows is None else rows;roles=ROLES if roles is None else roles
    bound={s['feature_id'] for s in registry}|set(roles)
    unbound={r:'not_bound_in_original_input_contract' for r in ['air','mass_proxy','outdoor','wind','glazing_irradiance','shade_open','vent_open','fan_power'] if r not in bound} if unbound is None else unbound
    return build_retained_action_candidate_inputs(snapshot=snapshot,original_snapshot=raw,
        history_reader=(lambda **kwargs:deepcopy([r for r in rows if r['key'] in kwargs['keys']])) if reader is None else reader,
        registry=registry,receiver_roles=roles,unbound_reasons=unbound,origin=NOW,known_at=NOW,interpreted_at=LATER,
        glazing_scope=kw.get('glazing_scope','glazing_plane'),duration_policy=DURATION)

def measured():
    specs,rows=fixture();specs=[s for s in specs if s['feature_id'] not in ROLES];keys={s['key'] for s in specs}
    rows=[change(r,event_at='2026-11-04T10:59:50+00:00',available_at=NOW,valid_until='2026-11-04T11:01:50+00:00') for r in rows if r['key'] in keys]
    return specs,rows


def test_three_context_values_and_explicit_unbound_roles_never_invent_sensors():
    def forbidden(**kwargs):raise AssertionError('unbound sources must not be queried')
    result=build(reader=forbidden)
    assert result['schema']=='earthship-thermal-action-candidate-features/v3'
    assert {k:result['values'][k] for k in ROLES}==dict(air=70,mass_proxy=68,outdoor=40)
    assert result['values']['shade_open'] is None and result['position_durations']['shade_open'] is None
    assert result['values']['vent_open_observed_duration_seconds'] is None
    assert result['base_features']['role_provenance']['shade_open']=='explicitly_unbound'
    assert not result['history_fact_created'] and not result['physical_measurement_clock_inferred']
    assert result['base_features']['interactions']['solar_aperture_proxy_w_m2']['value'] is None


def test_bound_physical_roles_are_read_once_for_features_and_duration():
    specs,rows=measured();calls=[]
    def read(**kwargs):calls.append(kwargs['keys'][0]);return [r for r in rows if r['key'] in kwargs['keys']]
    result=build(registry=specs,reader=read)
    assert len(calls)==len(specs)==len(set(calls))
    assert result['values']['wind']==4 and result['values']['shade_open']==50
    assert result['values']['solar_aperture_proxy_w_m2']==300
    assert result['values']['vent_temperature_proxy_f']==7.5 # Receiver context is 70F versus 40F.
    assert result['position_durations']['shade_open']['observed_duration_seconds'] is not None
    assert not result['action_effect_qualified'] and not result['selected_model_changed']


@pytest.mark.parametrize('kind',['operator_report','derived_estimate'])
def test_context_permission_cannot_turn_preview_or_reports_into_position(kind):
    specs,rows=measured()
    for i,row in enumerate(rows):
        if '/shade_open/' in row['key']:rows[i]=change(row,kind=kind)
    result=build(registry=specs,rows=rows)
    assert result['values']['shade_open'] is None
    assert result['values']['shade_open_observed_duration_seconds'] is None
    assert result['base_features']['unavailable_reasons']['shade_open']=='physical_measurement_required'


def test_late_physical_facts_are_not_backdated_or_substituted():
    specs,rows=measured();rows=[change(r,available_at=LATER) for r in rows]
    result=build(registry=specs,rows=rows)
    assert result['values']['air']==70 and result['values']['shade_open'] is None
    assert result['values']['fan_power'] is None


def test_one_owner_required_and_receiver_roles_cannot_include_positions():
    specs,rows=fixture();air=next(s for s in specs if s['feature_id']=='air')
    with pytest.raises(ValueError):build(registry=[air])
    with pytest.raises(ValueError):build(roles=['shade_open'])
    with pytest.raises(ValueError):build(unbound={})


def test_array_forcing_cannot_be_substituted_for_glazing():
    with pytest.raises(ValueError):build(glazing_scope='array_pv')


def test_reader_callback_cannot_replace_the_original_input_identity():
    from household.thermal_retained_inputs import build_retained_action_candidate_inputs
    raw,snapshot=case();expected=snapshot['snapshot_id'];specs,rows=measured()
    def read(**kwargs):snapshot['snapshot_id']='f'*64;return [r for r in rows if r['key'] in kwargs['keys']]
    result=build_retained_action_candidate_inputs(snapshot=snapshot,original_snapshot=raw,history_reader=read,
        registry=specs,receiver_roles=ROLES,unbound_reasons={},origin=NOW,known_at=NOW,interpreted_at=LATER,
        glazing_scope='glazing_plane',duration_policy=DURATION)
    assert result['snapshot_id']==result['base_features']['receiver_features']['snapshot_id']==expected
