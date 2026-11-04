import pytest
from household.state_reader_lease import publication_reader, publication_exclusive
from household.state_analytics_collection_view import analytics_collection_view
from test_household_state_reader_lease import store
from test_household_state_analytics_inventory import db
from test_household_state_archive_analytics import evidence
from test_household_analytics_database_barrier import Connection as DrainConnection


def refused(context):
    with pytest.raises(BlockingIOError):
        with context: pytest.fail('exclusive coordination bypassed')


def test_database_snapshot_begins_after_exclusion_and_lock_spans_caller_work(store,db):
    pages=[];drain=DrainConnection();connections=iter([drain,db])
    def factory():
        refused(publication_reader(store));refused(publication_exclusive(store))
        result=next(connections)
        if result is db:assert drain.closed
        return result
    def consume(page):
        refused(publication_reader(store));pages.append(page)
    with analytics_collection_view(store,factory,consume=consume) as census:
        assert census['rows']==33 and db.closed
        assert not census['collection_authorized']
        refused(publication_reader(store));refused(publication_exclusive(store))
    with publication_reader(store): pass
    assert len(pages)==3 and drain.closed


def test_active_analytics_reader_prevents_database_snapshot_creation(store):
    with publication_reader(store):
        with pytest.raises(BlockingIOError):
            with analytics_collection_view(store,lambda:pytest.fail('database opened before exclusion'),consume=lambda _:None):
                pytest.fail('collector admitted')


@pytest.mark.parametrize('failure',['factory','page','consumer','deadline'])
def test_failure_releases_exclusion_and_closes_database(store,db,failure):
    expired=False;drain=DrainConnection();connections=iter([drain,db])
    def factory():
        if failure=='factory':raise RuntimeError('factory')
        return next(connections)
    def consume(page):
        if failure=='page':raise RuntimeError('page')
    def guard():
        if expired:raise RuntimeError('deadline')
    with pytest.raises(RuntimeError):
        with analytics_collection_view(store,factory,consume=consume,guard=guard):
            if failure=='consumer':raise RuntimeError('consumer')
            if failure=='deadline':expired=True
    assert failure=='factory' or db.closed
    with publication_reader(store):pass


def test_server_commit_in_flight_refuses_before_snapshot_and_releases_file_owner(store):
    drain=DrainConnection();drain.available=False;calls=[]
    def factory():
        calls.append(1);assert len(calls)==1,'census opened before server completion'
        return drain
    with pytest.raises(ValueError,match='in flight'):
        with analytics_collection_view(store,factory,consume=lambda _:pytest.fail('census page produced')):
            pytest.fail('server transaction bypassed')
    assert drain.closed
    with publication_reader(store):pass
