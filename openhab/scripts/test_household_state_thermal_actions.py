import pytest
from household.codec import identity
from household.thermal_action_features import UNITS,build_action_candidate_features

ORIGIN='2026-11-04T01:00:00Z'
def fixture():
    values=dict(air=75,mass_proxy=70,outdoor=55,wind=4,glazing_irradiance=600,shade_open=50,vent_open=25,fan_power=90)
    specs=[];rows=[]
    for role,unit in UNITS.items():
        key='thermal/room/'+role+'/measured'
        specs.append(dict(feature_id=role,version='v2',key=key,unit=unit,window_seconds=120,
            transform_id='latest/v2',permitted_use='predictive',epoch_policy='single',minimum_samples=1,maximum_gap_seconds=120))
        row=dict(schema='earthship-household-history-fact/v1',key=key,event_at='2026-11-04T00:59:30Z',available_at='2026-11-04T00:59:31Z',valid_until='2026-11-04T01:01:00Z',kind='measurement',epoch='sensor-v1',unit=unit,value=values[role],reason=None,source_ref='a'*64)
        rows.append({**row,'fact_id':identity(row)})
    return specs,rows

def run(specs,rows,**kwargs):
    return build_action_candidate_features(snapshot={'snapshot_id':'b'*64},registry=specs,
        history_reader=lambda **kw:[r for r in rows if r['key'] in kw['keys']],origin=ORIGIN,known_at=ORIGIN,glazing_scope=kwargs.get('glazing_scope','glazing_plane'))

def change(row,**kwargs):
    value={**row,**kwargs};value.pop('fact_id');return {**value,'fact_id':identity(value)}

def test_air_mass_solar_and_fan_remain_distinct():
    specs,rows=fixture();r=run(specs,rows)
    assert r['values']['air']==75 and r['values']['mass_proxy']==70
    assert r['values']['fan_power']==90
    assert r['interactions']['solar_aperture_proxy_w_m2']['value']==300
    assert r['interactions']['vent_temperature_proxy_f']['value']==5
    assert not r['solar_proxy_is_absorbed_heat'] and not r['mass_proxy_is_building_energy']
    assert not r['action_effect_qualified'] and not r['selected_model_changed']

@pytest.mark.parametrize('kind',['operator_report','derived_estimate'])
def test_report_or_preview_not_training_position(kind):
    specs,rows=fixture();rows[5]=change(rows[5],kind=kind)
    r=run(specs,rows)
    assert r['values']['shade_open'] is None
    assert r['interactions']['solar_aperture_proxy_w_m2']['value'] is None
    assert r['unavailable_reasons']['shade_open']=='physical_measurement_required'

def test_command_not_action_label():
    specs,rows=fixture();rows[5]=change(rows[5],kind='command')
    with pytest.raises(ValueError):run(specs,rows)

def test_solar_admission_not_array_pv():
    with pytest.raises(ValueError,match='glazing-plane'):run(*fixture(),glazing_scope='array_pv')

def test_unknown_action_effect_not_zero_and_late_sample_not_known():
    specs,rows=fixture();rows[5]=change(rows[5],available_at='2026-11-04T01:01:00Z')
    r=run(specs,rows)
    assert r['values']['shade_open'] is None
    assert r['interactions']['solar_aperture_proxy_w_m2']==dict(value=None,missing_inputs=['shade_open'])

def test_sensor_placement_epoch_split_and_replay():
    specs,rows=fixture();original=run(specs,rows)
    assert original==run(specs,list(reversed(rows)))
    rows[0]=change(rows[0],epoch='moved-sensor')
    assert run(specs,rows)['cohort_id']!=original['cohort_id']


def test_glazing_forcing_can_remain_an_explicit_derived_estimate():
    specs,rows=fixture();rows[4]=change(rows[4],kind='derived_estimate')
    r=run(specs,rows)
    assert r['features']['values']['glazing_irradiance']['contains_estimate']
    assert r['interactions']['solar_aperture_proxy_w_m2']['value']==300
    assert not r['solar_proxy_is_absorbed_heat']
