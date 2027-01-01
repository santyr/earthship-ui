"""Qualified matched outcomes use confirmed shared roots without legacy plans."""
from copy import deepcopy
from datetime import timedelta
import json
import pytest
from test_household_forecast_preparation import energy_case,supported_inputs,owner_files,consumer,retained_weather,serving,selected,intake
from household.codec import canonical,identity
from household.state_fields import clock
from household.state_publication import read_current


def published(case,monkeypatch):
    from household.shared_energy_origin import read_shared_energy_origin
    consumer(case.c,case.session,case.capture,monkeypatch,publish_forecast=True)
    state=read_current(case.c.store);source=read_shared_energy_origin(case.c.store,state['state_id'],guard=lambda:None)
    return state,source


def observations(source):
    from household_ac_load_window import build_hour_source
    from household.battery_outcomes import build_endpoint_source
    from test_household_ac_load_sources import raw
    from local_measurement_test_support import bms_evidence
    start=clock(source['origin']['issued_at']);target=start+timedelta(hours=1);assessed=target+timedelta(minutes=6)
    hour=build_hour_source(rows=[(start+timedelta(seconds=30*i),raw(start+timedelta(seconds=30*i),i+1)) for i in range(120)],
        start=start,end=target,requested_at=assessed-timedelta(seconds=2),received_at=assessed-timedelta(seconds=1),item_id=613)
    body=json.loads(bms_evidence(target-timedelta(seconds=20),soc=95));body['streamEpoch']=source['origin']['cohort']['source_epoch']
    endpoint=build_endpoint_source(rows=[(target-timedelta(seconds=2),json.dumps(body))],target_at=target,
        requested_at=assessed-timedelta(seconds=2),received_at=assessed-timedelta(seconds=1),item_id=512)
    return dict(hour_sources={'1':hour},endpoint_sources={'1':endpoint},assessed_at=assessed)


def test_shared_outcomes_preserve_real_predictions_units_and_replay(energy_case,monkeypatch):
    from household.shared_energy_outcomes import seal_shared_outcomes,replay_shared_outcomes
    c=energy_case;state,source=published(c,monkeypatch);args=observations(source)
    before={str(p):p.read_bytes() for p in c.c.store.rglob('*') if p.is_file()}
    def forbidden(*a,**kw):pytest.fail('shared outcome evaluated a forecast')
    monkeypatch.setattr(c.owner,'project',forbidden);monkeypatch.setattr('household_ac_load_model.project_load',forbidden)
    score=seal_shared_outcomes(store=c.c.store,state_id=state['state_id'],guard=lambda:None,**args)
    one=score['output']['by_horizon']['1'];assert one['soc']['status']==one['load']['status']=='scored'
    assert one['soc']['actual_soc_pct']==95 and one['load']['actual_known_ac_kwh']==pytest.approx(1)
    watts=source['origin']['by_horizon']['1']['load_mean_ac_w']
    assert one['load']['predictions_kwh']['learned_ac']==pytest.approx(watts/1000)
    assert one['soc']['predictions_soc_pct']==source['origin']['by_horizon']['1']['soc_predictions']
    assert score['output']['by_horizon']['6']['soc']['status']=='not_mature'
    assert score['output']['automatic_actuation'] is False and score['output']['causal_benefit_qualified'] is False
    assert replay_shared_outcomes(score,store=c.c.store,guard=lambda:None)==score
    wrong = deepcopy(score)
    del wrong['runtime_manifest']['openhab/scripts/household/state_pointer.py']
    wrong['receipt_sha256'] = identity({k:v for k,v in wrong.items() if k!='receipt_sha256'})
    with pytest.raises(ValueError, match='original shared scoring runtime'):
        replay_shared_outcomes(wrong, store=c.c.store, guard=lambda:None)
    assert before=={str(p):p.read_bytes() for p in c.c.store.rglob('*') if p.is_file()}


def test_missing_shared_outcomes_do_not_become_zero_errors(energy_case,monkeypatch):
    from household.shared_energy_outcomes import seal_shared_outcomes
    c=energy_case;state,source=published(c,monkeypatch);args=observations(source)
    args.update(hour_sources={},endpoint_sources={})
    score=seal_shared_outcomes(store=c.c.store,state_id=state['state_id'],guard=lambda:None,**args)
    row=score['output']['by_horizon']['1']
    assert row['soc']['status']==row['load']['status']=='pending_source'
    assert row['soc']['errors_soc_pct'] is None and row['load']['errors_kwh'] is None


@pytest.mark.parametrize('damage',['future_target','changed_forecast','changed_error','missing_confirmation'])
def test_changed_or_future_shared_score_inputs_are_refused(energy_case,monkeypatch,damage):
    from household.shared_energy_outcomes import seal_shared_outcomes,replay_shared_outcomes
    c=energy_case;state,source=published(c,monkeypatch);args=observations(source)
    score=seal_shared_outcomes(store=c.c.store,state_id=state['state_id'],guard=lambda:None,**args)
    if damage=='future_target':score['inputs']['endpoint_sources']['6']=deepcopy(args['endpoint_sources']['1'])
    elif damage=='changed_forecast':
        origin=score['inputs']['forecast_origin'];origin['preparation_id']='f'*64
        origin['origin_id']=identity({k:v for k,v in origin.items() if k!='origin_id'})
    elif damage=='changed_error':score['output']['by_horizon']['1']['soc']['errors_soc_pct']['calibrated_pv']+=1
    else:(c.c.store/'state-emissions'/(state['state_id']+'.json')).unlink()
    score['receipt_sha256']=identity({k:v for k,v in score.items() if k!='receipt_sha256'})
    with pytest.raises((ValueError,FileNotFoundError)):replay_shared_outcomes(score,store=c.c.store,guard=lambda:None)
