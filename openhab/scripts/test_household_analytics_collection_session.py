"""Live scope binding and disposable engine integration; no real authority."""
from copy import deepcopy
from hashlib import sha256
from contextlib import contextmanager
from datetime import timedelta
import pytest
from household.codec import canonical,loads,identity
from household.state_archive_catalog import capture,protected_plan
from household.state_analytics_collection_view import analytics_collection_session,AnalyticsCollectionSession
from household.state_reader_lease import publication_reader
from test_household_state_analytics_inventory import db,Database
from test_household_analytics_database_barrier import Connection as DrainConnection
from test_household_state_archive_analytics import evidence,write
from test_household_archive_collection import case
from test_household_archive_lifecycle import archive


@contextmanager
def opened(store,db,folder):
    connections=iter([DrainConnection(),db]);folder.mkdir(mode=0o700)
    def consume(page):write(folder/('page-%04d.json'%page['page']),canonical(page))
    with analytics_collection_session(store,lambda:next(connections),consume=consume) as session:
        path=folder/'CENSUS.json';write(path,canonical(session.census))
        yield session,path


def test_session_keeps_real_exclusion_and_returns_detached_dated_evidence(evidence,db):
    store,_,path=evidence
    with opened(store,db,path.parent/'live') as (session,census):
        saved=session.census;expected=deepcopy(saved);saved['page_sha256'].clear()
        assert session.census==expected
        with pytest.raises(BlockingIOError):
            with publication_reader(store):pytest.fail('owner exclusion lost')
        lease=session.owner_exclusion;lease.require(store/'publication.lock')
    assert db.closed and not expected['collection_authorized']
    for operation in [session.verify,lambda:session.census,lambda:session.owner_exclusion,lambda:lease.require(store/'publication.lock')]:
        with pytest.raises(ValueError,match='ended'):operation()
    with publication_reader(store):pass


def test_session_cannot_be_constructed_from_serialized_census(evidence):
    with pytest.raises(ValueError,match='acquired'):AnalyticsCollectionSession({},None)


def test_complete_held_nonempty_census_binds_every_original(evidence,db):
    store,_,path=evidence
    with opened(store,db,path.parent/'live') as (session,census):
        binding=session.bind_census(capture(store),census_path=census,census_sha256=sha256(census.read_bytes()).hexdigest())
        assert binding['census_rows']==33 and len(binding['page_bindings'])==3
        assert len(binding['roots']['analytics_publication'])==1
        assert not binding['collection_authorized'] and not binding['live_database_inventory_qualified']


def test_complete_empty_census_binds_without_inventing_a_page_or_authority(evidence,db):
    store,_,path=evidence;db.rows=[]
    with opened(store,db,path.parent/'live') as (session,census):
        binding=session.bind_census(capture(store),census_path=census,census_sha256=sha256(census.read_bytes()).hexdigest())
        assert binding['schema']=='earthship-analytics-census-root-binding/v2'
        assert binding['census_rows']==0 and binding['page_bindings']==[] and binding['census_pages_complete']
        assert binding['roots']=={'analytics_publication':[]} and len(binding['manifest_files'])==1
        assert not binding['collection_authorized'] and not binding['live_database_inventory_qualified']


@pytest.mark.parametrize('change',['time','identity','rows','complete','empty_pages'])
def test_stale_or_changed_census_cannot_borrow_current_session(evidence,db,change):
    store,_,path=evidence
    with opened(store,db,path.parent/'live') as (session,census):
        value=loads(census.read_bytes())
        if change=='time':value['snapshot_at']='2026-11-01T23:00:00+00:00'
        elif change=='identity':value['census_id']='a'*64
        elif change=='rows':value['rows']=0
        elif change=='complete':value['complete_source_metric_at_snapshot']=False
        else:value['page_sha256']=[]
        if change!='identity':value['census_id']=identity({k:v for k,v in value.items() if k!='census_id'})
        write(census,canonical(value))
        with pytest.raises(ValueError,match='same live session'):
            session.bind_census(capture(store),census_path=census,census_sha256=sha256(census.read_bytes()).hexdigest())


