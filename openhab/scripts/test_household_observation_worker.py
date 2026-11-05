"""Real disposable archive/history/policy transactions; no production services."""
from datetime import datetime,timezone
from pathlib import Path
import pytest
from household.observation_worker import consume
from household.state_publication import read_current,assemble_household_state,publish_household_state
from household.codec import canonical
from test_household_observation_publication import fixture,files
from test_household_power_snapshot import RUNTIME

now=lambda:datetime.now(timezone.utc)


def setup(tmp_path,monkeypatch,with_forecast=True):
    import household.forecast_graph as graph
    def forbidden(*a,**kw):pytest.fail('observation consumption invoked a numerical graph')
    monkeypatch.setattr(graph,'evaluate_forecast_products',forbidden)
    root=tmp_path/'store'
    previous,update,retention,_=fixture(root,with_forecast=with_forecast)
    return root,previous,update,retention


def run(root,retention,**changes):
    return consume(**{**dict(store=root,retention=retention,runtime_manifest=RUNTIME,
        producer_revision='c'*40,history_store=root.parent/'history',baseline_advice=False,
        clock_now=now,guard=lambda:None),**changes})


def test_consumption_records_real_history_and_exact_forecast_with_original_advice(tmp_path,monkeypatch):
    from household.state_advice_originals import read_confirmed_advice
    root,previous,update,retention=setup(tmp_path,monkeypatch)
    result=run(root,retention);state=read_current(root)
    assert result['status']=='observation_published' and result['production_states_written']
    assert result['history_available'] and result['history_recorded'] and state['history']
    assert result['models_executed'] is result['forecast_reissued'] is result['automatic_actuation'] is False
    assert canonical(state['forecast'])==canonical(previous['forecast'])
    assert state['snapshot']==update.to_dict()['snapshot']
    assert result['shared_state']['publication_retention_status']=='CONFIRMED'
    marker,advice=read_confirmed_advice(root,state['state_id'])
    assert marker['issued'] and advice==state['advisories']
    assert advice['bundle_id']==previous['forecast']['bundle_id']
    assert 'forecast_expired' in advice['reasons']
    assert advice['suggestions']==[]


def test_snapshot_without_forecast_needs_no_advice(tmp_path,monkeypatch):
    root,previous,update,retention=setup(tmp_path,monkeypatch,with_forecast=False)
    result=run(root,retention,history_store=None)
    state=read_current(root)
    assert state['forecast'] is state['advisories'] is None
    assert state['previous_state_id']==previous['state_id']
    assert result['history_available'] is False


def test_committed_retry_skips_history_and_advice_and_preserves_all_bytes(tmp_path,monkeypatch):
    root,_,_,retention=setup(tmp_path,monkeypatch)
    run(root,retention);before=files(tmp_path)
    import household.action_history as history
    import household.advisories as advice
    def forbidden(*a,**kw):pytest.fail('committed observation was interpreted twice')
    monkeypatch.setattr(history,'record_snapshot_facts',forbidden)
    monkeypatch.setattr(advice,'coordinate_advice',forbidden)
    result=run(root,retention)
    assert result['status']=='observation_already_published'
    assert result['production_states_written'] is result['history_recorded'] is False
    assert files(tmp_path)==before


def test_retry_after_same_snapshot_continuation_does_not_revert_root(tmp_path,monkeypatch):
    root,_,_,retention=setup(tmp_path,monkeypatch)
    run(root,retention);current=read_current(root)
    next_state=assemble_household_state(snapshot=current['snapshot'],forecast=current['forecast'],
        advisories=None,history=current['history'],applicability={},previous_state=current,
        now=now().isoformat(),producer_revision='d'*40)
    publish_household_state(next_state,store=root,expected_current_id=current['state_id'],guard=lambda:None)
    result=run(root,retention)
    assert result['state_id']==next_state['state_id'] and read_current(root)==next_state
    assert not result['production_states_written']


@pytest.mark.parametrize('change',[dict(runtime_manifest={'other.py':'e'*64}),dict(producer_revision='d'*40)])
def test_wrong_selected_runtime_or_producer_refuses_before_history(tmp_path,monkeypatch,change):
    root,previous,_,retention=setup(tmp_path,monkeypatch);before=files(tmp_path)
    with pytest.raises(ValueError):run(root,retention,**change)
    assert read_current(root)==previous and files(tmp_path)==before


