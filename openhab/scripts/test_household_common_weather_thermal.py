"""Common weather/thermal integration: genuine kernels, synthetic source custody."""
from datetime import timedelta
import pytest
from test_household_thermal_intake import originals, retained_weather, serving, selected, weather_thermal_case
from household.codec import canonical, identity
from household.forecast_graph import ForecastOpportunity
from household.source_handoff_worker import ForecastIntakePreparation, _qualified_intake
from household.snapshot import HouseholdSnapshot
from household.forecast_originals import read_original, replay_original
from household.state_publication import assemble_household_state, publish_household_state


def prepare(originals, tmp_path, monkeypatch, request, *, failure=None,baseline_advice=False,extended_capture=False):
    model, thermal, c, frozen, reference, weather, owner = weather_thermal_case(originals, tmp_path, monkeypatch, request)
    if extended_capture:
        from pathlib import Path
        from test_household_forecast_preparation import geometry
        from household.weather_originals import retain_forecast_inputs
        from household.state_fields import clock
        native=weather.to_dict()['native_forecast']
        source=geometry(c,days=10,prepared_at=clock(native['available_by']),
            site={**{k:native['site'][k] for k in ('latitude','longitude')},'altitude_m':None})['source']
        frozen=frozen.bind_extended_geometry(dict(source=source,originals={r['path']:Path(r['path']).read_text() for r in source['packets']}),
            captured_at=c.now[0].isoformat(),weather=weather)
        reference=retain_forecast_inputs(frozen,store=c.store,clock_now=c.args['clock_now'],guard=lambda:None,maximum_store_bytes=16*1024**2)
    def failed(*args, **kwargs): raise ArithmeticError('synthetic specialist numerical fault')
    if failure == 'remainder': monkeypatch.setattr(owner, 'prepare_inputs', failed)
    if failure == 'thermal': monkeypatch.setattr('household.common_thermal_weather.build_capture', failed)
    if failure == 'prefix': monkeypatch.setattr(owner, 'prepare_near_term_inputs', failed)
    from native_thermal_artifact import fit_profile
    from dataclasses import asdict
    import weather_learning.production_forecast as production
    model_type = fit_profile(model.candidate['fit'])['model']
    rollout = model_type.rollout; predict = production.predict_production
    c.rollout_calls = []; c.weather_evaluation_keys = []
    def rolled(self,*args,**kwargs):
        c.rollout_calls.append(1);return rollout(self,*args,**kwargs)
    def predicted(bundle,admission,frame,**kwargs):
        c.weather_evaluation_keys.append((bundle.to_dict()['bundle_sha256'],canonical(asdict(frame))))
        return predict(bundle,admission,frame,**kwargs)
    monkeypatch.setattr(model_type,'rollout',rolled)
    monkeypatch.setattr(production,'predict_production',predicted)
    from household.thermal_inputs import ThermalForecastOwner
    original_prepare = ThermalForecastOwner.prepare
    c.thermal_failures = []
    def observed(self, *args, **kwargs):
        try: return original_prepare(self, *args, **kwargs)
        except Exception as error:
            import traceback
            c.thermal_failures.append(traceback.format_exc())
            raise
    monkeypatch.setattr(ThermalForecastOwner, 'prepare', observed)
    session = ForecastIntakePreparation(publication_owner=ForecastOpportunity(clock=c.args['clock_now'], guard=lambda: None), clock_now=c.args['clock_now'],baseline_advice=baseline_advice)
    session.adopt((frozen, reference, weather), weather_owner=owner, component_owner=None)
    body = frozen.to_dict()
    qualified = _qualified_intake(frozen, reference, store=c.store, snapshot=HouseholdSnapshot(canonical(body['input_snapshot'])),
        runtime=c.document['sources']['power_receipt']['runtime_manifest'], original_replay=None,
        source_check=lambda: None, full_check=lambda: None, now=c.now[0].isoformat())
    physical = assemble_household_state(snapshot=body['input_snapshot'], forecast=None, advisories=None,
        history={}, applicability={}, previous_state=None, now=c.now[0].isoformat())
    publish_household_state(physical, store=c.store, expected_current_id=None, guard=lambda: None)
    value = session.prepare(qualified)
    return model, thermal, c, frozen, weather, owner, session, qualified, physical, value