def test_database_roots_cannot_be_removed_from_even_a_self_qualified_plan(evidence,db):
    store,_,path=evidence
    with opened(store,db,path.parent/'live') as (session,census):
        catalog=capture(store);binding=session.bind_census(catalog,census_path=census,census_sha256=sha256(census.read_bytes()).hexdigest())
        plan=protected_plan(catalog,now=session.census['snapshot_at'],consumer_roots=binding['roots'])
        plan['analytics_census_binding_id']=binding['binding_id'];plan['retained']=[]
        from household.state_archive_collection import QUALIFICATIONS
        for key in QUALIFICATIONS:plan[key]=True
        plan['plan_id']=identity({k:v for k,v in plan.items() if k!='plan_id'})
        with pytest.raises(ValueError,match='analytics roots'):
            session.collect(catalog=catalog,binding=binding,plan=plan,object_ids=[],authorization_path=path.parent/'NO_APPROVAL',
                journal_root=path.parent/'NO_JOURNAL',verify_selection=lambda:pytest.fail('authority verifier reached'))
    assert not (path.parent/'NO_JOURNAL').exists()


def test_collection_under_empty_live_session_preserves_all_other_authority_gates(case):
    c=case;db=Database([],c.now)
    with opened(c.root,db,c.authorization.parent/'live') as (session,census):
        binding=session.bind_census(c.catalog,census_path=census,census_sha256=sha256(census.read_bytes()).hexdigest())
        # Actual complete roots are empty only for this disposable fake DB.
        # Production planner flags remain false; no real approval is created.
        plan=protected_plan(c.catalog,now=c.now.isoformat(),consumer_roots=binding['roots'],lifecycle_policy=c.configured)
        plan['analytics_census_binding_id']=binding['binding_id']
        plan['plan_id']=identity({k:v for k,v in plan.items() if k!='plan_id'})
        kwargs=dict(catalog=c.catalog,binding=binding,object_ids=c.ids,authorization_path=c.authorization,
            journal_root=c.journal,verify_selection=lambda:dict(c.expected),clock_now=lambda:c.now)
        with pytest.raises(ValueError,match='qualified authorized'):session.collect(plan=plan,**kwargs)
        assert not list(c.journal.iterdir())
        for key in c.engine.QUALIFICATIONS:plan[key]=True
        plan['plan_id']=identity({k:v for k,v in plan.items() if k!='plan_id'})
        for key in ('catalog_id','plan_id','roots_id'):c.approval[key]=plan[key]
        c.approval['authorization_id']=identity({k:v for k,v in c.approval.items() if k!='authorization_id'})
        write(c.authorization,canonical(c.approval))
        c.expected={k:c.approval[k] for k in ('catalog_id','plan_id','roots_id','authorization_id')}
        result=session.collect(plan=plan,**kwargs)
        assert result['status']=='committed' and set(result['collected_ids'])==set(c.ids)
    with pytest.raises(ValueError,match='ended'):session.collect(plan=plan,**kwargs)


def test_borrowed_session_owner_covers_additional_original_lock(case):
    c=case;lock=c.authorization.parent/'worker.lock';write(lock,b'');connections=iter([DrainConnection(),Database([],c.now)])
    with analytics_collection_session(c.root,lambda:next(connections),consume=lambda _:pytest.fail('empty page'),owner_locks=[lock]) as session:
        session.owner_exclusion.require(lock)
    with pytest.raises(ValueError,match='ended'):session.owner_exclusion


@pytest.mark.parametrize('change',['complete','boolean_count','pages','authority'])
def test_empty_census_binding_does_not_turn_failed_or_incomplete_inputs_into_no_roots(evidence,db,change):
    from household.state_archive_analytics_census import bind_census_roots
    store,_,path=evidence;db.rows=[]
    with opened(store,db,path.parent/'live') as (session,census):
        value=loads(census.read_bytes())
        if change=='complete':value['complete_source_metric_at_snapshot']=False
        elif change=='boolean_count':value['rows']=False
        elif change=='pages':value['page_sha256']=['a'*64]
        else:value['collection_authorized']=True
        value['census_id']=identity({k:v for k,v in value.items() if k!='census_id'})
        write(census,canonical(value))
        with pytest.raises(ValueError):bind_census_roots(capture(store),census_path=census,census_sha256=sha256(census.read_bytes()).hexdigest())
