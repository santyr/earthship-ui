"""Read-only SQLite consumer census and conservative shared-archive roots."""
from datetime import timedelta
import sqlite3
import pytest
from household.codec import canonical,identity
from household.state_fields import clock
from household.state_archive_catalog import capture as catalog_capture,protected_plan
from household.shared_weather_retention import capture_database,bind_census
from weather_learning.tests.test_shared_weather_queue import setup
from test_household_weather_lifecycle import custody,selected,serving


@pytest.fixture
def weather_queue(tmp_path,custody):
    queue,receipt,state=setup(tmp_path,custody);queue.register_shared(receipt['emission_id'])
    return queue,receipt,state


def test_query_only_complete_census_preserves_database_and_captures_all_scopes(weather_queue):
    queue,receipt,state=weather_queue;before=queue.db.read_bytes()
    census=capture_database(queue.db,now=receipt['confirmed_at'])
    assert census['tables']['shared_weather_emissions']==[dict(id=receipt['emission_id'],issue=receipt['production_issue_id'])]
    assert len(census['tables']['shared_weather_targets'])==len(receipt['score_rows'])
    assert census['consistent_snapshot_complete'] and census['read_only'] and not census['live_session_qualified']
    assert queue.db.read_bytes()==before


def test_retained_database_reference_protects_expired_receipt(weather_queue):
    queue,receipt,state=weather_queue;catalog=catalog_capture(queue.shared_store)
    now=(clock(receipt['confirmed_at'])+timedelta(days=1)).isoformat()
    census=capture_database(queue.db,now=now);proof=bind_census(census,catalog=catalog)
    row=next(r for r in catalog['objects'] if r['path']=='weather-emissions/'+receipt['emission_id']+'.json')
    assert proof['roots']['cross_store_dependency']==[row['id']]
    assert not proof['global_consumer_roots_qualified'] and not proof['execution_authorized']
    body=dict(schema='earthship-household-archive-lifecycle-policy/v1',created_at=receipt['confirmed_at'],rules=[dict(bucket='weather-emissions',schema=receipt['schema'],minimum_retention_seconds=60)])
    policy=dict(body,policy_id=identity(body))
    assert protected_plan(catalog,now=now,lifecycle_policy=policy)['collection_candidates']==[row['id']]
    plan=protected_plan(catalog,now=now,lifecycle_policy=policy,shared_weather_census=census)
    assert not plan['collection_candidates'] and plan['shared_weather_consumer_proof_id']==proof['proof_id']


@pytest.mark.parametrize('damage',['issue','orphan-target','wrong-row','orphan-attempt','orphan-score'])
def test_damaged_foreign_references_refuse_census_binding(weather_queue,damage):
    queue,receipt,state=weather_queue
    with queue.connect() as db:
        if damage=='issue':db.execute('UPDATE shared_weather_emissions SET issue=?',('a'*64,))
        elif damage=='orphan-target':db.execute('UPDATE shared_weather_targets SET emission=?',('b'*64,))
        elif damage=='wrong-row':db.execute('UPDATE shared_weather_targets SET row=?',('c'*64,))
        elif damage=='orphan-attempt':db.execute('INSERT INTO shared_weather_attempts VALUES(?,?,?,?)',('a'*64,'b'*64,receipt['confirmed_at'],'expired'))
        else:db.execute('INSERT INTO shared_weather_scores VALUES(?,?,?)',('a'*64,'b'*64,'{}'))
    census=capture_database(queue.db,now=receipt['confirmed_at'])
    with pytest.raises(ValueError):bind_census(census,catalog=catalog_capture(queue.shared_store))


def test_missing_database_never_gets_created(tmp_path):
    path=tmp_path/'absent.sqlite3'
    with pytest.raises((ValueError,FileNotFoundError)):capture_database(path,now='2026-11-06T00:00:00+00:00')
    assert not path.exists()


def test_table_and_row_bounds_are_explicit(weather_queue,monkeypatch):
    import household.shared_weather_retention as module
    queue,receipt,state=weather_queue;monkeypatch.setattr(module,'MAX_ROWS',0)
    with pytest.raises(ValueError,match='bounded'):capture_database(queue.db,now=receipt['confirmed_at'])


def test_new_shared_weather_table_cannot_be_silently_omitted(weather_queue):
    queue,receipt,state=weather_queue
    with queue.connect() as db:db.execute('CREATE TABLE shared_weather_future (id TEXT)')
    with pytest.raises(ValueError,match='registered'):capture_database(queue.db,now=receipt['confirmed_at'])


