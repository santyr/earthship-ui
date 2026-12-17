"""Source-only activation derives a fresh proof without editing staged evidence."""
from pathlib import Path
import json
import pytest
from household_native_training import save,directory


def refresh():
    import household_native_source_upgrade as upgrade
    function=getattr(upgrade,'refresh_source_history',None)
    assert callable(function),'source activation must refresh normally advanced history indexes'
    return function


def case(tmp_path,monkeypatch):
    from test_native_history_retirement import mutable_history_case
    fixture=mutable_history_case(tmp_path,monkeypatch,'battery-outcomes')
    run=directory(tmp_path/'source-upgrade');original=run/'score-history-window.json';save(original,fixture.proof)
    return fixture,run,original


def test_source_activation_accepts_normal_index_advance_and_preserves_staged_proof(tmp_path,monkeypatch):
    fixture,run,original=case(tmp_path,monkeypatch);raw=original.read_bytes();fixture.advance()
    with pytest.raises(ValueError,match='dependency changed or missing'):
        fixture.history.revalidate(fixture.proof,now=fixture.now,guard=lambda:None)
    path=refresh()(run,assessed_at=fixture.now,guard=lambda:None)
    assert path.parent==run and path!=original and original.read_bytes()==raw
    proof=json.loads(path.read_bytes())
    assert proof['references']==fixture.proof['references'] and proof['retained']==fixture.proof['retained']
    assert proof['files'][str(fixture.index)]!=fixture.proof['files'][str(fixture.index)]
    assert fixture.history.revalidate(proof,now=fixture.now,guard=lambda:None)==proof


def test_source_activation_cannot_refresh_changed_immutable_history(tmp_path,monkeypatch):
    fixture,run,original=case(tmp_path,monkeypatch);raw=original.read_bytes();fixture.advance()
    fixture.plan.write_bytes(fixture.plan.read_bytes()+b' ')
    with pytest.raises(ValueError,match='auxiliary plan differs|dependency changed or missing'):
        refresh()(run,assessed_at=fixture.now,guard=lambda:None)
    assert original.read_bytes()==raw and list(run.iterdir())==[original]


def test_source_activation_without_history_proof_keeps_full_backlog_contract(tmp_path):
    from datetime import datetime,timezone
    assert refresh()(tmp_path,assessed_at=datetime.now(timezone.utc),guard=lambda:None) is None
    assert list(tmp_path.iterdir())==[]


def test_initial_source_history_guard_failure_cannot_publish_derived_proof(tmp_path,monkeypatch):
    fixture,run,original=case(tmp_path,monkeypatch);raw=original.read_bytes();error=ValueError('source selection changed')
    def guard():raise error
    with pytest.raises(ValueError) as caught:refresh()(run,assessed_at=fixture.now,guard=guard)
    assert caught.value is error and original.read_bytes()==raw and list(run.iterdir())==[original]


def test_source_history_refresh_refuses_new_dependency_on_retired_stage(tmp_path,monkeypatch):
    from household.codec import identity
    fixture,run,original=case(tmp_path,monkeypatch);raw=original.read_bytes()
    value=json.loads(fixture.binding.read_bytes());value.update(stage=fixture.refs[0]['stage'],
        deployment_sha256=fixture.refs[0]['deployment_sha256'],capture_sha256='f'*64)
    value['binding_sha256']=identity({k:v for k,v in value.items() if k!='binding_sha256'})
    save(fixture.binding.parent/('f'*64+'.native-serving-model-binding-v1.json'),value)
    with pytest.raises(ValueError,match='retired selection'):
        refresh()(run,assessed_at=fixture.now,guard=lambda:None)
    assert original.read_bytes()==raw and list(run.iterdir())==[original]


def test_source_history_refresh_detects_staged_proof_changed_during_refresh(tmp_path,monkeypatch):
    fixture,run,original=case(tmp_path,monkeypatch);normal=fixture.history.refresh
    def changed(*args,**kwargs):
        result=normal(*args,**kwargs);original.write_bytes(original.read_bytes()+b' ');return result
    monkeypatch.setattr(fixture.history,'refresh',changed)
    with pytest.raises(ValueError,match='staged source history proof changed'):
        refresh()(run,assessed_at=fixture.now,guard=lambda:None)
    assert list(run.iterdir())==[original]
