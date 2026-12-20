"""Advice keeps the common forecast, original preferences and commit clocks."""
from datetime import datetime,timedelta
from types import SimpleNamespace
import json
import pytest
from household.forecast_graph import ForecastOpportunity
from household.source_handoff_worker import ForecastIntakePreparation,_advised_state,_advice_policy
from household.state_publication import assemble_household_state,publish_household_state,read_current
from household.state_advice_originals import read_confirmed_advice
from household.advisories import coordinate_advice
from test_household_state_baseline_scenarios import arguments,NOW


@pytest.fixture
def case(tmp_path,monkeypatch):
    args=arguments();store=tmp_path/'shared'
    preferences=tmp_path/'advice-provisional-preferences.json'
    preferences.write_text(json.dumps(dict(schema='earthship-provisional-advice-preferences/v1',enabled=True,
        comfort_min_f=70,comfort_max_f=76,timezone='America/Denver')));preferences.chmod(0o600)
    now=[datetime.fromisoformat(NOW.replace('Z','+00:00'))]
    physical=assemble_household_state(snapshot=args['snapshot'],forecast=None,advisories=None,history={},
        applicability={},previous_state=None,now=NOW)
    publish_household_state(physical,store=store,expected_current_id=None,guard=lambda:None)
    # Isolate numerical custody here; genuine independent kernels and retained
    # originals are exercised by the common weather/thermal integration tests.
    monkeypatch.setattr('household.forecast_originals._identified_draft',lambda value,bundle:bundle)
    import household.state_publication as publication
    commit=publication.publish_household_state
    def publish(state,**kw):
        kw.pop('forecast_evidence',None)
        return commit(state,**kw)
    monkeypatch.setattr(publication,'publish_household_state',publish)
    def session(enabled=True):
        s=ForecastIntakePreparation(publication_owner=ForecastOpportunity(clock=lambda:now[0],guard=lambda:None),
            clock_now=lambda:now[0],baseline_advice=enabled)
        s._qualified=SimpleNamespace(verify=lambda:None);s._prepared={};s._bundle=args['forecast_bundle'];s._capture=(None,)
        s._selections=dict(weather_owner=None,component_owner=None)
        return s
    return SimpleNamespace(store=store,physical=physical,preferences=preferences,now=now,session=session,args=args)


@pytest.mark.parametrize('enabled',[False,True])
def test_common_publication_reuses_advice_and_confirms_originals(case,enabled):
    s=case.session(enabled)
    state=s.publish(physical_state=case.physical,store=case.store,maximum_store_bytes=16*1024**2)
    marker,report=read_confirmed_advice(case.store,state['state_id'])
    policy,_,_=_advice_policy(case.store,now=report['evaluated_at'])
    assert report==coordinate_advice(snapshot=case.physical['snapshot'],forecast_bundle=case.args['forecast_bundle'],
        candidate_scenarios=[],capability_registry={},policy=policy,previous_report=None,now=report['evaluated_at'],
        baseline_thermal_enabled=enabled)
    assert ('retained_baseline_comfort_comparison' in report['reasons']) is enabled
    assert marker['issued'] and report['automatic_actuation'] is False


def test_recovered_advice_keeps_original_clocks_and_policy(case,monkeypatch):
    import household.state_publication as publication
    class Interrupted(BaseException):pass
    def stop(source,target):raise Interrupted()
    s=case.session()
    with monkeypatch.context() as patch:
        patch.setattr(publication.os,'replace',stop)
        with pytest.raises(Interrupted):s.publish(physical_state=case.physical,store=case.store,maximum_store_bytes=16*1024**2)
    candidate=s._candidate_state
    assert candidate is not None and read_current(case.store)==case.physical
    case.now[0]+=timedelta(seconds=3)
    state=s.publish(physical_state=case.physical,store=case.store,maximum_store_bytes=16*1024**2)
    assert state==candidate and datetime.fromisoformat(state['advisories']['evaluated_at'])==case.now[0]-timedelta(seconds=3)
    assert read_confirmed_advice(case.store,state['state_id'])[1]==state['advisories']


def test_changed_policy_refuses_recovered_advice(case,monkeypatch):
    s=case.session();state=s.publish(physical_state=case.physical,store=case.store,maximum_store_bytes=16*1024**2)
    # Restore the actual physical root to exercise only the policy recheck on
    # this software fixture; this never touches an operational store.
    (case.store/'current.json').write_bytes((case.store/'objects'/(case.physical['state_id']+'.json')).read_bytes())
    case.preferences.write_text(case.preferences.read_text().replace('70','69'))
    with pytest.raises(ValueError,match='policy changed'):
        s.publish(physical_state=case.physical,store=case.store,maximum_store_bytes=16*1024**2)
    assert read_current(case.store)==case.physical


def test_physical_report_preserves_preceding_outlook(case):
    policy,_,_=_advice_policy(case.store,now=NOW)
    state=_advised_state(snapshot=case.physical['snapshot'],forecast=case.args['forecast_bundle'],history={},
        previous_state=case.physical,now=NOW,policy=policy,baseline_advice=True)
    next_state=_advised_state(snapshot=state['snapshot'],forecast=state['forecast'],history={},
        previous_state=state,now=NOW,policy=policy,baseline_advice=True)
    expected=coordinate_advice(snapshot=state['snapshot'],forecast_bundle=state['forecast'],candidate_scenarios=[],
        capability_registry={},policy=policy,previous_report=state['advisories'],now=NOW,baseline_thermal_enabled=True)
    assert next_state['advisories']==expected


def test_policy_change_during_assembly_cannot_advance_pointer(case,monkeypatch):
    import household.advisories as advice
    real=advice.coordinate_advice
    def changed(**kw):
        report=real(**kw)
        case.preferences.write_bytes(case.preferences.read_bytes()+b'\n')
        return report
    monkeypatch.setattr(advice,'coordinate_advice',changed)
    with pytest.raises(ValueError,match='policy source changed'):
        case.session().publish(physical_state=case.physical,store=case.store,maximum_store_bytes=16*1024**2)
    assert read_current(case.store)==case.physical