def test_changed_predecessor_refuses_before_history(tmp_path,monkeypatch):
    root,previous,_,retention=setup(tmp_path,monkeypatch)
    next_state=assemble_household_state(snapshot=previous['snapshot'],forecast=previous['forecast'],
        advisories=None,history={},applicability={},previous_state=previous,now=now().isoformat())
    publish_household_state(next_state,store=root,expected_current_id=previous['state_id'],guard=lambda:None)
    before=files(tmp_path)
    with pytest.raises(ValueError,match='preceding state'):run(root,retention)
    assert files(tmp_path)==before


@pytest.mark.parametrize('failure',[ValueError,TimeoutError])
def test_existing_owner_guard_refusal_prevents_any_write(tmp_path,monkeypatch,failure):
    root,previous,_,retention=setup(tmp_path,monkeypatch);before=files(tmp_path)
    def refuse():raise failure('selected source/resource opportunity lost')
    with pytest.raises(failure):run(root,retention,guard=refuse)
    assert files(tmp_path)==before and read_current(root)==previous


def test_source_change_during_advice_refuses_pointer_but_keeps_truthful_history(tmp_path,monkeypatch):
    root,previous,_,retention=setup(tmp_path,monkeypatch)
    import household.advisories as advice
    real=advice.coordinate_advice;changed=[]
    def coordinate(**kwargs):
        result=real(**kwargs);changed.append(True);return result
    def guard():
        if changed:raise ValueError('selected source changed')
    monkeypatch.setattr(advice,'coordinate_advice',coordinate)
    with pytest.raises(ValueError,match='selected source changed'):run(root,retention,guard=guard)
    assert read_current(root)==previous and files(tmp_path/'history')


def test_policy_change_during_advice_refuses_publication(tmp_path,monkeypatch):
    root,previous,_,retention=setup(tmp_path,monkeypatch)
    preferences=root.parent/'advice-provisional-preferences.json'
    preferences.write_bytes(b'{"schema":"earthship-provisional-advice-preferences/v1","enabled":true,"comfort_min_f":70,"comfort_max_f":76,"timezone":"America/Denver"}')
    preferences.chmod(0o600)
    import household.advisories as advice
    real=advice.coordinate_advice
    def coordinate(**kwargs):
        result=real(**kwargs);preferences.write_bytes(b'{}');return result
    monkeypatch.setattr(advice,'coordinate_advice',coordinate)
    with pytest.raises(ValueError):run(root,retention)
    assert read_current(root)==previous


def test_history_failure_is_explicit_and_does_not_suppress_facts(tmp_path,monkeypatch):
    root,_,_,retention=setup(tmp_path,monkeypatch)
    import household.action_history as history
    def fail(*a,**kw):raise OSError('history unavailable')
    monkeypatch.setattr(history,'record_snapshot_facts',fail)
    result=run(root,retention)
    assert result['status']=='observation_published' and not result['history_available']
    assert result['history_ingestion']=='failed'
    assert read_current(root)['history']=={}


def test_confirmation_failure_is_separate_from_committed_pointer(tmp_path,monkeypatch):
    root,_,_,retention=setup(tmp_path,monkeypatch)
    import household.state_confirmation as confirmation
    def fail(*a,**kw):raise OSError('confirmation unavailable')
    monkeypatch.setattr(confirmation,'confirm_committed_state',fail)
    result=run(root,retention)
    assert result['status']=='observation_published' and result['production_states_written']
    assert read_current(root)['state_id']==result['state_id']
    assert result['shared_state']['publication_retention_status']=='FAILED_AFTER_PUBLICATION'


def test_quota_failure_keeps_previous_root(tmp_path,monkeypatch):
    root,previous,_,retention=setup(tmp_path,monkeypatch)
    with pytest.raises(ValueError,match='budget'):run(root,retention,maximum_store_bytes=1)
    assert read_current(root)==previous


def test_missing_original_refuses_without_interpreting_history(tmp_path,monkeypatch):
    root,previous,_,retention=setup(tmp_path,monkeypatch)
    (root/'weather-blobs'/(retention['blob_sha256']+'.json')).unlink()
    with pytest.raises(FileNotFoundError):run(root,retention)
    assert read_current(root)==previous and not (tmp_path/'history').exists()


