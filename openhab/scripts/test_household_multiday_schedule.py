"""Hourly sampling, immutable-clock planning and one-horizon source budget."""
from pathlib import Path
from datetime import timedelta
from types import SimpleNamespace
from hashlib import sha256
import gzip,sys,time
import pytest
from household.codec import canonical,loads,identity
from household.multiday_receipt import prepare,retain
from household.multiday_schedule import run,SUFFIX
from household.state_fields import clock
from test_household_multiday_outcomes import setup,observed


@pytest.fixture
def scheduled(tmp_path):
    data=setup(hours=6);observed(data,1);observed(data,6)
    at=clock(data['state']['published_at']);receipt=prepare(state=data['state'],load_source=data['load_source'],clock=lambda:at)
    owner=tmp_path/'owner';retain(receipt,store=owner,clock=lambda:at+timedelta(seconds=1),reserve=lambda _:None)
    scratch=tmp_path/'scratch';scratch.mkdir(mode=0o700);calls=[]
    def endpoint(factory,**kw):
        h=int((kw['target_at']-clock(receipt['candidate']['origin'])).total_seconds()/3600);calls.append(('soc',h));return data['endpoint_sources'][str(h)]
    def hour(**kw):
        h=int((kw['end']-clock(receipt['candidate']['origin'])).total_seconds()/3600);calls.append(('hour',h));return data['hour_sources'][str(h)]
    args=dict(owner_store=owner,scratch=scratch,interpreter=sys.executable,clock_now=lambda:data['assessed_at'],guard=lambda:None,remaining=lambda:12.,reserve=lambda _:None,
        connect=lambda **kw:pytest.fail('live connection'),capture_hour=hour,fetch_endpoint=endpoint,collect_configuration=lambda **kw:SimpleNamespace(to_dict=lambda:data['outcome_configuration']))
    return args,data,calls


def test_one_horizon_per_run_and_first_window_exclusion_preserved(scheduled):
    args,data,calls=scheduled;one=run(**args)
    assert one['status']=='candidate_outcome_retained' and one['horizon_hours']==1 and one['source_queries']==1
    assert calls==[('soc',1)]
    two=run(**args);assert two['horizon_hours']==6 and two['source_queries']==2
    assert calls==[('soc',1),('hour',6),('soc',6)]
    waiting=run(**args);assert waiting['status']=='awaiting_mature_candidate' and waiting['source_queries']==0
    assert len(calls)==3 and list(args['scratch'].iterdir())==[]
    assert len(list((args['owner_store']/'packages').glob('*.multiday-outcome-source-v1.json')))==1


def test_future_targets_do_not_trigger_queries(scheduled):
    args,data,calls=scheduled;args['clock_now']=lambda:clock(data['state']['published_at'])+timedelta(minutes=30)
    assert run(**args)['status']=='awaiting_mature_candidate' and calls==[]


def test_transport_failure_is_pending_and_does_not_erase_prior_originals(scheduled):
    args,data,calls=scheduled;endpoint=args['fetch_endpoint']
    def fail(*a,**k):raise TimeoutError('fixture transport unavailable')
    args['fetch_endpoint']=fail;first=run(**args)
    assert first['deferred_source_reasons']==['TimeoutError'] and first['source_queries']==1
    before={p:p.read_bytes() for p in (args['owner_store']/'outcomes').glob('*'+SUFFIX)}
    args['fetch_endpoint']=endpoint;second=run(**args);assert second['horizon_hours']==1 and second['source_queries']==1
    assert all(p.read_bytes()==raw for p,raw in before.items())


def test_cached_future_clock_cannot_replace_original_origin(scheduled):
    args,data,calls=scheduled;run(**args);path=args['owner_store']/'outcomes/multiday-index.json';index=loads(path.read_bytes())
    next(iter(index['origins'].values()))['origin']='2099-01-01T00:00:00Z';path.write_bytes(canonical(index))
    with pytest.raises(ValueError,match='closed candidate schedule'):run(**args)


def test_existing_scorer_source_window_and_deadline_have_priority(tmp_path,monkeypatch):
    import household_calibrated_score as scorer
    import household.multiday_schedule as schedule
    monkeypatch.setattr(schedule,'run',lambda **kw:pytest.fail('existing budget must take precedence'))
    for reads,left,expected in [(1,60,'deferred_existing_source_window'),(0,24,'deferred_existing_deadline')]:
        value=scorer._candidate_work(state=tmp_path,clock=lambda:None,guard=lambda:None,deadline=time.monotonic()+left,source_reads=reads)
        assert value['status']==expected and value['source_queries']==0


def test_completed_report_protects_candidate_and_scoring_source_without_inference(scheduled,monkeypatch):
    from household.state_archive_multiday import bind_multiday_score,protected_multiday_score_plan
    import household.multiday_outcome_dispatch as numerical
    args,data,calls=scheduled;run(**args)
    owner=args['owner_store'];index=loads((owner/'outcomes/multiday-index.json').read_bytes());ref=next(iter(index['origins'].values()))
    monkeypatch.setattr(numerical,'seal_retained_outcomes',lambda **kw:pytest.fail('root binding ran inference'))
    proof=bind_multiday_score(owner_store=owner,report_path=Path(ref['report_path']),report_sha256=ref['report_sha256'])
    assert len(proof['objects'])==5
    plan=protected_multiday_score_plan(proof,now=data['assessed_at'].isoformat());assert len(plan['retained'])==5 and not plan['collection_candidates']
    source=next(row for row in proof['objects'] if 'original_multiday_outcome_sources' in row.get('roles',[]))
    path=Path(source['path']);path.write_bytes(path.read_bytes()+b' ')
    with pytest.raises(ValueError):protected_multiday_score_plan(proof,now=data['assessed_at'].isoformat())


def test_non_anchor_issues_are_not_silently_sampled(tmp_path,monkeypatch):
    import test_household_state_horizons as fixtures
    _,trained=fixtures.case()
    # Reuse a genuinely valid completed-day profile; changing issue time must
    # not move its training cutoff away from local midnight.
    monkeypatch.setattr(fixtures,'fit_profile',lambda **kw:trained['profile'])
    at=fixtures.ORIGIN+timedelta(minutes=30);monkeypatch.setattr(fixtures,'ORIGIN',at);state,source=fixtures.case()
    state['snapshot']['as_of']=at.isoformat();state['snapshot']['known_at']=at.isoformat()
    state['snapshot']['operating_context']['bank_configuration']['available_at']=source['configuration']['bank_source']['available_at']
    fixtures.rebind_snapshot(state)
    receipt=prepare(state=state,load_source=source,clock=lambda:at+timedelta(seconds=2));owner=tmp_path/'owner'
    retain(receipt,store=owner,clock=lambda:at+timedelta(seconds=3),reserve=lambda _:None);scratch=tmp_path/'scratch';scratch.mkdir(mode=0o700)
    def no_query(*a,**kw):pytest.fail('non-anchor candidate acquired outcomes')
    result=run(owner_store=owner,scratch=scratch,interpreter=sys.executable,clock_now=lambda:at+timedelta(hours=6),guard=lambda:None,remaining=lambda:12.,reserve=lambda _:None,
        connect=no_query,capture_hour=no_query,fetch_endpoint=no_query,collect_configuration=no_query)
    assert result['sampled_origins']==0 and result['source_queries']==0


