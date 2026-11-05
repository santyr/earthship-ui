"""Writer rollback preserves observation custody and the shared quota boundary."""
from copy import deepcopy
from pathlib import Path
import pytest
from household_native_handoff import _require_shared_storage_compatibility as check
from weather_learning.production_pv_runtime import runtime_manifest

MARKER='openhab/scripts/household/observation_originals.py'


def records(root):
    family={'shared_state_store':str(root)}
    current={'source_manifest':runtime_manifest()}
    old={'source_manifest':{}}
    return family,current,old


def test_legacy_namespace_does_not_require_observation_upgrade(tmp_path):
    family,_,old=records(tmp_path)
    check(family,family,old,old,guard=lambda:None)
    assert list(tmp_path.iterdir())==[]


@pytest.mark.parametrize('replacement',[None,'other'])
def test_existing_store_cannot_be_removed_or_redirected(tmp_path,replacement):
    family,current,old=records(tmp_path)
    target={} if replacement is None else {'shared_state_store':str(tmp_path/'other')}
    with pytest.raises(ValueError,match='preserve the existing shared'):
        check(target,family,current,old,guard=lambda:None)
    assert list(tmp_path.iterdir())==[]


@pytest.mark.parametrize('name',[
    'observation-originals','observation-capture-ready.json','observation-capture-request.json'])
@pytest.mark.parametrize('kind',['present','broken_link'])
def test_observation_namespace_refuses_old_writer_without_parsing_or_repair(tmp_path,name,kind):
    family,_,old=records(tmp_path)
    path=tmp_path/name
    if kind=='broken_link':path.symlink_to(tmp_path/'missing')
    elif name=='observation-originals':path.mkdir()
    else:path.write_bytes(b'interrupted metadata is still protected')
    signature=path.lstat()
    with pytest.raises(ValueError,match='qualified compatible component writer'):
        check(family,family,old,old,guard=lambda:None)
    assert path.lstat()==signature


def test_preceding_observation_source_requires_compatible_target_before_first_write(tmp_path):
    family,current,old=records(tmp_path)
    assert MARKER in current['source_manifest']
    with pytest.raises(ValueError,match='qualified compatible component writer'):
        check(family,family,old,current,guard=lambda:None)
    assert list(tmp_path.iterdir())==[]


@pytest.mark.parametrize('name',[
    'household/state_publication.py','household/weather_originals.py',
    'household/observation_originals.py','household/observation_ready.py',
    'household/state_storage.py','component_household_worker.py'])
def test_storage_capability_is_exact_source_not_module_presence(tmp_path,name):
    family,current,_=records(tmp_path)
    altered=deepcopy(current)
    altered['source_manifest']['openhab/scripts/'+name]='0'*64
    with pytest.raises(ValueError,match='qualified compatible component writer'):
        check(family,family,altered,current,guard=lambda:None)


def test_qualified_target_preserves_pending_metadata_and_original_bytes(tmp_path):
    family,current,_=records(tmp_path)
    (tmp_path/'observation-originals').mkdir()
    path=tmp_path/'observation-capture-request.json';path.write_bytes(b'pending')
    before=path.stat();guards=[]
    check(family,family,current,current,guard=lambda:guards.append(True))
    assert guards==[True,True] and path.read_bytes()==b'pending' and path.stat()==before


def test_current_observation_declaration_requires_support_even_if_marker_directory_is_missing(tmp_path):
    from test_household_observation_publication import fixture,publish
    _,_,ref,state=fixture(tmp_path);publish(tmp_path,state,ref)
    bucket=tmp_path/'observation-originals'
    for path in bucket.iterdir():path.unlink()
    bucket.rmdir()
    family,_,old=records(tmp_path)
    with pytest.raises(ValueError,match='qualified compatible component writer'):
        check(family,family,old,old,guard=lambda:None)
    assert not bucket.exists()


def test_final_owner_guard_cannot_be_skipped(tmp_path):
    family,current,_=records(tmp_path);calls=[]
    def guard():
        calls.append(True)
        if len(calls)==2:raise TimeoutError('owner changed')
    with pytest.raises(TimeoutError,match='owner changed'):
        check(family,family,current,current,guard=guard)


def test_handoff_preparation_and_readback_enforce_storage_gate(tmp_path,monkeypatch):
    from test_household_native_handoff import fixture
    module,_,previous,family,out,_=fixture(tmp_path,monkeypatch)
    calls=[]
    def checked(*args,**kwargs):calls.append(True);return check(*args,**kwargs)
    monkeypatch.setattr(module,'_require_shared_storage_compatibility',checked)
    module.prepare(family,previous_forecast_stage=previous,previous_score_stage=previous,
        output=out,guard=lambda:None)
    assert calls
    calls.clear();module.verify(out,guard=lambda:None)
    assert calls
    def incompatible(*args,**kwargs):raise ValueError('storage contract changed')
    monkeypatch.setattr(module,'_require_shared_storage_compatibility',incompatible)
    with pytest.raises(ValueError,match='storage contract changed'):
        module.verify(out,guard=lambda:None)


def test_storage_refusal_precedes_handoff_output(tmp_path,monkeypatch):
    from test_household_native_handoff import fixture
    module,_,previous,family,out,_=fixture(tmp_path,monkeypatch)
    def incompatible(*args,**kwargs):raise ValueError('storage contract changed')
    monkeypatch.setattr(module,'_require_shared_storage_compatibility',incompatible)
    with pytest.raises(ValueError,match='storage contract changed'):
        module.prepare(family,previous_forecast_stage=previous,previous_score_stage=previous,
            output=out,guard=lambda:None)
    assert not out.exists()
