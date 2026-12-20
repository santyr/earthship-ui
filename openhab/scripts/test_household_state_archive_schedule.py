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


@pytest.mark.parametrize('with_report',[False,True])
def test_schedule_preserves_original_dependencies_after_receipt_moves(scheduled,tmp_path,with_report):
    from pathlib import Path
    from household.calibrated_multiday_pack import write_receipt_pack
    from household.calibrated_receipt_selection import write_receipt_selection

    args,data,calls=scheduled
    if not with_report:
        args['clock_now']=lambda:clock(data['state']['published_at'])+timedelta(minutes=30)
    run(**args)
    owner=args['owner_store']
    index=owner/'outcomes/multiday-index.json'
    origin,=loads(index.read_bytes())['origins'].values()
    marker_ref=dict(path=origin['marker_path'],bytes_sha256=origin['marker_sha256'])
    marker=loads(Path(origin['marker_path']).read_bytes())
    pack=tmp_path/'pack'
    written=write_receipt_pack(owner_store=owner,markers=[marker_ref],directory=pack)
    selection=tmp_path/'selection'
    pinned=write_receipt_selection(owner_store=owner,path=selection,
        packs=[dict(directory=str(pack),manifest_sha256=written['manifest_sha256'])])
    original=bind(args,data)
    receipt=Path(marker['receipt_path'])
    receipt.rename(tmp_path/'loose-receipt')
    with pytest.raises(FileNotFoundError):
        bind(args,data)

    before=list(calls)
    now=data['assessed_at'].isoformat()
    proof=bind_candidate_schedule(owner_store=owner,index_sha256=sha256(index.read_bytes()).hexdigest(),
        now=now,receipt_selection=dict(path=str(selection),sha256=pinned['manifest_sha256']))
    assert proof['resolved']==original['resolved'] and calls==before
    logical,=[row for row in proof['objects'] if row['kind']=='packed_calibrated_receipt']
    assert logical['logical_path']==str(receipt)
    assert any('original_multiday_outcome' in row.get('roles',[]) for row in proof['objects'])==with_report
    plan=protected_schedule_plan(proof,now=now)
    assert len(plan['retained'])==len(proof['objects']) and plan['collection_candidates']==[]
    assert not plan['execution_authorized']
    selection.write_bytes(b'{}')
    with pytest.raises(ValueError,match='pinned receipt selection'):
        protected_schedule_plan(proof,now=now)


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


def test_schedule_root_command_exports_archived_report_and_protection(scheduled, monkeypatch, capsys):
    from household import multiday_schedule, multiday_schedule_rollover
    from household_state_audit import main

    args, data, calls = scheduled
    monkeypatch.setattr(multiday_schedule, 'HORIZONS', (1, 6))
    monkeypatch.setattr(multiday_schedule_rollover, 'HORIZONS', (1, 6))
    run(**args)
    score = run(**args)
    store = args['owner_store']
    index = store / 'outcomes/multiday-index.json'
    plan = multiday_schedule_rollover.prepare_rollover(owner_store=store,
        index_sha256=sha256(index.read_bytes()).hexdigest(), assessed_at=data['assessed_at'].isoformat(),
        max_origins=1)
    multiday_schedule_rollover.commit_rollover(plan, reserve=lambda *a, **kw: None, guard=lambda: None)
    before = {path: path.read_bytes() for path in store.rglob('*') if path.is_file()}
    after_sources = list(calls)
    assert main(['--candidate-schedule-store', str(store), '--candidate-schedule-index-sha256',
                 sha256(before[index]).hexdigest(), '--retention-seconds', '25']) == 0
    report = loads(capsys.readouterr().out)
    assert report['schema'] == 'earthship-multiday-candidate-schedule-retention/v1'
    binding = report['binding']
    protection = report['retention']
    assert binding['resolved'][score['retention_id']]['report_id'] == score['report_id']
    assert any('candidate_schedule_archived_page' in node['roles'] for node in binding['objects'])
    assert protection['binding_id'] == binding['binding_id']
    assert len(protection['retained']) == len(binding['objects'])
    assert protection['collection_candidates'] == [] and not report['execution_authorized']
    assert before == {path: path.read_bytes() for path in store.rglob('*') if path.is_file()}
    assert after_sources == calls


@pytest.mark.parametrize('arguments', [
    ['--retention-seconds', '15'],
    ['--candidate-schedule-store', '/tmp/unopened', '--confirmed-health', '/tmp/unopened'],
    ['--candidate-schedule-index-sha256', 'a' * 64],
    ['--candidate-schedule-store', '/tmp/unopened', '--candidate-schedule-index-sha256', 'xyz'],
    ['--candidate-schedule-store', '/tmp/unopened', '--candidate-schedule-receipt-selection', '/tmp/unopened'],
    ['--candidate-schedule-store', '/tmp/unopened', '--candidate-schedule-index-sha256', 'a' * 64,
     '--retention-seconds', '0'],
])
def test_schedule_root_command_requires_closed_pinned_inputs(arguments, capsys):
    from household_state_audit import main

    with pytest.raises(SystemExit, match='2'):
        main(arguments)
    assert capsys.readouterr().out == ''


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


def test_shared_runtime_reuse_rechecks_original_bytes(scheduled,monkeypatch):
    from pathlib import Path
    from household import state_archive_multiday as roots

    args,_,_=scheduled
    run(**args)
    owner=args['owner_store']
    ref,=loads((owner/'outcomes/multiday-index.json').read_bytes())['origins'].values()
    options=dict(owner_store=owner,report_path=ref['report_path'],report_sha256=ref['report_sha256'],
                 guard=lambda:None,bind_candidates=roots.bind_multiday_candidates,verified_sources=set())
    checks=[]
    validate=roots._verify_score_source

    def counted(raw,manifest):
        checks.append(sha256(raw).hexdigest())
        validate(raw,manifest)

    monkeypatch.setattr(roots,'_verify_score_source',counted)
    proof=roots._bind_multiday_score(**options)
    assert roots._bind_multiday_score(**options)==proof and len(checks)==1
    package,=(Path(row['path']) for row in proof['objects'] if 'original_multiday_outcome_sources' in row['roles'])
    package.write_bytes(package.read_bytes()+b'\n')
    with pytest.raises(ValueError,match='source package differs'):
        roots._bind_multiday_score(**options)
    assert len(set(checks))==2 and len(options['verified_sources'])==1


def test_schedule_command_default_covers_measured_archive_walk(monkeypatch,capsys):
    from household import state_archive_schedule as roots
    from household_state_audit import main
    import time
    elapsed=[0]
    monkeypatch.setattr(time,'monotonic',lambda:elapsed[0])

    def inspect(*,guard,**kwargs):
        elapsed[0]=100
        guard()
        elapsed[0]=150
        with pytest.raises(TimeoutError):
            guard()
        return {'checked':True}

    monkeypatch.setattr(roots,'inspect_candidate_schedule',inspect)
    assert main(['--candidate-schedule-store','/tmp/unopened',
                 '--candidate-schedule-index-sha256','a'*64])==0
    assert loads(capsys.readouterr().out)=={'checked':True}
