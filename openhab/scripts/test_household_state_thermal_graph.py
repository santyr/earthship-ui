"""Frozen thermal physics, independent weather and current lineage in the DAG."""
from copy import deepcopy
import pytest
from household.codec import canonical,identity
from household.forecast_compute import evaluate_thermal_weather
from household.thermal_model import PreparedProjection
from test_household_models import prepared_thermal
from test_household_native_weather import made,originals


def test_thermal_graph_reuses_physics_and_rebinds_unrelated_snapshot(tmp_path,monkeypatch):
    import household.thermal_model as module
    prepared,_=prepared_thermal(tmp_path,monkeypatch)
    expected=module.project(prepared);calls=[];project=module.project
    def count(value):calls.append('thermal');return project(value)
    monkeypatch.setattr(module,'project',count)
    args=dict(prepared=prepared,weather_context=None,runtime_id='a'*64,cache={},guard=lambda:None)
    first=evaluate_thermal_weather(**args)
    assert canonical(first['thermal']['value'])==canonical(expected)
    body=prepared.to_dict();body['snapshot']['unrelated_view']='changed'
    body['snapshot']['snapshot_id']='c'*64
    body['prepared_sha256']=identity({k:v for k,v in body.items() if k!='prepared_sha256'})
    changed=PreparedProjection(canonical(body))
    second=evaluate_thermal_weather(**{**args,'prepared':changed})
    assert calls==['thermal']
    assert second['thermal']['numerical_key']==first['thermal']['numerical_key']
    assert second['thermal']['value']['snapshot']==body['snapshot']
    assert second['thermal']['value']['output']==first['thermal']['value']['output']
    assert second['thermal']['value']['prepared_sha256']==body['prepared_sha256']
    evaluate_thermal_weather(**{**args,'cache':{}})
    assert calls==['thermal','thermal']


def test_changed_thermal_inputs_recompute_and_cache_hits_still_guard(tmp_path,monkeypatch):
    import household.thermal_model as module
    prepared,_=prepared_thermal(tmp_path,monkeypatch);calls=[];project=module.project
    def count(value):calls.append('thermal');return project(value)
    monkeypatch.setattr(module,'project',count)
    args=dict(prepared=prepared,weather_context=None,runtime_id='a'*64,cache={},guard=lambda:None)
    original=evaluate_thermal_weather(**args)
    body=prepared.to_dict();body['initial']['air']+=2
    body['prepared_sha256']=identity({k:v for k,v in body.items() if k!='prepared_sha256'})
    changed=PreparedProjection(canonical(body))
    result=evaluate_thermal_weather(**{**args,'prepared':changed})
    assert calls==['thermal','thermal']
    assert result['thermal']['value']['output']!=original['thermal']['value']['output']
    def stop():raise TimeoutError('resource guard')
    with pytest.raises(TimeoutError):evaluate_thermal_weather(**{**args,'guard':stop})


def test_native_thermal_and_weather_match_original_and_weather_is_independent(tmp_path,monkeypatch,originals):
    from household.thermal_model import project
    from household.weather_context import project_weather
    capture,_,prepared,weather=made(tmp_path,monkeypatch,originals)
    expected_thermal,expected_weather=project(prepared),project_weather(weather)
    args=dict(prepared=prepared,weather_context=weather,runtime_id='a'*64,cache={},guard=lambda:None)
    result=evaluate_thermal_weather(**args)
    assert result['thermal']['value']==expected_thermal
    assert result['weather']['value']==expected_weather
    assert result['thermal']['value']['output']==capture['output']
    weather_only=evaluate_thermal_weather(**{**args,'prepared':None})
    assert set(weather_only)=={'weather'} and weather_only['weather']==result['weather']
    def unavailable(value):raise ValueError('unsupported thermal model')
    monkeypatch.setattr('household.thermal_model.project',unavailable)
    partial=evaluate_thermal_weather(**{**args,'cache':{}})
    assert partial['thermal']['status']=='unavailable'
    assert partial['weather']['value']==expected_weather