def test_derived_completion_does_not_replace_original_source_packets(scheduled):
    args,data,calls=scheduled;endpoint=args['fetch_endpoint']
    args['fetch_endpoint']=lambda *a,**kw:(_ for _ in ()).throw(TimeoutError('fixture'))
    run(**args);owner=args['owner_store'];index_path=owner/'outcomes/multiday-index.json';index=loads(index_path.read_bytes());ref=next(iter(index['origins'].values()))
    report=loads(gzip.decompress(Path(ref['report_path']).read_bytes()));score=report['score']
    score['output']['by_horizon']['1']['soc'].update(status='scored',actual_soc_pct=90.)
    score['score_id']=identity({k:v for k,v in score.items() if k!='score_id'});report['report_id']=identity({k:v for k,v in report.items() if k!='report_id'})
    raw=gzip.compress(canonical(report),mtime=0);pin=sha256(raw).hexdigest();path=owner/'outcomes'/(pin+SUFFIX);path.write_bytes(raw);path.chmod(0o600)
    ref.update(report_path=str(path),report_sha256=pin);index_path.write_bytes(canonical(index));args['fetch_endpoint']=endpoint
    value=run(**args);assert value['horizon_hours']==1 and value['source_queries']==1 and calls==[('soc',1)]
    index=loads(index_path.read_bytes());ref=next(iter(index['origins'].values()));actual=loads(gzip.decompress(Path(ref['report_path']).read_bytes()))
    assert actual['score']['output']['by_horizon']['1']['soc']['actual_soc_pct']==50.


def test_optional_scheduler_failure_is_reported_without_raising_into_legacy_scorer(tmp_path,monkeypatch):
    import household_calibrated_score as scorer
    import household.multiday_schedule as schedule
    import household_capture as capture
    monkeypatch.setattr(Path,'home',lambda:tmp_path)
    monkeypatch.setattr(capture,'_connection',lambda *a,**kw:lambda **kw:pytest.fail('unexpected connection'))
    monkeypatch.setattr(schedule,'run',lambda **kw:(_ for _ in ()).throw(ValueError('fixture candidate refusal')))
    result=scorer._candidate_work(state=tmp_path/'owner',clock=lambda:None,guard=lambda:None,deadline=time.monotonic()+60,source_reads=0)
    assert result['status']=='deferred_candidate_outcome' and result['reason']=='ValueError'
    assert not (tmp_path/'owner').exists()


def test_actual_score_cold_replay_uses_complete_original_execution_bundle(scheduled,monkeypatch):
    from household.multiday_replay import replay_retained_score
    import household.multiday_outcome_dispatch as current
    args,data,calls=scheduled;run(**args);owner=args['owner_store'];index=loads((owner/'outcomes/multiday-index.json').read_bytes());ref=next(iter(index['origins'].values()))
    monkeypatch.setattr(current,'replay_retained_outcomes',lambda *a,**kw:pytest.fail('current score kernel used'))
    before={p:p.read_bytes() for p in owner.rglob('*') if p.is_file()}
    result=replay_retained_score(owner_store=owner,report_path=Path(ref['report_path']),report_sha256=ref['report_sha256'],interpreter=sys.executable,scratch=args['scratch'])
    assert result['original_clocks_and_bytes_equal'] and result['scratch_cleaned']
    assert 'openhab/scripts/household/multiday_outcome_dispatch.py' in result['loaded_project_modules']
    assert before=={p:p.read_bytes() for p in owner.rglob('*') if p.is_file()} and list(args['scratch'].iterdir())==[]


def test_index_only_admission_also_respects_archive_quota(scheduled):
    args,data,calls=scheduled;args['clock_now']=lambda:clock(data['state']['published_at'])+timedelta(minutes=30)
    def refuse(_):raise ValueError('fixture archive quota')
    args['reserve']=refuse
    with pytest.raises(ValueError,match='archive quota'):run(**args)
    assert not (args['owner_store']/'outcomes/multiday-index.json').exists() and calls==[]


def test_score_scratch_budget_includes_nested_forecast_replay(scheduled,monkeypatch):
    import household.multiday_replay as replay
    args,data,calls=scheduled;run(**args);owner=args['owner_store'];index=loads((owner/'outcomes/multiday-index.json').read_bytes());ref=next(iter(index['origins'].values()))
    compressed=Path(ref['report_path']).read_bytes();report=loads(gzip.decompress(compressed));manifest=report['dispatch_runtime_manifest']
    source=loads((owner/'packages'/(identity(manifest)+'.multiday-outcome-source-v1.json')).read_bytes())
    marker = loads(Path(ref['marker_path']).read_bytes())
    forecast = loads(Path(marker['runtime_source_path']).read_bytes())
    pins = canonical({key: sha256(value.encode()).hexdigest() for key, value in source['sources'].items()})
    required = len(compressed) + len(pins) + Path(marker['receipt_path']).stat().st_size + 6 * 1024**2
    required += sum(len(value.encode()) for bundle in (source, forecast) for value in bundle['sources'].values())
    request = dict(owner_store=owner, report_path=Path(ref['report_path']), report_sha256=ref['report_sha256'],
                   interpreter=sys.executable, scratch=args['scratch'])

    with monkeypatch.context() as rejected:
        rejected.setattr(replay, 'MAX_SCRATCH', required - 1)
        rejected.setattr(replay.subprocess, 'run', lambda *a, **kw: pytest.fail('scratch refusal must precede child'))
        with pytest.raises(ValueError, match='scratch budget'):
            replay.replay_retained_score(**request)
    assert list(args['scratch'].iterdir()) == []

    call = replay.subprocess.run

    def checked_call(*positional, **kwargs):
        assert kwargs['stderr'] == replay.subprocess.DEVNULL
        assert not (Path(kwargs['cwd']) / 'STDERR').exists()
        return call(*positional, **kwargs)

    monkeypatch.setattr(replay, 'MAX_SCRATCH', required)
    monkeypatch.setattr(replay.subprocess, 'run', checked_call)
    result = replay.replay_retained_score(**request)
    assert result['original_clocks_and_bytes_equal'] and result['scratch_cleaned']
    assert list(args['scratch'].iterdir()) == []