def test_common_thermal_uses_same_weather_parent_and_replays(originals, tmp_path, monkeypatch, request):
    model, thermal, c, frozen, weather, owner, session, qualified, physical, value = prepare(originals, tmp_path, monkeypatch, request)
    assert value['thermal_status']['available'], c.thermal_failures
    result = value['thermal']
    assert result['schema'] == 'earthship-independent-thermal-preparation/v4'
    capture = result['capture']
    assert capture['schema'] == 'earthship-common-thermal-origin/v1'
    parent = capture['weather_parent']
    assert parent['prefix']['inputs_id'] == weather.to_dict()['inputs_id']
    assert parent['prefix']['computed_at'] >= capture['issued_at']
    assert parent['prefix']['computed_at'] <= capture['published_at'] <= result['computed_at']
    assert parent['prefix'] == owner.prepare_near_term_inputs(weather)
    assert c.rollout_calls == [1]
    assert len(c.weather_evaluation_keys) == len(set(c.weather_evaluation_keys))
    from household.thermal_inputs import ThermalForecastOwner
    restored_owner = ThermalForecastOwner(model,clock_now=c.args['clock_now'])
    restored_owner.verify_result(result,thermal,weather=weather,guard=lambda:None)
    assert c.rollout_calls == [1]
    # Original parent bindings reject detached clocks/sources even after every
    # outer digest has been recomputed. They grant no historical publication.
    from copy import deepcopy
    from household.common_thermal_weather import validate_parent, replay_parent
    for damage in ('clock','epoch','source','snapshot','point','provider','admission'):
        modified = deepcopy(parent)
        if damage == 'clock': modified['prefix']['computed_at'] = (c.now[0]-timedelta(seconds=1)).isoformat()
        elif damage == 'source': modified['prefix']['points'][0]['source_sha256'] = 'e'*64
        elif damage == 'snapshot': modified['prefix']['input_snapshot_id'] = 'e'*64
        elif damage == 'point': modified['prefix']['points'][0]['value_f'] += 1
        elif damage == 'provider': modified['provider']['evaluation_scope'] = 'different'
        elif damage == 'admission': next(iter(modified['production']['admissions'].values()))['valid_until'] = c.now[0].isoformat()
        else: modified['production']['origin_contexts']['temperature']['sensor_epoch'] = '00000000-0000-4000-8000-000000000099'
        for body, key in ((modified['prefix'],'prefix_id'),(modified['provider'],'provider_snapshot_sha256'),(modified['production'],'issue_sha256'),(modified,'parent_id')):
            body.pop(key);body[key] = identity(body)
        with pytest.raises(ValueError): validate_parent(modified, thermal, weather)
    # A consistent rehash is not numerical evidence. Explicit replay must still
    # execute the original model and detect changed prediction values.
    modified = deepcopy(parent)
    point = next(p for p in modified['prefix']['points'] if p['model_sha256'] is not None)
    row = next(r for r in modified['production']['rows'] if r['kind']=='temperature' and r['profile']==point['profile'] and r['at']==point['at'])
    row['prediction']['point_estimate'] += 1
    point['value_f'] = row['prediction']['point_estimate']*9/5+32
    for body,key in ((modified['prefix'],'prefix_id'),(modified['production'],'issue_sha256'),(modified,'parent_id')):
        body.pop(key);body[key] = identity(body)
    validate_parent(modified,thermal,weather)
    with pytest.raises(ValueError,match='weather numerical replay differs'):
        replay_parent(modified,thermal,weather,guard=lambda:None)
    state = session.publish(physical_state=physical, store=c.store, maximum_store_bytes=16*1024**2)
    assert read_original(c.store, state['forecast']) == value
    assert replay_original(value, frozen, weather_evidence=session.weather_evidence, weather_inputs=weather,
        thermal_inputs=thermal, thermal_model=model, store=c.store)['numerical_values_identical']
    assert c.rollout_calls == [1,1]
    assert session.prepare(qualified) == value
    assert c.rollout_calls == [1,1]


