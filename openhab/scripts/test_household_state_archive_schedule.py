from hashlib import sha256
from datetime import timedelta
import pytest
from household.codec import canonical,loads
from household.multiday_schedule import run
from household.state_archive_schedule import bind_candidate_schedule,protected_schedule_plan
from household.state_fields import clock
from test_household_multiday_schedule import scheduled


def bind(args,data):
    path=args['owner_store']/'outcomes/multiday-index.json'
    return bind_candidate_schedule(owner_store=args['owner_store'],index_sha256=sha256(path.read_bytes()).hexdigest(),now=data['assessed_at'].isoformat())


def test_pending_schedule_closes_all_originals_without_acquisition(scheduled):
    args,data,calls=scheduled;args['clock_now']=lambda:clock(data['state']['published_at'])+timedelta(minutes=30);run(**args)
    proof=bind(args,data);assert len(proof['objects'])==4 and calls==[]
    assert proof['index_inventory_complete'] and not proof['namespace_inventory_complete']
    plan=protected_schedule_plan(proof,now=data['assessed_at'].isoformat());assert not plan['collection_candidates']


def test_report_schedule_closes_five_originals_plus_control(scheduled):
    args,data,calls=scheduled;run(**args);before=list(calls)
    proof=bind(args,data);assert len(proof['objects'])==6 and calls==before
    assert not proof['numerical_replay_executed'] and not proof['execution_authorized']
    protected_schedule_plan(proof,now=data['assessed_at'].isoformat())


def test_replaced_index_invalidates_proof(scheduled):
    args,data,calls=scheduled;args['clock_now']=lambda:clock(data['state']['published_at'])+timedelta(minutes=30);run(**args)
    proof=bind(args,data);p=args['owner_store']/'outcomes/multiday-index.json';v=loads(p.read_bytes());v['origins']={};p.write_bytes(canonical(v))
    with pytest.raises(ValueError):protected_schedule_plan(proof,now=data['assessed_at'].isoformat())


def test_cached_clock_field_and_detached_identity_are_refused(scheduled):
    args,data,calls=scheduled;args['clock_now']=lambda:clock(data['state']['published_at'])+timedelta(minutes=30);run(**args)
    p=args['owner_store']/'outcomes/multiday-index.json';v=loads(p.read_bytes());key=next(iter(v['origins']));v['origins'][key]['origin']='2099-01-01T00:00:00Z';p.write_bytes(canonical(v))
    with pytest.raises(ValueError,match='closed candidate schedule'):bind(args,data)
    del v['origins'][key]['origin'];v['origins']['a'*64]=v['origins'].pop(key);p.write_bytes(canonical(v))
    with pytest.raises(ValueError,match='retention identity'):bind(args,data)


def test_missing_dependency_and_resealed_detached_proof_refused(scheduled):
    from household.codec import identity
    args,data,calls=scheduled;args['clock_now']=lambda:clock(data['state']['published_at'])+timedelta(minutes=30);run(**args)
    proof=bind(args,data);detached=loads(canonical(proof));detached['objects']=detached['objects'][:1];detached['binding_id']=identity({k:v for k,v in detached.items() if k!='binding_id'})
    with pytest.raises(ValueError,match='proof differs'):protected_schedule_plan(detached,now=data['assessed_at'].isoformat())
    child=next(row for row in proof['objects'] if 'original_multiday_numerical_sources' in row['roles'])
    from pathlib import Path
    Path(child['path']).unlink()
    with pytest.raises(FileNotFoundError):protected_schedule_plan(proof,now=data['assessed_at'].isoformat())


def test_empty_schedule_is_only_a_control_root(scheduled):
    args,data,calls=scheduled;args['clock_now']=lambda:clock(data['state']['published_at'])+timedelta(minutes=30);run(**args)
    p=args['owner_store']/'outcomes/multiday-index.json';v=loads(p.read_bytes());v['origins']={};p.write_bytes(canonical(v))
    proof=bind(args,data);assert len(proof['objects'])==1 and proof['resolved']=={} and calls==[]
    assert not protected_schedule_plan(proof,now=data['assessed_at'].isoformat())['collection_candidates']


def test_index_replacement_during_dependency_walk_invalidates_capture(scheduled,monkeypatch):
    import household.state_archive_schedule as roots
    args,data,calls=scheduled;args['clock_now']=lambda:clock(data['state']['published_at'])+timedelta(minutes=30);run(**args)
    original=roots._original
    def replace(*a,**kw):
        value=original(*a,**kw)
        p=args['owner_store']/'outcomes/multiday-index.json';v=loads(p.read_bytes());v['cursor']=None;p.write_bytes(canonical(v))
        return value
    monkeypatch.setattr(roots,'_original',replace)
    with pytest.raises(ValueError,match='changed'):bind(args,data)


@pytest.mark.parametrize('count',[64,65,512])
def test_many_origins_keep_existing_composition_edge_bound(count):
    from household.codec import identity
    from household.state_archive_schedule import _bounded_dependencies
    from household.state_retention_partitions import compose_custody_partitions,plan_partitioned_retention
    rows={}
    for i in range(count):
        key=identity(dict(child=i));rows[key]=dict(id=key,bytes=1,dependencies=[],retain_until=None)
    control=dict(id=identity(dict(control=True)),bytes=1,dependencies=[],retain_until=None)
    children=list(rows);rows[control['id']]=control;_bounded_dependencies(rows,control,children)
    assert all(len(row['dependencies'])<=64 for row in rows.values())
    artifact=dict(objects=list(rows.values()),roots={'pending_outcome':[control['id']]})
    composition=compose_custody_partitions([dict(authority='schedule',artifact=artifact,artifact_sha256=identity(artifact))])
    plan=plan_partitioned_retention(composition,now='2026-11-01T23:00:00Z')
    assert len(plan['retained'])==len(rows) and plan['collection_candidates']==[]
    assert composition['physical_bytes']==count+1