def test_due_selection_keeps_only_winning_report_and_preserves_tie_break(tmp_path,monkeypatch):
    import weakref
    import household.multiday_schedule as schedule
    from datetime import datetime,timezone
    class Payload(dict):
        pass
    class Selected(Exception):
        pass

    owner=tmp_path/'owner'
    (owner/'forecasts').mkdir(parents=True)
    (owner/'outcomes').mkdir(mode=0o700)
    now=datetime(2026,11,20,tzinfo=timezone.utc)
    keys=[f'{n:064x}' for n in range(32)]
    # Two tied earliest targets come after the initially selected candidate.
    keys=[*keys[2:],keys[1],keys[0]]
    refs={key:dict(marker_path=str(owner/'forecasts'/key),marker_sha256=key,
                   report_path=None,report_sha256=None) for key in keys}
    index=owner/'outcomes/multiday-index.json'
    import json
    index.write_text(json.dumps(dict(schema=schedule.SCHEMA,cursor=None,origins=refs)))
    index.chmod(0o600)
    live=[];peak=0
    def original(owner,ref,guard,receipt_selection=None):
        nonlocal peak
        key=ref['marker_sha256']
        origin=now-timedelta(hours=6 if key in keys[-2:] else 3)
        previous=Payload(score=dict(inputs=dict(assessed_at=now.isoformat(),hour_sources={},endpoint_sources={})))
        receipt=Payload()
        live.extend([weakref.ref(previous),weakref.ref(receipt)])
        peak=max(peak,sum(ptr() is not None for ptr in live))
        return dict(retention_id=key,available_at=(origin+timedelta(seconds=1)).isoformat()),receipt,origin,previous
    def selected(**kwargs):
        assert kwargs['marker_sha256']==min(keys)
        raise Selected
    monkeypatch.setattr(schedule,'_original',original)
    monkeypatch.setattr(schedule,'seal_retained_outcomes',selected)
    with pytest.raises(Selected):
        run(owner_store=owner,scratch=tmp_path,interpreter=sys.executable,clock_now=lambda:now,
            guard=lambda:None,remaining=lambda:12.,reserve=lambda n:None,connect=None,
            capture_hour=lambda **kw:pytest.fail('first hour was already underway'),
            fetch_endpoint=lambda *a,**kw:{},collect_configuration=lambda **kw:SimpleNamespace(to_dict=lambda:{}))
    assert len(live)==2*len(keys)
    assert peak<=5


def test_second_scan_reuses_only_identical_queue_references_and_respects_utc_clock(monkeypatch):
    from household import multiday_schedule as schedule

    now = clock('2026-12-04T01:00:00+00:00')
    targets = {'unchanged': now-timedelta(minutes=4), 'committed': now-timedelta(hours=1),
               'removed': now-timedelta(minutes=40), 'enrolled': now-timedelta(minutes=30)}
    original_reads = []

    def read(owner, key, ref, assessed_at, guard, receipt_selection):
        original_reads.append((key, ref['report_sha256'], assessed_at))
        return key, None, ref['report_sha256']

    def requirement(key, origin, previous):
        target = targets[key] if previous is None else now+timedelta(hours=6)
        return target, 1, True, True

    monkeypatch.setattr(schedule, '_read_scheduled_origin', read)
    monkeypatch.setattr(schedule, '_next_outcome_requirement', requirement)
    queue = {key: {'report_sha256': None} for key in ('unchanged', 'committed', 'removed')}
    memo = {}

    def collect(at):
        return [row[1] for row in schedule._due_origins(None, queue, at, lambda: None, verified_pending=memo)]

    assert collect(now) == ['committed', 'removed']
    assert len(original_reads) == 3
    queue['committed']['report_sha256'] = 'durably committed report'
    del queue['removed']
    queue['enrolled'] = {'report_sha256': None}
    assert collect(now+timedelta(minutes=1)) == ['unchanged', 'enrolled']
    assert [entry[0] for entry in original_reads[3:]] == ['committed', 'enrolled']
    assert collect(now-timedelta(minutes=1)) == ['enrolled']
    assert [entry[0] for entry in original_reads[5:]] == list(queue)


@pytest.mark.parametrize(('policy', 'count', 'permitted'), [
    ('legacy-v1', 10001, True),
    ('expanded-8g-32k-forecast20k-20261114-v1', 17345, True),
    ('expanded-8g-32k-forecast20k-20261114-v1', 20001, False),
])
def test_discovery_uses_the_selected_forecast_namespace_limit(tmp_path, monkeypatch, policy, count, permitted):
    import os
    from contextlib import contextmanager

    owner = tmp_path / 'owner'
    (owner / 'forecasts').mkdir(parents=True)
    scandir = os.scandir

    @contextmanager
    def archive_entries(path):
        if path == owner / 'forecasts':
            yield (SimpleNamespace(name='unrelated') for _ in range(count))
        else:
            with scandir(path) as entries:
                yield entries

    def forbidden(*args, **kwargs):
        pytest.fail('empty candidate index caused source acquisition')

    monkeypatch.setenv('EARTHSHIP_CALIBRATED_ARCHIVE_POLICY', policy)
    monkeypatch.setattr(os, 'scandir', archive_entries)
    args = dict(owner_store=owner, scratch=tmp_path, interpreter=sys.executable,
                clock_now=lambda: clock('2026-11-29T09:39:00Z'), guard=lambda: None,
                remaining=lambda: 12., reserve=lambda _: None,
                connect=forbidden, capture_hour=forbidden, fetch_endpoint=forbidden,
                collect_configuration=forbidden)
    if permitted:
        assert run(**args)['status'] == 'awaiting_mature_candidate'
    else:
        with pytest.raises(ValueError, match='candidate discovery namespace bound exhausted'):
            run(**args)
    assert (owner / 'outcomes/multiday-index.json').exists() is permitted


def test_metadata_enrollment_preserves_the_existing_score(scheduled, monkeypatch):
    from household.multiday_schedule import discover
    import test_household_multiday_outcomes as scoring_fixtures
    import test_household_state_horizons as forecast_fixtures

    args, data, calls = scheduled
    first = run(**args)
    owner = args['owner_store']
    index_path = owner / 'outcomes/multiday-index.json'
    original = loads(index_path.read_bytes())['origins'][first['retention_id']]
    original_report = Path(original['report_path']).read_bytes()
    at = forecast_fixtures.ORIGIN + timedelta(hours=1)
    monkeypatch.setattr(forecast_fixtures, 'ORIGIN', at)
    monkeypatch.setattr(scoring_fixtures, 'ORIGIN', at)
    fresh = setup(hours=6)
    issue = clock(fresh['state']['published_at'])
    receipt = prepare(state=fresh['state'], load_source=fresh['load_source'], clock=lambda: issue)
    retain(receipt, store=owner, clock=lambda: issue + timedelta(seconds=1), reserve=lambda _: None)

    calls.clear()
    discovery = discover(owner_store=owner, guard=lambda: None, reserve=lambda _: None)
    assert discovery == {'status': 'scanned', 'scanned_markers': 2, 'enrolled_origins': 1}
    current = loads(index_path.read_bytes())['origins']
    assert current[first['retention_id']] == original
    new_key, = current.keys() - {first['retention_id']}
    assert current[new_key]['report_path'] is None
    assert calls == []
    assert Path(original['report_path']).read_bytes() == original_report