@pytest.mark.parametrize('extended_capture',[False,True])
def test_common_numerical_original_preserves_enabled_advice(originals,tmp_path,monkeypatch,request,extended_capture):
    import json
    from household.advisories import coordinate_advice
    from household.source_handoff_worker import _advice_policy
    from household.state_advice_originals import read_confirmed_advice
    model,thermal,c,frozen,weather,owner,session,qualified,physical,value=prepare(
        originals,tmp_path,monkeypatch,request,baseline_advice=True,extended_capture=extended_capture)
    path=c.store.parent/'advice-provisional-preferences.json'
    path.write_text(json.dumps(dict(schema='earthship-provisional-advice-preferences/v1',enabled=True,
        comfort_min_f=70,comfort_max_f=76,timezone='America/Denver')));path.chmod(0o600)
    calls=list(c.rollout_calls);weather_calls=list(c.weather_evaluation_keys)
    state=session.publish(physical_state=physical,store=c.store,maximum_store_bytes=16*1024**2)
    policy,_,_=_advice_policy(c.store,now=state['advisories']['evaluated_at'])
    assert state['advisories']==coordinate_advice(snapshot=physical['snapshot'],forecast_bundle=state['forecast'],
        candidate_scenarios=[],capability_registry={},policy=policy,previous_report=None,
        now=state['advisories']['evaluated_at'],baseline_thermal_enabled=True)
    assert read_confirmed_advice(c.store,state['state_id'])[1]==state['advisories']
    assert read_original(c.store,state['forecast'])==value
    assert c.rollout_calls==calls and c.weather_evaluation_keys==weather_calls
    if extended_capture:
        assert frozen.to_dict()['schema']=='earthship-frozen-forecast-intake/v3'
        assert value['thermal_status']['available'] and value['weather_status']['available']
        assert replay_original(value,frozen,weather_evidence=session.weather_evidence,weather_inputs=weather,
            thermal_inputs=thermal,thermal_model=model,store=c.store)['numerical_values_identical']


@pytest.mark.parametrize('failure',['remainder','thermal','prefix'])
def test_common_weather_thermal_faults_preserve_independent_domains(originals,tmp_path,monkeypatch,request,failure,record_property):
    model, thermal, c, frozen, weather, owner, session, qualified, physical, value = prepare(originals,tmp_path,monkeypatch,request,failure=failure)
    assert value['thermal_status']['available'] == (failure == 'remainder')
    assert value['weather_status']['available'] == (failure != 'remainder')
    assert value['energy'] is not None
    state = session.publish(physical_state=physical,store=c.store,maximum_store_bytes=16*1024**2)
    assert read_original(c.store,state['forecast']) == value
    if failure == 'remainder':
        assert replay_original(value,frozen,thermal_inputs=thermal,thermal_model=model,store=c.store)['numerical_values_identical']
    assert session.prepare(qualified) == value
    record_property('story_H',canonical(dict(failure=failure,issue=state['forecast'],root=state['state_id'],
                    projected=state['applicability'],original_status=value['thermal_status'],
                    weather_status=value['weather_status'],observed_effect=None)).decode())


