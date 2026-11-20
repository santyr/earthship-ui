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
    outer=len(compressed)+sum(len(v.encode()) for v in source['sources'].values())+4*1024**2
    monkeypatch.setattr(replay,'MAX_SCRATCH',outer+1)
    monkeypatch.setattr(replay.subprocess,'run',lambda *a,**kw:pytest.fail('aggregate scratch refusal must precede child'))
    with pytest.raises(ValueError,match='scratch budget'):replay.replay_retained_score(owner_store=owner,report_path=Path(ref['report_path']),report_sha256=ref['report_sha256'],interpreter=sys.executable,scratch=args['scratch'])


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
    def original(owner,ref,guard):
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