def test_saturated_schedule_reports_enrollment_limit_without_scanning_or_checkpointing(
        scheduled, monkeypatch):
    from household import multiday_schedule as schedule

    args, _, calls = scheduled
    owner = args['owner_store']
    outcomes = owner / 'outcomes'
    outcomes.mkdir(mode=0o700)
    index_path = outcomes / schedule.INDEX_NAME
    index = dict(schema=schedule.SCHEMA, cursor=None,
                 origins={f'{i:064x}': {} for i in range(schedule.MAX_ORIGINS)})
    raw = canonical(index)
    index_path.write_bytes(raw)
    index_path.chmod(0o600)

    def unexpected(*args, **kwargs):
        pytest.fail('saturated enrollment performed discovery, source access, or a checkpoint write')

    monkeypatch.setattr(schedule.os, 'scandir', unexpected)
    monkeypatch.setattr(schedule, '_due_origins', lambda *a, **kw: iter(()))
    assert schedule.discover(owner_store=owner, guard=lambda: None, reserve=unexpected) == {
        'status': 'origin_limit_reached', 'scanned_markers': 0, 'enrolled_origins': 0,
    }
    result = run(**{**args, 'reserve': unexpected})
    assert result['status'] == 'origin_limit_reached'
    assert result['sampled_origins'] == schedule.MAX_ORIGINS
    assert result['source_queries'] == 0 and calls == []
    assert index_path.read_bytes() == raw


def test_saturated_schedule_can_score_already_enrolled_outcomes(scheduled, monkeypatch):
    from household import multiday_schedule as schedule

    args, _, calls = scheduled
    monkeypatch.setattr(schedule, 'MAX_ORIGINS', 1)
    first = run(**args)
    second = run(**args)
    assert first['status'] == second['status'] == 'candidate_outcome_retained'
    assert first['retention_id'] == second['retention_id']
    assert first['horizon_hours'] == 1 and second['horizon_hours'] == 6
    assert calls == [('soc', 1), ('hour', 6), ('soc', 6)]


def test_rollover_plan_selects_only_oldest_completed_originals(tmp_path, monkeypatch):
    from household import multiday_schedule as schedule
    from household.multiday_schedule_rollover import prepare_rollover, verify_rollover

    now = clock('2026-11-05T15:00:00Z')
    origins = {}
    source = {}
    for index, (days_ago, state) in enumerate(
            [(4, 'complete'), (6, 'complete'), (7, 'missing-hour'), (5, 'early-final'),
             (8, 'no-report'), (6, 'complete')]):
        origin = now - timedelta(days=days_ago)
        key = f'{index + 1:064x}'
        marker = dict(retention_id=key, available_at=(origin + timedelta(seconds=1)).isoformat())
        mature = origin + timedelta(hours=72, minutes=5)
        hours = {str(h): {} for h in schedule.HORIZONS if h != 1}
        endpoints = {str(h): {} for h in schedule.HORIZONS}
        if state == 'missing-hour':
            hours.pop('48')
        assessed = mature - timedelta(seconds=1) if state == 'early-final' else mature
        previous = dict(report_id=f'{index + 10:064x}', score=dict(inputs=dict(
            assessed_at=assessed.isoformat(), hour_sources=hours, endpoint_sources=endpoints)))
        source[key] = (marker, origin, None if state == 'no-report' else previous)
        origins[key] = dict(marker_sha256=key)

    def original(owner, ref, guard, receipt_selection):
        assert owner == tmp_path
        marker, origin, previous = source[ref['marker_sha256']]
        return marker, None, origin, previous

    monkeypatch.setattr(schedule, '_original', original)
    folder = tmp_path / 'outcomes'
    folder.mkdir(mode=0o700)
    path = folder / schedule.INDEX_NAME
    index = dict(schema=schedule.SCHEMA, cursor='a' * 64 + '.multiday-retention-v2.json', origins=origins)
    original_bytes = canonical(index)
    path.write_bytes(original_bytes)
    path.chmod(0o600)
    options = dict(owner_store=tmp_path, index_sha256=sha256(original_bytes).hexdigest(),
                   assessed_at=now.isoformat(), max_origins=2)
    plan = prepare_rollover(**options)
    assert plan['active_origins'] == 6 and plan['completed_origins'] == 3
    assert plan['cursor'] == index['cursor']
    selected = list(origins)[1], list(origins)[5]
    assert [row['retention_id'] for row in plan['origins']] == list(selected)
    assert [row['reference'] for row in plan['origins']] == [origins[key] for key in selected]
    assert plan['plan_id'] == identity({key: value for key, value in plan.items() if key != 'plan_id'})
    assert path.read_bytes() == original_bytes
    verify_rollover(plan)
    plan['origins'].reverse()
    with pytest.raises(ValueError, match='rollover plan differs'):
        verify_rollover(plan)
    with pytest.raises(ValueError, match='bounded completed-origin batch'):
        prepare_rollover(**{**options, 'max_origins': 65})


def test_rollover_plan_refuses_concurrent_checkpoint_replacement(scheduled, monkeypatch):
    from household import multiday_schedule_rollover as rollover

    args, data, _ = scheduled
    run(**args)
    owner = args['owner_store']
    path = owner / 'outcomes/multiday-index.json'
    before = path.read_bytes()
    assessed = data['assessed_at'].isoformat()
    options = dict(owner_store=owner, index_sha256=sha256(before).hexdigest(),
                   assessed_at=assessed, max_origins=64)
    plan = rollover.prepare_rollover(**options)
    assert plan['active_origins'] == 1 and plan['origins'] == []
    read = rollover._read_scheduled_origin

    def replace(*args, **kwargs):
        result = read(*args, **kwargs)
        checkpoint = loads(before)
        checkpoint['cursor'] = None
        path.write_bytes(canonical(checkpoint))
        return result

    monkeypatch.setattr(rollover, '_read_scheduled_origin', replace)
    with pytest.raises(ValueError, match='index changed during rollover preparation'):
        rollover.prepare_rollover(**options)


