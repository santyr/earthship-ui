"""Catalog protection uses bounded local graphs without granting collection."""
import pytest
from household.codec import identity
from household.state_archive_catalog import protected_plan
from test_household_archive_catalog_pages import original
from test_household_archive_lifecycle import policy


def test_partitioned_catalog_plan_preserves_original_custody_and_lifetimes(original):
    catalog,directory=original
    options=dict(now='2026-11-04T00:00:00Z',lifecycle_policy=policy('2026-10-31T12:00:00+00:00'))
    expected=protected_plan(catalog,**options)
    actual=protected_plan(catalog,partition_rows=2,**options)
    for key in ('retained','collection_candidates','retained_bytes','candidate_bytes','roots_id',
                'confirmation_custody_pairs','lifecycle_assessment_id','lifecycle_policy_id'):
        assert actual[key]==expected[key]
    assert actual['catalog_id']==catalog['catalog_id']
    assert actual['max_local_plan_nodes']<=16384 and len(actual['plans'])>1
    assert not actual['execution_authorized'] and not actual['live_root_inventory_qualified']
    assert not actual['external_consumer_inventory_qualified'] and not actual['lifecycle_policy_operationally_selected']


@pytest.mark.parametrize('roots',[{'fit':['f'*64]},{'unknown':[]},{'fit':True},{'fit':[False]}])
def test_unresolved_or_invalid_roots_cannot_disappear_during_partitioning(original,roots):
    catalog,directory=original
    with pytest.raises(ValueError,match='roots'):
        protected_plan(catalog,now='2026-11-04T00:00:00Z',consumer_roots=roots,partition_rows=2)


@pytest.mark.parametrize('size',[False,0,4097,1.5])
def test_invalid_partition_size_refuses_before_catalog_io(original,size):
    catalog,directory=original
    def forbidden():pytest.fail('invalid partition request reached IO')
    with pytest.raises(ValueError,match='partition size'):
        protected_plan(catalog,now='2026-11-04T00:00:00Z',partition_rows=size,guard=forbidden)


def test_imports_force_smaller_partitions_without_enlarging_local_planner(monkeypatch):
    import household.state_archive_catalog as api
    from household.state_retention import plan_retention
    rows=[dict(id=identity({'node':i}),bytes=1,dependencies=[],retain_until=None) for i in range(24)]
    for i,row in enumerate(rows):row['dependencies']=[rows[(i+j)%24]['id'] for j in range(5,11)]
    roots={'fit':[rows[0]['id']]};now='2026-11-04T00:00:00Z'
    expected=plan_retention(rows,roots=roots,now=now)
    monkeypatch.setattr(api,'MAX_OBJECTS',8)
    actual=api._partitioned_catalog_plan(rows,roots=roots,now=now,catalog_id='a'*64,partition_rows=8,guard=lambda:None)
    assert actual['max_local_plan_nodes']<=8 and actual['catalog_partition_count']>3
    assert actual['retained']==expected['retained'] and actual['candidate_bytes']==0
    assert not actual['execution_authorized'] and not actual['filesystem_ownership_qualified']


def test_partition_count_remains_bounded_before_composition():
    from household.state_archive_catalog import _partitioned_catalog_plan
    rows=[dict(id=identity({'node':i}),bytes=1,dependencies=[],retain_until=None) for i in range(65)]
    with pytest.raises(ValueError,match='partition count budget'):
        _partitioned_catalog_plan(rows,roots={},now='2026-11-04T00:00:00Z',catalog_id='a'*64,partition_rows=1,guard=lambda:None)
