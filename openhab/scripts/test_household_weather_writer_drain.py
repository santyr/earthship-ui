"""Actual weather and thermal custody writers preserve originals after contention."""
from datetime import timedelta
from test_independent_weather_custody import retained_weather,serving,selected,independent,NOW
from test_household_thermal_preparation import case,source_context,originals,prepared,numeric_calls
from test_household_upstream_writer_drain import with_short_reader


def test_weather_input_retention_drains_reader_without_reacquisition(retained_weather,monkeypatch):
    from household.weather_originals import retain_weather_inputs,read_weather_inputs
    source=retained_weather;owner=source['owner'];frozen=source['frozen']
    def forbidden(*args,**kwargs):raise AssertionError('source reacquired during retention')
    monkeypatch.setattr(owner.archive,'read',forbidden)
    result=with_short_reader(owner._input_store,lambda:retain_weather_inputs(frozen,
        store=owner._input_store,clock_now=owner.clock,guard=owner.guard),monkeypatch)
    assert result==source['retention']
    assert read_weather_inputs(owner._input_store,result).content==frozen.content


def test_weather_confirmation_drains_reader_without_renewing_root(independent,tmp_path,monkeypatch):
    from household.state_publication import publish_household_state,read_current
    from household.weather_originals import confirm_weather_publication,read_weather_original
    state,evidence,owner,_,_=independent;root=tmp_path/'shared'
    publish_household_state(state,store=root,expected_current_id=None,
        guard=lambda:None,weather_evidence=evidence)
    before=(root/'current.json').read_bytes();now=(NOW+timedelta(seconds=3)).isoformat()
    marker=with_short_reader(root,lambda:confirm_weather_publication(state,store=root,
        now=now,guard=lambda:None,maximum_store_bytes=16*1024**2),monkeypatch)
    assert marker['issued'] and marker['state_id']==state['state_id']
    assert marker['root_published_at']==state['published_at'] and marker['confirmed_at']==now
    assert marker['evidence_id']==evidence['evidence_id']
    assert read_weather_original(root,state['forecast']['weather'])==evidence
    assert read_current(root)==state and (root/'current.json').read_bytes()==before


def test_thermal_result_retention_drains_reader_without_recomputing(case,monkeypatch):
    from household import weather_originals
    from household.thermal_inputs import thermal_before_handoff
    retain=weather_originals.retain_thermal_result;originals=[]
    def contended(thermal,frozen,**kwargs):
        originals.append(thermal)
        with monkeypatch.context() as scoped:
            return with_short_reader(kwargs['store'],lambda:retain(thermal,frozen,**kwargs),scoped)
    monkeypatch.setattr(weather_originals,'retain_thermal_result',contended)
    input_bytes=case[4].content
    with numeric_calls() as calls:
        _,_,_,value,_=prepared(case)
        thermal=value['thermal'];bare=thermal_before_handoff(thermal)
        assert originals==[bare]
        assert weather_originals.read_thermal_result_handoff(case[1].store,thermal)==bare
        assert case[4].content==input_bytes and calls['numeric']==1