def test_rollover_commit_retry_protected_roots_discovery_and_return(scheduled, monkeypatch):
    from household import multiday_schedule as schedule
    from household import multiday_schedule_rollover as rollover
    from household.state_archive_schedule import bind_candidate_schedule, protected_schedule_plan

    args, data, calls = scheduled
    # Restrict the fixture's scheduled acquisitions. The retained numerical
    # reports still use the original runtime and full forecast product.
    monkeypatch.setattr(schedule, 'HORIZONS', (1, 6))
    monkeypatch.setattr(rollover, 'HORIZONS', (1, 6))
    owner = args['owner_store']
    first = run(**args)
    final = run(**args)
    assert first['retention_id'] == final['retention_id']
    after_score = list(calls)
    path = owner / 'outcomes' / schedule.INDEX_NAME
    before = path.read_bytes()
    now = data['assessed_at'].isoformat()
    plan = rollover.prepare_rollover(owner_store=owner, index_sha256=sha256(before).hexdigest(),
                                     assessed_at=now, max_origins=64)
    assert [row['report_id'] for row in plan['origins']] == [final['report_id']]
    reservations = []

    def reserve(size, *, entries=4):
        reservations.append((size, entries))

    options = dict(reserve=reserve, guard=lambda: None)

    def refuse_batch(size, *, entries):
        assert entries == 5
        raise ValueError('fixture archive entry capacity exhausted')

    with pytest.raises(ValueError, match='entry capacity'):
        rollover.commit_rollover(plan, **{**options, 'reserve': refuse_batch})
    assert path.read_bytes() == before
    assert not list(path.parent.glob('*.multiday-schedule-archive-v1.json'))
    with rollover.collector_lock(owner / 'worker.lock'):
        with pytest.raises(BlockingIOError):
            rollover.commit_rollover(plan, **options)
    assert path.read_bytes() == before
    assert not list(path.parent.glob('*.multiday-schedule-archive-v1.json'))
    with monkeypatch.context() as interrupted:
        def fail(*args, **kwargs):
            raise TimeoutError('fixture interruption before index switch')
        interrupted.setattr(rollover, '_save_index', fail)
        with pytest.raises(TimeoutError, match='interruption'):
            rollover.commit_rollover(plan, **options)
    assert path.read_bytes() == before
    pages = set(path.parent.glob('*.multiday-schedule-archive-v1.json'))
    assert len(pages) == 1

    with monkeypatch.context() as interrupted:
        def fail_after_rename(path):
            raise OSError('fixture interruption before directory sync')
        interrupted.setattr(schedule, '_sync_index_directory', fail_after_rename)
        with pytest.raises(OSError, match='directory sync'):
            rollover.commit_rollover(plan, **options)
    assert rollover.commit_rollover(plan, **options)['status'] == 'already_archived'
    assert any(entries == 5 for _, entries in reservations)
    assert set(path.parent.glob('*.multiday-schedule-archive-v1.json')) == pages
    selected = loads(path.read_bytes())
    assert selected['schema'] == schedule.ARCHIVED_SCHEMA and selected['origins'] == {}
    readback = bind_candidate_schedule(owner_store=owner, index_sha256=sha256(path.read_bytes()).hexdigest(), now=now)
    assert readback['resolved'][final['retention_id']]['report_id'] == final['report_id']
    assert any('candidate_schedule_archived_page' in row['roles'] for row in readback['objects'])
    assert protected_schedule_plan(readback, now=now)['collection_candidates'] == []

    page, = pages
    original_page = page.read_bytes()
    page.write_bytes(original_page + b' ')
    with pytest.raises(ValueError, match='archive page differs'):
        schedule.discover(owner_store=owner, **options)
    page.write_bytes(original_page)

    assert schedule.discover(owner_store=owner, **options)['enrolled_origins'] == 0
    assert loads(path.read_bytes())['origins'] == {} and calls == after_score
    later = loads(path.read_bytes())
    later['cursor'] = None
    later_key = 'e' * 64
    later_reference = dict(fixture='later independent enrollment')
    later['origins'][later_key] = later_reference
    later_bytes = canonical(later)
    path.write_bytes(later_bytes)
    with monkeypatch.context() as constrained:
        constrained.setattr(rollover, 'MAX_ORIGINS', 1)
        with pytest.raises(ValueError, match='active slot capacity changed'):
            rollover.restore_rollover(plan, **options)
    assert path.read_bytes() == later_bytes
    assert rollover.restore_rollover(plan, **options)['status'] == 'restored'
    assert rollover.restore_rollover(plan, **options)['status'] == 'already_restored'
    returned = loads(path.read_bytes())
    assert returned['schema'] == schedule.SCHEMA and returned['cursor'] is None
    assert returned['origins'][later_key] == later_reference
    assert returned['origins'][final['retention_id']] == loads(before)['origins'][final['retention_id']]
    assert set(path.parent.glob('*.multiday-schedule-archive-v1.json')) == pages


@pytest.mark.parametrize('offer_kind',['valid','carried','forged','legacy','priority','mismatch'])
def test_writer_offer_preserves_the_archive_scan_and_original_identity(tmp_path,monkeypatch,offer_kind):
    from household.multiday_schedule import carry_hourly_offer, discover
    from household_native_training import save
    import test_household_multiday_outcomes as scoring_fixtures
    import test_household_state_horizons as forecast_fixtures

    owner=tmp_path/'owner'
    anchor=forecast_fixtures.ORIGIN
    by_name={}
    for hour in range(5):
        origin=anchor+timedelta(hours=hour)
        monkeypatch.setattr(forecast_fixtures,'ORIGIN',origin)
        monkeypatch.setattr(scoring_fixtures,'ORIGIN',origin)
        source=setup(hours=6)
        issued=clock(source['state']['published_at'])
        receipt=prepare(state=source['state'],load_source=source['load_source'],clock=lambda:issued)
        marker=retain(receipt,store=owner,clock=lambda:issued+timedelta(seconds=1),reserve=lambda _:None)
        by_name[receipt['receipt_id']+'.multiday-retention-v2.json']=(origin.isoformat(),marker)
    names=sorted(by_name)
    ahead=names[0] if offer_kind=='forged' else names[-1]
    origin,marker=by_name[ahead]
    offer=dict(status='retained',origin=origin,**{k:marker[k] for k in (
        'receipt_id','candidate_id','retention_id','available_at','available_while_fresh','operationally_selected')})
    if offer_kind=='forged':
        offer['candidate_id']='0'*64
    elif offer_kind=='legacy':
        del offer['receipt_id']
        del offer['origin']
    checkpoint=owner/'last-result.json'
    save(checkpoint, dict(status='source_state_published', shared_state=dict(multiday_candidate=offer)))
    if offer_kind == 'carried':
        ordinary = dict(status='source_state_published', shared_state=dict(multiday_candidate=dict(
            offer, origin=(clock(origin) + timedelta(minutes=5)).isoformat(),
            available_at=(clock(origin) + timedelta(minutes=6)).isoformat())))
        assert carry_hourly_offer(owner, ordinary, maximum_bytes=len(canonical(ordinary))) == ordinary
        for _ in range(2):
            save(checkpoint, carry_hourly_offer(owner, ordinary, maximum_bytes=16384))
        assert loads(checkpoint.read_bytes())['hourly_candidate_offer'] == offer

    if offer_kind in ('priority','mismatch'):
        # One fresh writer offer, one older omission and two ordinary markers.
        hint = names[-2]
        pin = sha256((owner/'forecasts'/hint).read_bytes()).hexdigest()
        if offer_kind == 'mismatch':
            pin = '0'*64
        monkeypatch.setenv('EARTHSHIP_MULTIDAY_PRIORITY', identity({})+','+hint[:64]+':'+pin)
    observed=discover(owner_store=owner,guard=lambda:None,reserve=lambda _:None)
    index=loads((owner/'outcomes/multiday-index.json').read_bytes())
    expected={'valid':[*names[:3],ahead], 'carried':[*names[:3],ahead],
              'forged':names[:3], 'legacy':names[:4],
              'priority':[*names[:2],*names[-2:]], 'mismatch':[*names[:2],ahead]}[offer_kind]
    assert observed['scanned_markers']==4 and observed['enrolled_origins']==len(expected)
    assert index['cursor']==names[{'legacy':3,'priority':1,'mismatch':1}.get(offer_kind,2)]
    assert set(index['origins'])=={by_name[name][1]['retention_id'] for name in expected}


