"""Actual native kernels; cache behavior is distinct from immutable audit replay."""
from copy import deepcopy
from datetime import timedelta
import pytest
from household.codec import canonical,identity
from household.forecast_compute import evaluate_profiled_cycle
from test_household_ac_load_model import learn,END


def test_load_graph_matches_existing_kernels_and_bank_change_reuses_load(monkeypatch):
    import household_ac_load_model as load_module
    import household_profiled_storage as storage_module
    api,profile=learn();origin=END+timedelta(hours=3)
    steps=[dict(start=(origin+timedelta(hours=i)).isoformat(),
                end=(origin+timedelta(hours=i+1)).isoformat(),potential_pv_kwh=.5) for i in range(24)]
    initial=dict(status='conditional_nominal_simulation',initial_soc_pct=50.,nominal_bank_kwh=20.48)
    now=origin+timedelta(seconds=1)
    load=api.project_load(profile,origin=origin,now=now)
    storage=storage_module.simulate_profiled_storage(steps=steps,initial_soc_pct=50.,nominal_bank_kwh=20.48,load_forecast=load)
    calls=[];real=api.project_load
    def count(*args,**kwargs):calls.append('load');return real(*args,**kwargs)
    monkeypatch.setattr(load_module,'project_load',count)
    cache={};args=dict(profile=profile,pv_steps=steps,original_storage=initial,
        origin=origin,now=now,runtime_id='a'*64,cache=cache,guard=lambda:None)
    first=evaluate_profiled_cycle(**args)
    assert canonical(first['load_forecast'])==canonical(load)
    assert canonical(first['profiled_storage'])==canonical(dict(storage=storage,reason=None))
    assert evaluate_profiled_cycle(**args)==first and calls==['load']
    changed={**initial,'nominal_bank_kwh':25.6}
    result=evaluate_profiled_cycle(**{**args,'original_storage':changed})
    assert calls==['load'] and result['profiled_storage']['storage']['nominal_bank_kwh']==25.6
    evaluate_profiled_cycle(**{**args,'cache':{}})
    assert calls==['load','load']  # Independent audit never reuses serving cache.


def test_missing_model_keeps_explicit_unavailability():
    origin=END+timedelta(hours=3)
    products=evaluate_profiled_cycle(profile=None,pv_steps=[],original_storage={'status':'unavailable'},
        origin=origin,now=origin,runtime_id='a'*64,cache={},guard=lambda:None)
    assert products==dict(load_forecast=None,profiled_storage=dict(storage=None,reason='load_model_unavailable'))


def test_graph_cache_never_bypasses_resource_guard():
    origin=END+timedelta(hours=3)
    args=dict(profile=None,pv_steps=[],original_storage={'status':'unavailable'},
        origin=origin,now=origin,runtime_id='a'*64,cache={},guard=lambda:None)
    evaluate_profiled_cycle(**args)
    def stop():raise TimeoutError('resource admission withdrawn')
    with pytest.raises(TimeoutError):evaluate_profiled_cycle(**{**args,'guard':stop})