def test_validated_context_reuses_prepared_object_but_new_context_audits(tmp_path,monkeypatch,originals):
    import household.weather_context as module
    _,_,prepared,weather=made(tmp_path,monkeypatch,originals)
    calls=[];project=module.project_thermal
    def count(value):calls.append('audit');return project(value)
    monkeypatch.setattr(module,'project_thermal',count)
    restored=module.PreparedWeatherContext(weather.content)
    assert calls==['audit']
    assert restored.prepared is restored.prepared
    assert restored.prepared.to_dict()==prepared.to_dict()
    changed=restored.prepared.to_dict();changed['initial']['air']=999
    assert restored.prepared.to_dict()==prepared.to_dict()
    again=module.PreparedWeatherContext(weather.content)
    assert calls==['audit','audit'] and again is not restored
    assert again.prepared is not restored.prepared
    assert again.to_dict()==restored.to_dict()


def test_private_trace_shares_one_rollout_and_preserves_original_hourly_output(tmp_path,monkeypatch):
    import household.thermal_model as module
    prepared,_=prepared_thermal(tmp_path,monkeypatch)
    expected=module.project(prepared);calls=[];project=module.project
    def count(value,**kwargs):calls.append(kwargs);return project(value,**kwargs)
    monkeypatch.setattr(module,'project',count)
    args=dict(prepared=prepared,weather_context=None,runtime_id='a'*64,cache={},guard=lambda:None,include_rollout_trace=True)
    first=evaluate_thermal_weather(**args);second=evaluate_thermal_weather(**args)
    assert first==second and calls==[{'include_rollout_trace':True}]
    assert canonical(first['thermal']['value'])==canonical(expected)
    trace=first['thermal_trace']['value']
    assert trace['prepared_sha256']==prepared.to_dict()['prepared_sha256']
    assert trace['projection_sha256']==expected['projection_sha256']
    assert len(trace['states'])==len(trace['forcing_times'])
    assert identity({k:v for k,v in trace.items() if k!='trace_id'})==trace['trace_id']
    hourly=[dict(at=at,air_f=state[0],mass_f=state[1]) for i,(at,state) in enumerate(zip(trace['forcing_times'],trace['states']),1) if i%12==0]
    assert hourly==expected['output']['trajectory']

    body=prepared.to_dict();body['snapshot']['unrelated_view']='changed';body['snapshot']['snapshot_id']='c'*64
    body['prepared_sha256']=identity({k:v for k,v in body.items() if k!='prepared_sha256'})
    rebound=evaluate_thermal_weather(**{**args,'prepared':PreparedProjection(canonical(body))})
    assert calls==[{'include_rollout_trace':True}]
    assert rebound['thermal_trace']['value']['prepared_sha256']==body['prepared_sha256']
    assert rebound['thermal_trace']['value']['states']==trace['states']
    assert rebound['thermal_trace']['value']['projection_sha256']==rebound['thermal']['value']['projection_sha256']


def test_advice_baseline_trace_refuses_corruption_or_other_prepared_context(tmp_path,monkeypatch):
    from types import SimpleNamespace
    from datetime import datetime
    from household.advice.anticipatory import _retained_baseline
    import household.thermal_model as module
    prepared,_=prepared_thermal(tmp_path,monkeypatch);value=prepared.to_dict()
    projected=module.project(prepared,include_rollout_trace=True);trace=projected['trace']
    forcing=[SimpleNamespace(at=datetime.fromisoformat(at)) for at in trace['forcing_times']]
    args=dict(baseline_projection_sha256=projected['projection']['projection_sha256'])
    assert _retained_baseline({**args,'baseline_trace':trace},value,forcing)==tuple(tuple(row) for row in trace['states'])
    for damage in ('states','prepared','clock'):
        bad=deepcopy(trace)
        if damage=='states':bad['states'][0][0]+=1
        elif damage=='prepared':bad['prepared_sha256']='f'*64
        else:bad['forcing_times'][0]=bad['forcing_times'][-1]
        if damage!='states':bad['trace_id']=identity({k:v for k,v in bad.items() if k!='trace_id'})
        with pytest.raises(ValueError):_retained_baseline({**args,'baseline_trace':bad},value,forcing)