def test_busy_window_scores_oldest_ready_target_without_changing_pending_head(scheduled, monkeypatch):
    import household.multiday_schedule as scheduler

    args, data, calls = scheduled
    run(**args)
    calls.clear()
    index_path = args['owner_store'] / 'outcomes' / scheduler.INDEX_NAME
    before = index_path.read_bytes()
    real_due = scheduler._due_origins

    def with_unready_head(*args):
        target, key, lead, prior, hour, endpoint = next(real_due(*args))
        yield target - timedelta(hours=1), 'unready-a', lead, prior, True, True
        yield target - timedelta(hours=1), 'unready-b', lead, prior, False, True
        yield target, key, lead, prior, hour, endpoint

    monkeypatch.setattr(scheduler, '_due_origins', with_unready_head)
    target = clock(data['state']['forecast']['origin']) + timedelta(hours=6)
    looked_up = []

    def packets(at):
        looked_up.append(at)
        if at == target:
            return data['hour_sources']['6'], data['endpoint_sources']['6']
        return None, None

    assert run(**args, retained_packets=packets)['status'] == 'deferred_existing_source_window'
    assert index_path.read_bytes() == before
    looked_up.clear()
    result = run(**args, retained_packets=packets, scan_ready_retained=True)
    assert result['status'] == 'candidate_outcome_retained'
    assert result['horizon_hours'] == 6 and result['source_packets_reused'] == 2
    assert result['source_queries'] == 0 and calls == []
    assert looked_up == [target - timedelta(hours=1), target]


def test_busy_window_does_not_probe_past_retained_lookahead(scheduled, monkeypatch):
    import household.multiday_schedule as scheduler

    args, data, calls = scheduled
    run(**args)
    calls.clear()
    index_path = args['owner_store'] / 'outcomes' / scheduler.INDEX_NAME
    before = index_path.read_bytes()
    real_due = scheduler._due_origins
    targets = []

    def with_unready_rows(*args):
        target, key, lead, prior, hour, endpoint = next(real_due(*args))
        for offset in range(scheduler.RETAINED_LOOKAHEAD, 0, -1):
            yield target - timedelta(hours=offset), f'unready-{offset}', lead, prior, True, True
        yield target, key, lead, prior, hour, endpoint

    def packets(at):
        targets.append(at)
        return None, None

    monkeypatch.setattr(scheduler, '_due_origins', with_unready_rows)
    result = run(**args, retained_packets=packets, scan_ready_retained=True)
    assert len(targets) == scheduler.RETAINED_LOOKAHEAD
    assert result['status'] == 'deferred_existing_source_window'
    assert result['source_queries'] == 0 and calls == []
    assert index_path.read_bytes() == before


@pytest.mark.parametrize('has_endpoint', [False, True])
def test_first_outcome_reuses_complete_packets_before_acquiring_local_configuration(
        scheduled, has_endpoint):
    from household.multiday_schedule import discover

    args, data, calls = scheduled
    owner = args['owner_store']
    assert discover(owner_store=owner, guard=args['guard'], reserve=args['reserve'])['enrolled_origins'] == 1
    index = owner / 'outcomes/multiday-index.json'
    initial = index.read_bytes()
    captures = []
    looked_up = []

    def retained(target):
        looked_up.append(target)
        return None, data['endpoint_sources']['1'] if has_endpoint else None

    def local_configuration(**kwargs):
        captures.append(kwargs)
        return SimpleNamespace(to_dict=lambda: data['outcome_configuration'])

    def unexpected(*args, **kwargs):
        pytest.fail('retained-only scoring attempted an observation query')

    result = run(**{**args, 'connect': unexpected, 'capture_hour': unexpected, 'fetch_endpoint': unexpected,
                    'collect_configuration': local_configuration, 'retained_packets': retained})
    assert looked_up == [clock(data['state']['forecast']['origin']) + timedelta(hours=1)]
    assert result['source_queries'] == 0 and calls == []
    if not has_endpoint:
        assert result['status'] == 'deferred_existing_source_window'
        assert captures == [] and index.read_bytes() == initial
        return
    assert result['status'] == 'candidate_outcome_retained'
    assert result['horizon_hours'] == 1 and result['source_packets_reused'] == 1
    assert len(captures) == 1 and captures[0]['remaining'] is args['remaining']
    ref = loads(index.read_bytes())['origins'][result['retention_id']]
    report = loads(gzip.decompress(Path(ref['report_path']).read_bytes()))
    inputs = report['score']['inputs']
    assert inputs['hour_sources'] == {}
    assert inputs['endpoint_sources'] == {'1': data['endpoint_sources']['1']}
    assert inputs['outcome_configuration'] == data['outcome_configuration']


@pytest.mark.parametrize('missing_source', [False, True])
def test_busy_cycle_reuses_only_complete_retained_packets(scheduled, missing_source, monkeypatch):
    args, data, calls = scheduled
    owner = args['owner_store']
    run(**args)
    calls.clear()
    index_path = owner / 'outcomes/multiday-index.json'
    before = index_path.read_bytes()
    ref = next(iter(loads(before)['origins'].values()))
    old_report = Path(ref['report_path'])
    old_bytes = old_report.read_bytes()
    target = clock(data['state']['forecast']['origin']) + timedelta(hours=6)

    import os
    scandir = os.scandir
    def bounded_scandir(path):
        if path == owner / 'forecasts':
            pytest.fail('retained-only cycle performed candidate discovery')
        return scandir(path)
    monkeypatch.setattr(os, 'scandir', bounded_scandir)

    def lookup(at):
        assert at == target
        return (None if missing_source else data['hour_sources']['6'], data['endpoint_sources']['6'])

    def forbidden(*args, **kwargs):
        pytest.fail('retained-only scoring attempted an acquisition')

    result = run(**{**args, 'connect': forbidden, 'capture_hour': forbidden,
                    'fetch_endpoint': forbidden, 'collect_configuration': forbidden,
                    'retained_packets': lookup})
    assert result['source_queries'] == 0
    assert calls == []
    assert old_report.read_bytes() == old_bytes
    if missing_source:
        assert result['status'] == 'deferred_existing_source_window'
        assert index_path.read_bytes() == before
    else:
        assert result['status'] == 'candidate_outcome_retained'
        assert result['source_packets_reused'] == 2
        assert result['horizon_hours'] == 6
        latest = next(iter(loads(index_path.read_bytes())['origins'].values()))
        report = loads(gzip.decompress(Path(latest['report_path']).read_bytes()))
        assert report['score']['inputs']['hour_sources']['6'] == data['hour_sources']['6']
        assert report['score']['inputs']['endpoint_sources']['6'] == data['endpoint_sources']['6']
        assert report['score']['inputs']['outcome_configuration'] == data['outcome_configuration']