def test_common_retained_advice_uses_original_forecast_snapshot(originals,tmp_path,monkeypatch,request):
    import json
    from test_household_advice_snapshot import snapshot as current_snapshot
    from household.source_handoff_worker import _advice_policy,_advised_state
    from household.state_publication import read_current
    from household.forecast_originals import original_bundle
    from household.state_advice_originals import read_advice_original,read_confirmed_advice
    from household.state_archive_catalog import capture
    model,thermal,c,frozen,weather,owner,session,qualified,physical,value=prepare(
        originals,tmp_path,monkeypatch,request,baseline_advice=True,extended_capture=True)
    newer=current_snapshot(physical['snapshot'],advance=1)
    current=assemble_household_state(snapshot=newer,forecast=None,advisories=None,history={},applicability={},
        previous_state=physical,now=c.now[0].isoformat())
    publish_household_state(current,store=c.store,expected_current_id=physical['state_id'],guard=lambda:None)
    path=c.store.parent/'advice-provisional-preferences.json'
    path.write_text(json.dumps(dict(schema='earthship-provisional-advice-preferences/v1',enabled=True,
        comfort_min_f=70,comfort_max_f=76,timezone='America/Denver')));path.chmod(0o600)
    original=frozen.to_dict()['input_snapshot'];assert current['snapshot']['snapshot_id']!=original['snapshot_id']
    policy,context,guard=_advice_policy(c.store,now=c.now[0].isoformat())
    bundle=original_bundle(value,frozen,store=c.store)
    candidate=_advised_state(snapshot=newer,forecast=bundle,history={},previous_state=current,now=c.now[0].isoformat(),
        policy=policy,baseline_advice=True,forecast_snapshot=original)
    with pytest.raises(ValueError,match='retained original forecast snapshot'):
        publish_household_state(candidate,store=c.store,expected_current_id=current['state_id'],guard=guard,
            forecast_evidence=value,weather_evidence=session.weather_evidence,advice_context=context,advice_forecast_snapshot=newer)
    assert read_current(c.store)==current
    calls=list(c.rollout_calls);weather_calls=list(c.weather_evaluation_keys)
    state=session.publish(physical_state=current,store=c.store,maximum_store_bytes=16*1024**2)
    capsule,report=read_advice_original(c.store,state['state_id'])
    assert capsule['schema']=='earthship-household-advice-original/v3'
    assert capsule['inputs']['forecast_snapshot']==original
    assert 'retained_baseline_comfort_comparison' in report['reasons']
    assert any(s['domains']==['thermal'] for s in report['suggestions'])
    assert read_confirmed_advice(c.store,state['state_id'])[1]==report
    assert c.rollout_calls==calls and c.weather_evaluation_keys==weather_calls
    assert read_original(c.store,state['forecast'])==value and capture(c.store)['internal_paths_closed']


def test_versioned_common_bundle_preserves_exact_selected_thermal_forcings(originals,tmp_path,monkeypatch,request):
    from copy import deepcopy
    from household.state_fields import clock
    from household.forecast_originals import original_bundle
    from household.common_thermal_weather import conditioned_forcings
    from native_thermal_artifact import fit_profile
    import native_thermal_forecast as native
    model,thermal,c,frozen,weather,owner,session,qualified,physical,value=prepare(
        originals,tmp_path,monkeypatch,request,extended_capture=True)
    assert value['schema']=='earthship-independent-forecast-preparation/v4'
    assert value['projection_contract']=='selected_thermal_forcing/v1'
    capture=value['thermal']['capture'];issue=c.origin;initial=capture['output']['initial']
    actions=native._origin_actions(capture['inputs']['action_snapshot'],issue,allow_removed=fit_profile(capture['candidate']['fit'])['joint'])
    raw=native._forecast_forcing(capture['inputs']['forecast'],issue,
        clock(capture['inputs_available_at']),actions)
    expected=conditioned_forcings(raw,capture['weather_parent']['prefix'],issue=issue,initial_outdoor_f=initial['outdoor_f'])
    calls=list(c.rollout_calls);weather_calls=list(c.weather_evaluation_keys)
    state=session.publish(physical_state=physical,store=c.store,maximum_store_bytes=16*1024**2)
    for target,field,unit in [('outdoor_temperature','outdoor_f','degF'),('solar_radiation','radiation_wm2','W/m2')]:
        product=next(p for p in state['forecast']['products'] if p['target']==target)
        assert product['physical_scope']=='selected_thermal_forcing' and product['unit']==unit
        assert product['temporal_kind']=='point' and len(product['intervals'])==288
        assert [r['value'] for r in product['intervals']]==[getattr(r,field) for r in expected]
        assert product['intervals'][0]['start']==capture['issued_at'] and product['intervals'][-1]['end']==(issue+timedelta(hours=24)).isoformat()
        assert capture['weather_parent']['parent_id'] in product['parent_ids']
        assert product['available_at']==value['thermal']['handoff']['retained_at']
    assert state['forecast']['component_status']['weather']==dict(available=True,reason=None)
    assert read_original(c.store,state['forecast'])==value
    assert c.rollout_calls==calls and c.weather_evaluation_keys==weather_calls
    legacy=deepcopy(value);legacy.pop('projection_contract');legacy['schema']='earthship-independent-forecast-preparation/v3'
    legacy['preparation_id']=identity({k:v for k,v in legacy.items() if k!='preparation_id'})
    old=original_bundle(legacy,frozen,store=c.store)
    assert not any(p['target'] in ('outdoor_temperature','solar_radiation') for p in old['products'])
    assert 'weather' not in old['component_status']
    bad=deepcopy(value);bad['projection_contract']='foreign/v1'
    bad['preparation_id']=identity({k:v for k,v in bad.items() if k!='preparation_id'})
    with pytest.raises(ValueError):original_bundle(bad,frozen,store=c.store)