def test_predecessor_change_during_advice_keeps_winning_root(tmp_path,monkeypatch):
    root,previous,_,retention=setup(tmp_path,monkeypatch)
    import household.advisories as advice
    real=advice.coordinate_advice;winner=[]
    def coordinate(**kwargs):
        result=real(**kwargs)
        state=assemble_household_state(snapshot=previous['snapshot'],forecast=previous['forecast'],
            advisories=None,history={},applicability={},previous_state=previous,now=now().isoformat())
        publish_household_state(state,store=root,expected_current_id=previous['state_id'],guard=lambda:None)
        winner.append(state);return result
    monkeypatch.setattr(advice,'coordinate_advice',coordinate)
    with pytest.raises(ValueError,match='predecessor'):run(root,retention)
    assert read_current(root)==winner[0]


@pytest.mark.parametrize('after_pointer',[False,True])
def test_real_process_interruption_recovers_without_duplicate_history(tmp_path,monkeypatch,after_pointer):
    import subprocess,sys,json
    root,previous,_,retention=setup(tmp_path,monkeypatch)
    script='''
import sys,json,os
from pathlib import Path
from datetime import datetime,timezone
import household.state_publication as publication
from household.observation_worker import consume
after=json.loads(sys.argv[3])
if after:
 real=publication.os.replace
 def replace(src,dst):
  result=real(src,dst)
  if Path(dst).name=='current.json':os._exit(74)
  return result
 publication.os.replace=replace
else:
 real=publication._write
 def write(path,raw):
  result=real(path,raw)
  if path.name.startswith('.state-'):os._exit(73)
  return result
 publication._write=write
root=Path(sys.argv[1])
consume(store=root,retention=json.loads(sys.argv[2]),runtime_manifest={'fixture.py':'d'*64},
 producer_revision='c'*40,history_store=root.parent/'history',baseline_advice=False,
 clock_now=lambda:datetime.now(timezone.utc),guard=lambda:None)
'''
    child=subprocess.run([sys.executable,'-B','-c',script,str(root),__import__('json').dumps(retention),
        json.dumps(after_pointer)],capture_output=True,timeout=20)
    assert child.returncode==(74 if after_pointer else 73),child.stderr.decode()
    history=files(tmp_path/'history');assert history
    if after_pointer:assert read_current(root)['snapshot']['snapshot_id']!=previous['snapshot']['snapshot_id']
    else:assert read_current(root)==previous
    result=run(root,retention)
    assert result['status']==('observation_already_published' if after_pointer else 'observation_published')
    assert result['shared_state']['publication_retention_status']=='CONFIRMED'
    assert files(tmp_path/'history')==history


def test_first_publication_in_empty_archive(tmp_path,monkeypatch):
    from test_household_observation_update import prepare
    from household.observation_update_storage import retain_observation_update
    root=tmp_path/'store';update=prepare(expected_previous_state_id=None)
    retention=retain_observation_update(update,store=root,clock_now=now,guard=lambda:None)
    result=run(root,retention)
    assert result['status']=='observation_published'
    state=read_current(root)
    assert state['previous_state_id'] is None and state['forecast'] is None
    assert state['snapshot']==update.to_dict()['snapshot']


@pytest.mark.parametrize('failure',[False,True])
def test_uncollected_history_keeps_preceding_references(tmp_path,monkeypatch,failure):
    from test_household_observation_update import prepare
    from household.observation_update_storage import retain_observation_update
    from household.state_history import HistoryStore
    import household.action_history as history
    root,previous,update,_=setup(tmp_path,monkeypatch,with_forecast=False)
    references=history.record_snapshot_facts(update.to_dict()['snapshot'],store=HistoryStore(tmp_path/'history'),
        available_at=now().isoformat(),guard=lambda:None)['references']
    assert references
    state=assemble_household_state(snapshot=previous['snapshot'],forecast=None,advisories=None,
        history=references,applicability={},previous_state=previous,now=now().isoformat())
    publish_household_state(state,store=root,expected_current_id=previous['state_id'],guard=lambda:None)
    update=prepare(expected_previous_state_id=state['state_id'])
    retention=retain_observation_update(update,store=root,clock_now=now,guard=lambda:None)
    if failure:
        def fail(*a,**kw):raise OSError('history unavailable')
        monkeypatch.setattr(history,'record_snapshot_facts',fail)
    result=run(root,retention,history_store=tmp_path/'history' if failure else None)
    assert read_current(root)['history']==references
    assert result['history_available'] and not result['history_recorded']
    assert result['history_ingestion']==('failed' if failure else 'not_requested')
