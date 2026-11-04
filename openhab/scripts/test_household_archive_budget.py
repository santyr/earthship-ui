"""Explicit storage capability does not change installed/default budgets."""
from datetime import timedelta
import inspect
import pytest
from household.state_storage import MAX_ARCHIVE_BYTES,MAX_OBJECTS
from household.state_publication import publish_household_state,read_current
from household.state_monitoring import audit_state_archive
from household.state_confirmation import confirm_committed_state,read_confirmed_state
from household.state_fields import clock
from test_household_state_publication import Publication


def test_explicit_four_gib_budget_keeps_defaults_and_object_limit(tmp_path):
    assert MAX_ARCHIVE_BYTES==4*1024**3 and MAX_OBJECTS==16384
    assert inspect.signature(publish_household_state).parameters['maximum_store_bytes'].default==16*1024**2
    state=Publication().state();now=clock(state['published_at'])+timedelta(seconds=1)
    publish_household_state(state,store=tmp_path,expected_current_id=None,guard=lambda:None,
        maximum_store_bytes=MAX_ARCHIVE_BYTES,confirm_publication=True,clock_now=lambda:now)
    marker,original=read_confirmed_state(tmp_path,state['state_id'],guard=lambda:None)
    assert original==state and marker['confirmed_at']==now.isoformat()
    old=audit_state_archive(tmp_path,maximum_store_bytes=2*1024**3,now=now.isoformat())
    new=audit_state_archive(tmp_path,maximum_store_bytes=MAX_ARCHIVE_BYTES,now=now.isoformat())
    assert old['used_bytes']==new['used_bytes'] and old['used_objects']==new['used_objects']
    assert new['maximum_objects']==old['maximum_objects']==16384
    assert new['remaining_bytes']-old['remaining_bytes']==2*1024**3
    assert read_current(tmp_path)==state


@pytest.mark.parametrize('maximum',[0,True,4*1024**3+1,4.0*1024**3])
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
