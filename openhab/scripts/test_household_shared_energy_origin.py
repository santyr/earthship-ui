"""Shared scoring uses exact retained numerics and explicit publication custody."""
from datetime import timedelta
from hashlib import sha256
import pytest
from test_household_forecast_preparation import energy_case,supported_inputs,owner_files,consumer,retained_weather,serving,selected,intake
from household.state_publication import read_current,assemble_household_state,publish_household_state


def test_energy_without_weather_or_advice_has_original_confirmed_score_inputs(energy_case,monkeypatch):
    from household.shared_energy_origin import read_shared_energy_origin,POPULATION
    c=energy_case;result=consumer(c.c,c.session,c.capture,monkeypatch,publish_forecast=True)
    state=read_current(c.c.store);assert state['forecast'].get('weather') is None
    assert result['shared_state']['publication_retention_status']=='CONFIRMED'
    # The normal fixture produces an empty advisory envelope. Exercise the
    # supported advice-free root explicitly, under the same publication owner.
    c.c.now[0]+=timedelta(seconds=1)
    state=assemble_household_state(snapshot=state['snapshot'],forecast=state['forecast'],advisories=None,
        history=state['history'],applicability={},previous_state=state,now=c.c.now[0].isoformat())
    publish_household_state(state,store=c.c.store,expected_current_id=state['previous_state_id'],guard=lambda:None,
        maximum_store_bytes=16*1024**2,confirm_publication=True,clock_now=c.c.args['clock_now'])
    assert state['advisories'] is None
    before={str(p):sha256(p.read_bytes()).hexdigest() for p in c.c.store.rglob('*') if p.is_file()}
    def forbidden(*a,**kw):pytest.fail('score-origin read evaluated a forecast')
    monkeypatch.setattr(c.owner,'project',forbidden)
    monkeypatch.setattr('household_ac_load_model.project_load',forbidden)
    view=read_shared_energy_origin(c.c.store,state['state_id'],guard=lambda:None)
    assert view['forecast_population']==POPULATION and view['input_snapshot_id']==state['forecast']['input_snapshot_id']
    assert view['bundle_id']==state['forecast']['bundle_id'] and view['preparation_id']==c.session.prepared['preparation_id']
    origin=view['origin'];energy=c.session.prepared['energy']
    for h in (1,6,12,24):
        row=origin['by_horizon'][str(h)]
        assert row['load_mean_ac_w']==energy['load_forecast']['trajectory'][h-1]['mean_ac_w']
        assert row['soc_predictions']['calibrated_pv']==energy['component']['profiled_storage']['trajectory'][h-1]['nominal_soc_pct']
        assert row['soc_predictions']['raw_pv']==energy['component']['uncalibrated_profiled_storage']['trajectory'][h-1]['nominal_soc_pct']
    assert origin['cohort']['load_power_unit']=='W' and origin['cohort']['load_energy_unit']=='kWh'
    # A later score may evaluate expired forecasts as originally issued. It
    # must not renew their issue/expiry or replace the frozen measured origin.
    c.c.now[0]+=timedelta(hours=2)
    assert read_shared_energy_origin(c.c.store,state['state_id'],guard=lambda:None)==view
    assert before=={str(p):sha256(p.read_bytes()).hexdigest() for p in c.c.store.rglob('*') if p.is_file()}


def test_an_unconfirmed_energy_object_is_not_a_published_score_origin(energy_case,monkeypatch):
    from household.shared_energy_origin import read_shared_energy_origin
    c=energy_case;consumer(c.c,c.session,c.capture,monkeypatch,publish_forecast=True);state=read_current(c.c.store)
    marker=c.c.store/'state-emissions'/(state['state_id']+'.json');marker.unlink()
    with pytest.raises(FileNotFoundError):read_shared_energy_origin(c.c.store,state['state_id'],guard=lambda:None)