def test_sqlite_snapshot_stays_consistent_and_holds_no_later_lease(weather_queue):
    queue,receipt,state=weather_queue;census=capture_database(queue.db,now=receipt['confirmed_at'])
    with queue.connect() as db:db.execute('DELETE FROM shared_weather_targets')
    assert census['tables']['shared_weather_targets'] and not census['live_session_qualified']
    proof=bind_census(census,catalog=catalog_capture(queue.shared_store))
    assert proof['dated_snapshot_only'] and not proof['live_consumer_inventory_qualified']


def test_every_retained_score_scope_preserves_its_original(weather_queue):
    from household.shared_weather_queue import monitor_shared_weather
    from weather_learning.marginal_outcomes import temperature_observation
    from learning_fixtures import receipt as temperature_receipt,EPOCH
    queue,receipt,state=weather_queue;now=clock(receipt['confirmed_at']).replace(minute=0)+timedelta(hours=1,minutes=3)
    def read(work,assessed):
        at=clock(work['end'])
        return temperature_observation(temperature_receipt(at,celsius=12),target=at,acquired_at=now,sensor_epoch=EPOCH,observation_policy_sha256='c'*64)
    report=monitor_shared_weather(queue,now=now,observation_policy_sha256='c'*64,read_observation=read,limit=1,clock_now=lambda:now,guard=lambda:None)
    assert report['new_scores']==1
    with queue.connect() as db:
        key,body=db.execute('SELECT id,body FROM shared_weather_scores').fetchone()
        db.execute('INSERT INTO shared_weather_scores VALUES(?,?,?)',('d'*64,key,body))
    proof=bind_census(capture_database(queue.db,now=now.isoformat()),catalog=catalog_capture(queue.shared_store))
    assert proof['retained_score_revisions']==2 and len(proof['roots']['score'])==1
    assert len(proof['external_observation_references'])==2 and not proof['external_observation_custody_qualified']


def test_database_reference_with_no_targets_remains_a_dependency(weather_queue):
    queue,receipt,state=weather_queue
    with queue.connect() as db:db.execute('DELETE FROM shared_weather_targets')
    proof=bind_census(capture_database(queue.db,now=receipt['confirmed_at']),catalog=catalog_capture(queue.shared_store))
    assert proof['targets']==0 and len(proof['roots']['cross_store_dependency'])==1


def test_census_is_detached_before_callbacks_can_rewrite_it(weather_queue):
    queue,receipt,state=weather_queue;census=capture_database(queue.db,now=receipt['confirmed_at']);catalog=catalog_capture(queue.shared_store)
    expected=bind_census(census,catalog=catalog)
    def mutate():census['tables'].clear()
    assert bind_census(census,catalog=catalog,guard=mutate)==expected


def test_progress_guard_interrupts_before_returning_a_partial_census(weather_queue):
    queue,receipt,state=weather_queue;before=queue.db.read_bytes()
    def expired():raise TimeoutError('original reader deadline')
    with pytest.raises(TimeoutError):capture_database(queue.db,now=receipt['confirmed_at'],guard=expired)
    assert queue.db.read_bytes()==before


def test_recovery_discovery_protects_receipts_before_registration(weather_queue):
    from household.weather_originals import confirm_weather_publication
    queue,receipt,state=weather_queue;now=(clock(receipt['confirmed_at'])+timedelta(seconds=4)).isoformat()
    other=confirm_weather_publication(state,store=queue.shared_store,now=now,guard=lambda:None,maximum_store_bytes=16*1024**2)
    proof=bind_census(capture_database(queue.db,now=now),catalog=catalog_capture(queue.shared_store))
    assert proof['registered_emissions']==1 and len(proof['roots']['cross_store_dependency'])==2
    assert proof['recovery_discovery_emission_ids']==[other['emission_id']]
    assert proof['dated_discovery_namespace_complete'] and not proof['live_consumer_inventory_qualified']


def test_future_census_cannot_enter_an_earlier_protected_plan(weather_queue):
    queue,receipt,state=weather_queue;census=capture_database(queue.db,now=receipt['confirmed_at']);catalog=catalog_capture(queue.shared_store)
    def forbidden():pytest.fail('callback before census clock validation')
    with pytest.raises(ValueError,match='postdate'):
        protected_plan(catalog,now=(clock(receipt['confirmed_at'])-timedelta(seconds=1)).isoformat(),shared_weather_census=census,guard=forbidden)
