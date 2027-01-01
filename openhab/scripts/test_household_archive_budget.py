"""Explicit storage capability does not change installed/default budgets."""
from datetime import timedelta
import inspect
import os
import pytest
from household.state_storage import MAX_ARCHIVE_BYTES,MAX_OBJECTS,MAX_ARCHIVE_OBJECTS
from household.state_publication import publish_household_state,read_current
from household.state_monitoring import audit_state_archive
from household.state_confirmation_writer import confirm_committed_state,read_confirmed_state
from household.state_fields import clock
from test_household_state_publication import Publication


@pytest.mark.parametrize('maximum',[4*1024**3,8*1024**3,16*1024**3,32*1024**3,48*1024**3,80*1024**3,
                                    80*1024**3+1,112*1024**3,112*1024**3+1,160*1024**3])
def test_explicit_budget_keeps_defaults_and_finite_object_limit(tmp_path,maximum):
    assert MAX_ARCHIVE_BYTES==160*1024**3
    assert MAX_OBJECTS==16384 and MAX_ARCHIVE_OBJECTS==688128
    assert inspect.signature(publish_household_state).parameters['maximum_store_bytes'].default==16*1024**2
    state=Publication().state();now=clock(state['published_at'])+timedelta(seconds=1)
    publish_household_state(state,store=tmp_path,expected_current_id=None,guard=lambda:None,
        maximum_store_bytes=maximum,confirm_publication=True,clock_now=lambda:now)
    marker,original=read_confirmed_state(tmp_path,state['state_id'],guard=lambda:None)
    assert original==state and marker['confirmed_at']==now.isoformat()
    old=audit_state_archive(tmp_path,maximum_store_bytes=2*1024**3,now=now.isoformat())
    new=audit_state_archive(tmp_path,maximum_store_bytes=maximum,now=now.isoformat())
    assert old['used_bytes']==new['used_bytes'] and old['used_objects']==new['used_objects']
    assert new['maximum_objects']==old['maximum_objects']==688128
    assert new['remaining_bytes']-old['remaining_bytes']==maximum-2*1024**3
    assert read_current(tmp_path)==state


def test_retained_size_beyond_previous_quota_needs_explicit_allowance(tmp_path,monkeypatch):
    # Only synthesize the pre-existing charge. Leave the appended bytes and
    # compare-and-publish path, receipt, original and clock checks in place.
    from household import weather_originals
    inventory=weather_originals.archive_size
    previous=112*1024**3
    def charged(root,*,reserve=0):
        return previous+inventory(root,reserve=reserve)
    monkeypatch.setattr(weather_originals,'archive_size',charged)
    state=Publication().state()
    now=clock(state['published_at'])+timedelta(seconds=1)
    options=dict(store=tmp_path,expected_current_id=None,guard=lambda:None,
                 confirm_publication=True,clock_now=lambda:now)
    for limit in ({},{'maximum_store_bytes':previous}):
        with pytest.raises(ValueError,match='retention budget exhausted'):
            publish_household_state(state,**options,**limit)
        assert read_current(tmp_path) is None and inventory(tmp_path)==0
    publish_household_state(state,**options,maximum_store_bytes=160*1024**3)
    assert read_current(tmp_path)==state
    receipt,original=read_confirmed_state(tmp_path,state['state_id'],guard=lambda:None)
    assert original==state and receipt['confirmed_at']==now.isoformat()


def test_combined_packed_and_loose_limit_counts_append_at_boundary(tmp_path):
    from household.weather_originals import _check_packed_archive_limits
    args=dict(ordinary_objects=540672,packed_objects=147455)
    _check_packed_archive_limits(tmp_path,reserve=1,**args)
    with pytest.raises(ValueError,match='object-count budget exhausted'):
        _check_packed_archive_limits(tmp_path,reserve=2,**args)


@pytest.fixture
def quota_entries(tmp_path):
    # Keep the real count and independent inodes. Pytest keeps several whole
    # test directories, so remove only this fixture's artificial entries on
    # teardown. Avoid retaining hundreds of thousands of Paths at once.
    folders = [tmp_path / name for name in ('weather-blobs', 'weather-originals', 'advice-originals')]
    for folder in folders:
        folder.mkdir(mode=0o700)

    def populate(count):
        for index in range(count):
            folder = folders[index % len(folders)]
            name = f'{index:064x}.json'
            fd = os.open(folder / name, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600)
            os.close(fd)
        return folders

    yield populate
    for folder in folders:
        with os.scandir(folder) as entries:
            for entry in entries:
                os.unlink(entry.path)


def entry_count(folders):
    count = 0
    for folder in folders:
        with os.scandir(folder) as entries:
            count += sum(1 for _ in entries)
    return count


@pytest.mark.parametrize('count',[196608,344064,491520])
def test_publication_and_confirmation_cross_old_object_ceiling(tmp_path,count,quota_entries):
    folders=quota_entries(count)
    sample=next(folders[0].iterdir());before=sample.stat()
    state=Publication().state();now=clock(state['published_at'])+timedelta(seconds=1)
    publish_household_state(state,store=tmp_path,expected_current_id=None,
        guard=lambda:None,maximum_store_bytes=MAX_ARCHIVE_BYTES,
        confirm_publication=True,clock_now=lambda:now)
    marker,original=read_confirmed_state(tmp_path,state['state_id'],guard=lambda:None)
    assert original==read_current(tmp_path)==state
    assert marker['confirmed_at']==now.isoformat()
    assert entry_count(folders)==count and sample.read_bytes()==b''
    assert sample.stat().st_mtime_ns==before.st_mtime_ns
    report=audit_state_archive(tmp_path,maximum_store_bytes=MAX_ARCHIVE_BYTES,now=now.isoformat())
    assert report['used_objects']>count and report['remaining_objects']>0


def test_new_finite_object_ceiling_refuses_before_pointer(tmp_path,quota_entries):
    folders=quota_entries(688128)
    sample=next(folders[0].iterdir());before=sample.stat()
    state=Publication().state()
    with pytest.raises(ValueError,match='object-count budget exhausted'):
        publish_household_state(state,store=tmp_path,expected_current_id=None,
            guard=lambda:None,maximum_store_bytes=MAX_ARCHIVE_BYTES)
    assert read_current(tmp_path) is None
    assert entry_count(folders)==688128 and sample.read_bytes()==b''
    assert sample.stat().st_mtime_ns==before.st_mtime_ns


@pytest.mark.parametrize('maximum',[0,True,160*1024**3+1,32.0*1024**3])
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