def test_versioned_forcing_gap_preserves_weather_detail_and_no_extra_inference(originals,tmp_path,monkeypatch,request):
    model,thermal,c,frozen,weather,owner,session,qualified,physical,value=prepare(
        originals,tmp_path,monkeypatch,request,extended_capture=True,failure='thermal')
    calls=list(c.rollout_calls);weather_calls=list(c.weather_evaluation_keys)
    state=session.publish(physical_state=physical,store=c.store,maximum_store_bytes=16*1024**2)
    assert value['schema']=='earthship-independent-forecast-preparation/v4'
    assert state['forecast']['component_status']['weather']==dict(available=False,reason='selected_thermal_forcing_unavailable')
    assert state['forecast']['component_status']['weather_detail']['available']
    assert not any(p['target'] in ('outdoor_temperature','solar_radiation') for p in state['forecast']['products'])
    assert read_original(c.store,state['forecast'])==value
    assert c.rollout_calls==calls and c.weather_evaluation_keys==weather_calls


def test_fresh_observation_reconsiders_comparison_without_reissuing_forecast(originals,tmp_path,monkeypatch,request,record_property):
    """Exercise both actual workers and both immutable advice capsules."""
    from household.decision_originals import read_confirmed_comparison
    from household.observation_update import prepare_observation_update
    from household.observation_update_storage import retain_observation_update
    from household.observation_worker import consume
    from household.state_publication import read_current
    from test_household_energy_configuration import prepare as energy_settings
    from test_household_model_snapshot import source_at

    _, _, c, frozen, _, _, session, _, physical, original = prepare(
        originals, tmp_path, monkeypatch, request, baseline_advice=True)
    state = session.publish(physical_state=physical,store=c.store,maximum_store_bytes=16*1024**2)
    guard = lambda: None
    before = read_confirmed_comparison(c.store, state['state_id'], guard=guard)
    assert before['scenarios'][1]['status'] == 'withheld'
    calls = list(c.rollout_calls), list(c.weather_evaluation_keys)
    from weather_learning.archive import Archive
    def no_new_provider(*args, **kwargs):
        pytest.fail("an observation update must consume the retained selection")
    monkeypatch.setattr(Archive, "read", no_new_provider)
    at = c.now[0] + timedelta(seconds=2)
    receipt = source_at(at)
    config = energy_settings(as_of=at, created_at=at, bank_available_at=at, topology_available_at=at)
    args = dict(runtime_manifest=receipt['runtime_manifest'], producer_revision=state['producer_revision'])
    update = prepare_observation_update(power_receipt=receipt, energy_configuration=config, **args,
        expected_previous_state_id=state['state_id'], prepared_at=at.isoformat())
    options = dict(store=c.store, guard=guard, clock_now=lambda:at)
    retention = retain_observation_update(update, **options)
    result = consume(retention=retention, history_store=None, baseline_advice=True, **args, **options)
    assert result['status'] == 'observation_published'
    current = read_current(c.store)
    assert current['snapshot']['snapshot_id'] != state['snapshot']['snapshot_id']
    assert canonical(current['forecast']) == canonical(state['forecast'])
    after = read_confirmed_comparison(c.store, current['state_id'], guard=guard)
    assert after['scenarios'][1]['status'] == 'revoked'
    for old, new in zip(before['scenarios'], after['scenarios'], strict=True):
        assert old['scenario_id'] == new['scenario_id'] and old['parent_id'] == new['parent_id']
        assert old['comparison_id'] != new['comparison_id']
    assert read_confirmed_comparison(c.store, state['state_id'], guard=guard) == before
    assert read_original(c.store, current['forecast']) == original
    assert calls == (c.rollout_calls, c.weather_evaluation_keys)
    record_property('story_F',canonical(dict(issue=state['forecast'],before=before,after=after,
                    old_snapshot=state['snapshot']['snapshot_id'],new_snapshot=current['snapshot']['snapshot_id'],
                    new_weather_evaluations=0,observed_effect=None)).decode())