@pytest.mark.parametrize('source_reads', [0, 2])
@pytest.mark.parametrize(('discovery_deferred', 'seconds_after_discovery', 'second_error'), [
    (False, 28, False), (False, 27, False), (False, 28, True), (True, 28, False),
])
def test_shared_scorer_finishes_discovery_before_an_optional_second_retained_pass(
        tmp_path, monkeypatch, source_reads, discovery_deferred, seconds_after_discovery, second_error):
    import household_calibrated_score as scorer
    import household.multiday_schedule as schedule
    import household.shared_energy_schedule as shared
    import household_capture as capture

    monkeypatch.setattr(Path, 'home', lambda: tmp_path)
    monkeypatch.setattr(capture, '_connection', lambda *a, **kw: pytest.fail('live reader configured'))
    packet_lookup_calls = []
    sequence = []
    elapsed = [0]
    monkeypatch.setattr(scorer.time, 'monotonic', lambda: elapsed[0])

    def packets(**kw):
        packet_lookup_calls.append(kw)
        return (None, None)

    def scheduled_run(**kw):
        assert kw['scan_ready_retained'] is bool(source_reads)
        assert kw['connect'] is None
        pass_id = len(packet_lookup_calls)+1
        kw['retained_packets']('candidate target')
        sequence.append(pass_id)
        if pass_id == 2 and second_error:
            raise TimeoutError('second pass reached its resource boundary')
        return {'status': 'candidate_outcome_retained', 'source_queries': 0, 'report_id': str(pass_id)}

    monkeypatch.setattr(shared, 'retained_source_packets', packets, raising=False)
    monkeypatch.setattr(schedule, 'run', scheduled_run)

    def discover(**kw):
        assert sequence == [1]
        sequence.append('discovery')
        elapsed[0] = 60-seconds_after_discovery
        if discovery_deferred:
            raise TimeoutError('marker discovery exceeded remaining budget')
        return {'status': 'scanned', 'scanned_markers': 4, 'enrolled_origins': 1}

    monkeypatch.setattr(schedule, 'discover', discover)
    owner, shared_store = tmp_path / 'owner', tmp_path / 'shared'
    result = scorer._candidate_work(state=owner, clock=lambda: 'now', guard=lambda: None,
        deadline=60, source_reads=source_reads, shared_store=shared_store)
    assert result['source_queries'] == 0
    assert result['status'] == 'candidate_outcome_retained'
    assert result['report_id'] == '1'
    if discovery_deferred:
        assert result['discovery'] == {'status': 'deferred', 'reason': 'TimeoutError'}
    else:
        assert result['discovery']['enrolled_origins'] == 1
    attempts_second = not discovery_deferred and seconds_after_discovery>=28
    assert sequence == ([1, 'discovery', 2] if attempts_second else [1, 'discovery'])
    if not attempts_second:
        assert 'second_retained' not in result
    elif second_error:
        assert result['second_retained'] == {'status': 'deferred_candidate_outcome', 'reason': 'TimeoutError'}
    else:
        assert result['second_retained']['report_id'] == '2'
    assert all(call['owner_store']==owner and call['shared_store']==shared_store for call in packet_lookup_calls)


def test_shared_scorer_retains_two_ordered_reports_and_original_sources(scheduled, tmp_path, monkeypatch):
    import component_household_worker
    import household_calibrated_score as scorer
    import household_capture
    from household import shared_energy_schedule

    args, data, calls = scheduled
    owner = args['owner_store']
    before = {path:path.read_bytes() for path in owner.rglob('*') if path.is_file()}
    from household.multiday_schedule import discover
    discover(owner_store=owner, guard=lambda:None, reserve=lambda _:None)
    monkeypatch.setattr(Path, 'home', lambda: tmp_path)
    monkeypatch.setattr(scorer.time, 'monotonic', lambda: 0)
    monkeypatch.setattr(component_household_worker, 'capacity', lambda *a, **kw: None)
    monkeypatch.setattr(household_capture, '_connection', lambda *a, **kw: pytest.fail('live reader configured'))
    from household import energy_configuration_capture
    monkeypatch.setattr(energy_configuration_capture, 'collect_configuration', args['collect_configuration'])
    origin = clock(data['candidate']['origin'])

    def packets(*, target, **context):
        horizon = str(int((target-origin).total_seconds()/3600))
        return data['hour_sources'].get(horizon), data['endpoint_sources'].get(horizon)

    monkeypatch.setattr(shared_energy_schedule, 'retained_source_packets', packets)
    result = scorer._candidate_work(state=owner, clock=args['clock_now'], guard=lambda:None,
        deadline=60, source_reads=2, shared_store=tmp_path/'shared')
    assert result['horizon_hours'] == 1
    assert result['second_retained']['horizon_hours'] == 6
    assert result['source_queries'] == result['second_retained']['source_queries'] == 0
    assert calls == []
    assert all(path.read_bytes()==original for path,original in before.items())
    reports = [loads(gzip.decompress(path.read_bytes())) for path in (owner/'outcomes').glob('*'+SUFFIX)]
    assert {report['report_id'] for report in reports} == {result['report_id'],result['second_retained']['report_id']}
    head, = loads((owner/'outcomes'/'multiday-index.json').read_bytes())['origins'].values()
    latest = loads(gzip.decompress(Path(head['report_path']).read_bytes()))
    assert latest['report_id'] == result['second_retained']['report_id']
    assert latest['score']['inputs']['endpoint_sources']['1'] == data['endpoint_sources']['1']
    assert latest['score']['inputs']['endpoint_sources']['6'] == data['endpoint_sources']['6']


def test_shared_scorer_keeps_the_core_result_when_the_candidate_lock_is_busy(tmp_path, monkeypatch):
    import household_calibrated_score as scorer
    import household.shared_energy_schedule as shared

    state = tmp_path / 'owner'
    outcomes = state / 'outcomes'
    outcomes.mkdir(parents=True, mode=0o700)
    monkeypatch.setattr(shared, 'run', lambda **kw: {'status': 'shared_ready', 'source_queries': 0})
    monkeypatch.setattr(scorer, '_candidate_work', lambda **kw: pytest.fail('candidate index was not locked'))
    with scorer.collector_lock(outcomes / 'worker.lock'):
        result = scorer._run_shared(state=state, view=None, shared_store=tmp_path / 'shared',
                                    multiday_candidates=True, clock=lambda: None)
    assert result['status'] == 'shared_ready'
    assert result['multiday_candidates'] == {
        'status': 'deferred_candidate_outcome', 'reason': 'BlockingIOError', 'automatic_actuation': False}
    assert not (outcomes / 'multiday-index.json').exists()


