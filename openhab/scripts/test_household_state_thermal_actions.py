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

def test_air_and_mass_proxy_distinct():
    specs,rows=fixture();r=run(specs,rows)
    assert r['values']['air']==75 and r['values']['mass_proxy']==70
    assert r['values']['fan_power']==90
    assert r['interactions']['solar_aperture_proxy_w_m2']['value']==300
    assert r['interactions']['vent_temperature_proxy_f']['value']==5
    assert not r['solar_proxy_is_absorbed_heat'] and not r['mass_proxy_is_building_energy']
    assert not r['action_effect_qualified'] and not r['selected_model_changed']

    # The same temperature key cannot double as both air and building mass.
    aliased = [dict(spec) for spec in specs]
    aliased[1]['key'] = aliased[0]['key']
    with pytest.raises(ValueError, match='distinct source mappings'):
        run(aliased, rows)

@pytest.mark.parametrize('kind',['operator_report','derived_estimate'])
def test_preview_not_training_position(kind):
    specs,rows=fixture();rows[5]=change(rows[5],kind=kind)
    r=run(specs,rows)
    assert r['values']['shade_open'] is None
    assert r['interactions']['solar_aperture_proxy_w_m2']['value'] is None
    assert r['unavailable_reasons']['shade_open']=='physical_measurement_required'
    assert r['values']['vent_open'] == 25 and r['action_effect_qualified'] is False

def test_command_not_action_label():
    specs,rows=fixture();rows[5]=change(rows[5],kind='command')
    with pytest.raises(ValueError):run(specs,rows)

def test_solar_admission_not_array_pv():
    with pytest.raises(ValueError,match='glazing-plane'):run(*fixture(),glazing_scope='array_pv')

def test_unknown_action_effect_not_zero():
    specs,rows=fixture();rows[5]=change(rows[5],available_at='2026-11-04T01:01:00Z')
    r=run(specs,rows)
    assert r['values']['shade_open'] is None
    assert r['interactions']['solar_aperture_proxy_w_m2']==dict(value=None,missing_inputs=['shade_open'])
    rows[5]=change(rows[5],available_at=ORIGIN,value=0)
    observed=run(specs,rows)
    assert observed['interactions']['solar_aperture_proxy_w_m2']==dict(value=0,missing_inputs=[])
    assert observed['action_effect_qualified'] is False

def test_sensor_placement_epoch_split():
    specs,rows=fixture();original=run(specs,rows)
    assert original==run(specs,list(reversed(rows)))
    rows[0]=change(rows[0],epoch='moved-sensor')
    moved=run(specs,rows)
    assert moved['cohort_id']!=original['cohort_id']
    assert moved['source_epochs']['air']==['moved-sensor']
    assert moved['source_epochs']['mass_proxy']==original['source_epochs']['mass_proxy']
    assert moved['values']==original['values']


def test_glazing_forcing_can_remain_an_explicit_derived_estimate():
    specs,rows=fixture();rows[4]=change(rows[4],kind='derived_estimate')
    r=run(specs,rows)
    assert r['features']['values']['glazing_irradiance']['contains_estimate']
    assert r['interactions']['solar_aperture_proxy_w_m2']['value']==300
    assert not r['solar_proxy_is_absorbed_heat']


def native_geometry(elevation,azimuth,computed='2026-11-04T00:59:00Z'):
    from household.state_fields import clock
    from astro_geometry import build_source,build_cache
    from astro_geometry_series import build_series_request,split_series_request,build_series
    now=clock(computed)
    native=dict(binding_version='5.2.3',collector_sha256='e'*64,libraries={'astro_binding':'a'*64,'openhab_core':'b'*64})
    request=build_series_request([clock(ORIGIN)],requested_at=now,latitude=40.,longitude=-105.,timezone_name='America/Denver')
    chunk=split_series_request(request)[0]
    source=build_source(chunk,observed_at=now,native_runtime=native,source_status='ONLINE',latitude=40.,longitude=-105.,altitude_m=None,timezone_name='America/Denver')
    cache=build_cache(chunk,source,native_output=(chunk['instants'][0]+f'\t{elevation}\t{azimuth}\n').encode(),computed_at=now)
    return build_series(request,[cache],expected_native_runtime=native)


def test_seasonal_altitude_and_azimuth_change_glazing_incidence():
    from household.thermal_action_features import attach_candidate_geometry
    candidate=run(*fixture());glazing=dict(azimuth_degrees=165,tilt_from_vertical_degrees=25.5,has_overhang=False)
    def project(elevation,azimuth):
        return attach_candidate_geometry(candidate,geometry=native_geometry(elevation,azimuth),glazing=glazing)
    aligned=project(25.5,165);high=project(75,165);side=project(25.5,255)
    assert aligned['glazing_incidence_cosine']==pytest.approx(1)
    assert high['glazing_incidence_cosine']<aligned['glazing_incidence_cosine']
    assert side['glazing_incidence_cosine']<aligned['glazing_incidence_cosine']
    assert project(-5,165)['glazing_incidence_cosine']==0
    assert not aligned['absorbed_heat_qualified']
    assert aligned==project(25.5,165)


def test_future_or_unretained_geometry_cannot_be_historical_features():
    from household.thermal_action_features import attach_candidate_geometry
    candidate=run(*fixture());glazing=dict(azimuth_degrees=165,tilt_from_vertical_degrees=25.5,has_overhang=False)
    with pytest.raises(ValueError,match='unavailable'):
        attach_candidate_geometry(candidate,geometry=native_geometry(25,165,computed='2026-11-04T01:01:00Z'),glazing=glazing)
    with pytest.raises(ValueError,match='validated'):
        attach_candidate_geometry(candidate,geometry={'elevation':25},glazing=glazing)
    with pytest.raises(ValueError,match='no-overhang'):
        attach_candidate_geometry(candidate,geometry=native_geometry(25,165),glazing={**glazing,'has_overhang':True})
