"""Explicit storage capability does not change installed/default budgets."""
from datetime import timedelta
import inspect
import pytest
from household.state_storage import MAX_ARCHIVE_BYTES,MAX_OBJECTS,MAX_ARCHIVE_OBJECTS
from household.state_publication import publish_household_state,read_current
from household.state_monitoring import audit_state_archive
from household.state_confirmation import confirm_committed_state,read_confirmed_state
from household.state_fields import clock
from test_household_state_publication import Publication


@pytest.mark.parametrize('maximum',[4*1024**3,8*1024**3,16*1024**3,32*1024**3,48*1024**3,80*1024**3])
def test_explicit_budget_keeps_defaults_and_finite_object_limit(tmp_path,maximum):
    assert MAX_ARCHIVE_BYTES==80*1024**3 and MAX_OBJECTS==16384 and MAX_ARCHIVE_OBJECTS==344064
    assert inspect.signature(publish_household_state).parameters['maximum_store_bytes'].default==16*1024**2
    state=Publication().state();now=clock(state['published_at'])+timedelta(seconds=1)
    publish_household_state(state,store=tmp_path,expected_current_id=None,guard=lambda:None,
        maximum_store_bytes=maximum,confirm_publication=True,clock_now=lambda:now)
    marker,original=read_confirmed_state(tmp_path,state['state_id'],guard=lambda:None)
    assert original==state and marker['confirmed_at']==now.isoformat()
    old=audit_state_archive(tmp_path,maximum_store_bytes=2*1024**3,now=now.isoformat())
    new=audit_state_archive(tmp_path,maximum_store_bytes=maximum,now=now.isoformat())
    assert old['used_bytes']==new['used_bytes'] and old['used_objects']==new['used_objects']
    assert new['maximum_objects']==old['maximum_objects']==344064
    assert new['remaining_bytes']-old['remaining_bytes']==maximum-2*1024**3
    assert read_current(tmp_path)==state


def _metadata_padding(root,count):
    # Quota-only synthetic entries; no claim that these empty files are replay
    # originals. The inventory admission path reads their metadata only.
    folders=[root/'weather-blobs',root/'weather-originals']
    for folder in folders:folder.mkdir(mode=0o700)
    for index in range(count):
        folder=folders[index%2]
        path=folder/(f'{index:064x}'+'.json');path.touch(mode=0o600)
    return folders


def test_publication_and_confirmation_cross_old_object_ceiling(tmp_path):
    folders=_metadata_padding(tmp_path,196608)
    sample=next(folders[0].iterdir());before=sample.stat()
    state=Publication().state();now=clock(state['published_at'])+timedelta(seconds=1)
    publish_household_state(state,store=tmp_path,expected_current_id=None,
        guard=lambda:None,maximum_store_bytes=MAX_ARCHIVE_BYTES,
        confirm_publication=True,clock_now=lambda:now)
    marker,original=read_confirmed_state(tmp_path,state['state_id'],guard=lambda:None)
    assert original==read_current(tmp_path)==state
    assert marker['confirmed_at']==now.isoformat()
    assert sum(len(list(f.iterdir())) for f in folders)==196608 and sample.read_bytes()==b''
    assert sample.stat().st_mtime_ns==before.st_mtime_ns
    report=audit_state_archive(tmp_path,maximum_store_bytes=MAX_ARCHIVE_BYTES,now=now.isoformat())
    assert report['used_objects']>196608 and report['remaining_objects']>0


def test_new_finite_object_ceiling_refuses_before_pointer(tmp_path):
    folders=_metadata_padding(tmp_path,344064)
    sample=next(folders[0].iterdir());before=sample.stat()
    state=Publication().state()
    with pytest.raises(ValueError,match='object-count budget exhausted'):
        publish_household_state(state,store=tmp_path,expected_current_id=None,
            guard=lambda:None,maximum_store_bytes=MAX_ARCHIVE_BYTES)
    assert read_current(tmp_path) is None
    assert sum(len(list(f.iterdir())) for f in folders)==344064 and sample.read_bytes()==b''
    assert sample.stat().st_mtime_ns==before.st_mtime_ns


@pytest.mark.parametrize('maximum',[0,True,80*1024**3+1,32.0*1024**3])
def test_outside_explicit_ceiling_cannot_publish_or_confirm(tmp_path,maximum):
    state=Publication().state();clock_now=lambda:clock(state['published_at'])
    with pytest.raises(ValueError,match='bounded'):
        publish_household_state(state,store=tmp_path,expected_current_id=None,guard=lambda:None,
            maximum_store_bytes=maximum)
    with pytest.raises(ValueError,match='bounded'):
        confirm_committed_state(tmp_path,state,clock_now=clock_now,guard=lambda:None,maximum_store_bytes=maximum)
    with pytest.raises(ValueError,match='bounded'):
        audit_state_archive(tmp_path,maximum_store_bytes=maximum,now=state['published_at'])
    assert not list(tmp_path.iterdir())
