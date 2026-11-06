"""Payload lifetime assignments preserve dependency and consumer protection."""
import pytest
from household.state_archive_catalog import protected_plan
from household.state_archive_lifecycle import assess_lifecycle
from test_household_blob_lifecycle import original,segments


@pytest.mark.parametrize('version',[1,2,3])
def test_complete_blob_segments_match_protected_planning(tmp_path,monkeypatch,version):
    c,catalog,_,policy,now=original(tmp_path,monkeypatch,version)
    index,parts=segments(catalog,policy,now)
    direct=protected_plan(catalog,now=now,lifecycle_policy=policy)
    assembled=protected_plan(catalog,now=now,lifecycle_policy=policy,
        lifecycle_segments=dict(index=index,segments=list(reversed(parts))))
    assert assembled==direct
    assigned=assess_lifecycle(catalog,policy=policy,now=now)['assignments'][0]['object_id']
    assert direct['collection_candidates']==[assigned]
    assert direct['candidate_bytes']==next(r['bytes'] for r in catalog['objects'] if r['id']==assigned)
    assert not direct['execution_authorized'] and not direct['lifecycle_qualified']
    assert not direct['lifecycle_policy_operationally_selected'] and not direct['live_root_inventory_qualified']


def test_retained_consumer_protects_blob_after_demonstration_lifetime(tmp_path,monkeypatch):
    _,catalog,_,policy,now=original(tmp_path,monkeypatch)
    index,parts=segments(catalog,policy,now)
    assigned=assess_lifecycle(catalog,policy=policy,now=now)['assignments'][0]['object_id']
    result=protected_plan(catalog,now=now,lifecycle_policy=policy,
        consumer_roots={'rollback':[assigned]},lifecycle_segments=dict(index=index,segments=parts))
    assert result['collection_candidates']==[] and assigned in result['retained']
    assert not result['execution_authorized']