def test_priority_skips_current_and_enrolled_and_expires_on_archive_change(monkeypatch):
    from household.multiday_schedule import _priority_marker
    names = [f'{i:064x}.multiday-retention-v2.json' for i in range(3)]
    index = dict(origins={'active': dict(marker_sha256='a'*64)})
    hints = ','.join([identity({}), *(n[:64]+':'+c*64 for n,c in zip(names,'abc'))])
    key = 'EARTHSHIP_MULTIDAY_PRIORITY'
    monkeypatch.setenv(key, hints)
    assert _priority_marker(index, names, names[1]) == (names[2], 'c'*64)
    assert _priority_marker(index, names[:2], names[1]) is None
    assert _priority_marker(dict(index, archive={'00':'e'*64}), names, None) is None
    for invalid in ('', hints+',bad', hints*65, identity({})+',../invalid:'+('d'*64)):
        monkeypatch.setenv(key, invalid)
        assert _priority_marker(index, names, None) is None


@pytest.mark.parametrize('priority_slot', [0, 3, 4])
def test_priority_scan_never_jumps_or_repeats_cursor_entries(tmp_path, monkeypatch, priority_slot):
    from household import multiday_schedule as schedule

    folder = tmp_path / 'forecasts'
    folder.mkdir()
    names = [f'{i:064x}.multiday-retention-v2.json' for i in range(6)]
    for name in names:
        (folder / name).touch()
    index = dict(cursor=None, origins={})
    monkeypatch.setattr(schedule, '_writer_marker_hint', lambda *a: dict(receipt_id=names[5][:64]))
    hint = names[priority_slot]
    monkeypatch.setenv('EARTHSHIP_MULTIDAY_PRIORITY', identity({})+','+hint[:64]+':'+'c'*64)
    calls = []

    def enroll(owner, current, name, guard, selection, **kwargs):
        calls.append(name)
        if len(calls) == 2:
            assert kwargs == dict(marker_pin='c'*64)
        return True

    monkeypatch.setattr(schedule, '_enroll_marker', enroll)
    assert schedule._discover(tmp_path, index, lambda: None) == 4
    ordinary = [n for n in names if n != hint][:2]
    assert calls == [names[5], hint, *ordinary]
    assert index['cursor'] == ordinary[-1]


def test_priority_refuses_changed_marker_before_reading_receipt(tmp_path):
    from household import multiday_schedule as schedule

    folder = tmp_path / 'forecasts'
    folder.mkdir()
    path = folder / ('a'*64 + '.multiday-retention-v2.json')
    path.write_bytes(b'changed')
    path.chmod(0o600)
    index = dict(origins={}, cursor=None)
    assert not schedule._enroll_marker(tmp_path, index, path.name, lambda: None, None,
                                       marker_pin=sha256(b'original').hexdigest())
    assert index == dict(origins={}, cursor=None)


def test_stale_priority_pin_cannot_monopolize_later_discoveries(tmp_path, monkeypatch):
    from household import multiday_schedule as schedule

    folder = tmp_path / 'forecasts'
    folder.mkdir()
    names = [f'{i:064x}.multiday-retention-v2.json' for i in range(24)]
    for name in names:
        (folder / name).touch()
    first, second, offer = names[-3:]
    hints = [identity({}), first[:64]+':'+'a'*64, second[:64]+':'+'b'*64]
    monkeypatch.setenv('EARTHSHIP_MULTIDAY_PRIORITY', ','.join(hints))
    monkeypatch.setattr(schedule, '_writer_marker_hint', lambda *a: dict(receipt_id=offer[:64]))
    index = dict(cursor=None, origins={})
    calls = []

    def enroll(owner, current, name, guard, selection, **kwargs):
        calls.append(name)
        if name == first:
            assert kwargs == {'marker_pin': 'a'*64}
            return False
        if name == second:
            assert kwargs == {'marker_pin': 'b'*64}
            current['origins']['old'] = dict(marker_sha256='b'*64)
        return True

    monkeypatch.setattr(schedule, '_enroll_marker', enroll)
    for batch in range(3):
        calls.clear()
        assert schedule._discover(tmp_path, index, lambda: None) == 4
        assert calls[0] == offer and calls[2:] == names[2*batch:2*batch+2]
        assert index['cursor'] == calls[-1]
    assert calls[1] == second and set(index['origins']) == {'old'}

@pytest.mark.parametrize('mature',[False, True])
def test_shared_fallback_reuses_only_pending_requirements_under_the_same_lock(
        scheduled, tmp_path, monkeypatch, mature):
    """A second pass reads the chosen packets again, never every original."""
    import component_household_worker
    import household_calibrated_score as scorer
    import household_capture
    import household_battery_source
    import household_ac_load_window
    from household import energy_configuration_capture, multiday_schedule as schedule, shared_energy_schedule

    args, data, calls = scheduled
    owner = args['owner_store']
    schedule.discover(owner_store=owner, guard=lambda:None, reserve=lambda _:None)
    monkeypatch.setattr(Path, 'home', lambda: tmp_path)
    monkeypatch.setattr(component_household_worker, 'capacity', lambda *a, **kw: None)
    monkeypatch.setattr(household_capture, '_connection', lambda *a, **kw: args['connect'])
    monkeypatch.setattr(household_battery_source, 'fetch_endpoint', args['fetch_endpoint'])
    monkeypatch.setattr(household_ac_load_window, 'capture_hour', args['capture_hour'])
    monkeypatch.setattr(energy_configuration_capture, 'collect_configuration', args['collect_configuration'])
    monkeypatch.setattr(shared_energy_schedule, 'retained_source_packets', lambda **kw:(None, None))
    original = schedule._read_scheduled_origin
    reads = []
    def observe(*args):
        reads.append(args[1])
        return original(*args)
    monkeypatch.setattr(schedule, '_read_scheduled_origin', observe)
    now = data['assessed_at'] if mature else clock(data['state']['published_at']) + timedelta(minutes=30)
    def acquire():
        return scorer._candidate_work(state=owner, clock=lambda:now, guard=lambda:None,
            deadline=time.monotonic()+75, source_reads=0, shared_store=tmp_path/'shared')

    result = acquire()
    assert result.get('source_queries') == int(mature), result
    if mature:
        assert result['status']=='candidate_outcome_retained' and result['horizon_hours']==1
        assert calls==[('soc',1)]
        assert len(reads)==2 and reads[0]==reads[1]
    else:
        assert result['status']=='awaiting_mature_candidate'
        assert len(reads)==1 and not calls
        # A later invocation cannot skip validation, even with identical clocks.
        assert acquire()['status']=='awaiting_mature_candidate'
        assert len(reads)==2 and reads[0]==reads[1]
