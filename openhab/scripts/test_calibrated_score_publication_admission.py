import pytest
from household.codec import canonical
import household_calibrated_score as scorer
from test_household_profiled_outcomes import originals


@pytest.fixture
def publication(tmp_path):
    root=tmp_path/'owner';root.mkdir(mode=0o700);store=root/'outcomes';store.mkdir(mode=0o700);view=tmp_path/'performance.json'
    index=store/'index.json'
    for path,raw in [(index,b'{"old":"index"}'),(view,b'{"old":"report"}')]:path.write_bytes(raw);path.chmod(0o600)
    return dict(state=root,index_path=index,index={'schema':'earthship-calibrated-outcome-index/v1','origins':{}},view=view,report={'generated_at':'2026-11-01T00:00:00+00:00','counter':1},guard=lambda:None)


def test_quota_refusal_keeps_prior_index_and_report(publication,monkeypatch):
    import component_household_worker as worker
    before={p:p.read_bytes() for p in [publication['index_path'],publication['view']]}
    def refuse(*a,**kw):raise ValueError('quota exhausted')
    monkeypatch.setattr(worker,'capacity',refuse)
    with pytest.raises(ValueError,match='quota'):scorer._publish_reporting(**publication)
    assert all(p.read_bytes()==raw for p,raw in before.items())
    assert len(list((publication['state']/'outcomes').iterdir()))==1


def test_guard_refusal_after_admission_keeps_prior_checkpoints(publication,monkeypatch):
    import component_household_worker as worker
    seen=[];before=publication['view'].read_bytes()
    monkeypatch.setattr(worker,'capacity',lambda *a,**kw:seen.append('admitted'))
    def guard():
        if seen:raise TimeoutError('deadline after admission')
    publication['guard']=guard
    with pytest.raises(TimeoutError):scorer._publish_reporting(**publication)
    assert publication['view'].read_bytes()==before and publication['index_path'].read_bytes()==b'{"old":"index"}'


def test_callbacks_cannot_rebase_admitted_report_clock(publication,monkeypatch):
    import component_household_worker as worker
    expected=canonical(publication['report']);expected_index=canonical(publication['index'])
    def mutate(*a,**kw):
        assert kw["write_buckets"] == ("outcomes",)
        publication['report']['generated_at']='2099-01-01T00:00:00Z';publication['index']['origins']['invented']={}
    monkeypatch.setattr(worker,'capacity',mutate)
    scorer._publish_reporting(**publication)
    assert publication['view'].read_bytes()==expected and publication['index_path'].read_bytes()==expected_index


@pytest.mark.parametrize('field,limit',[('index',1048576),('report',32768)])
def test_reader_bounds_apply_before_any_publication(publication,field,limit):
    publication[field]={'oversized':'x'*limit}
    with pytest.raises(ValueError,match='bounded calibrated reporting'):scorer._publish_reporting(**publication)
    assert publication['index_path'].read_bytes()==b'{"old":"index"}' and publication['view'].read_bytes()==b'{"old":"report"}'


def test_real_owner_admission_preserves_original_payloads(publication):
    expected=canonical(publication['report']);scorer._publish_reporting(**publication)
    assert publication['view'].read_bytes()==expected
    assert list(publication['state'].glob('outcomes/.*'))==[]


def test_score_quota_refusal_creates_no_original(tmp_path,monkeypatch):
    import component_household_worker as worker
    root=tmp_path/'owner';root.mkdir(mode=0o700);store=root/'outcomes';store.mkdir(mode=0o700)
    def refuse(*a,**kw):raise ValueError('quota exhausted')
    monkeypatch.setattr(worker,'capacity',refuse)
    with pytest.raises(ValueError,match='quota'):scorer._retain_score_pair(state=root,store=store,score={},clock=lambda:pytest.fail('verification before score retention'),guard=lambda:None)
    assert list(store.iterdir())==[]


def test_score_verification_clock_follows_original_retention(tmp_path,monkeypatch,originals):
    from test_household_calibrated_outcomes import context
    api,args=context(tmp_path,monkeypatch,originals);score=api(**args)
    root=tmp_path/'owner';root.mkdir(mode=0o700);store=root/'outcomes';store.mkdir(mode=0o700);before=canonical(score)
    def clock():
        assert len(list(store.glob('*'+scorer.SCORE_SUFFIX)))==1
        return args['assessed_at']
    file_pin,sample_pin=scorer._retain_score_pair(state=root,store=store,score=score,clock=clock,guard=lambda:None)
    ref=dict(score_file_sha256=file_pin,sample_sha256=sample_pin)
    assert canonical(scorer._read_score(store,ref))==before
    assert scorer._read_sample(store,ref)['verified_at']==args['assessed_at'].isoformat()


def test_late_sample_admission_refusal_keeps_score_original_and_prior_checkpoints(tmp_path,monkeypatch,originals):
    import component_household_worker as worker
    from test_household_calibrated_outcomes import context
    api,args=context(tmp_path,monkeypatch,originals);score=api(**args)
    root=tmp_path/'owner';root.mkdir(mode=0o700);store=root/'outcomes';store.mkdir(mode=0o700)
    index=store/'index.json';view=tmp_path/'report.json'
    for p in [index,view]:p.write_bytes(b'original checkpoint');p.chmod(0o600)
    admitted=[];actual_capacity=worker.capacity
    def reserve(*a,**kw):
        assert kw["write_buckets"] == ("outcomes",)
        admitted.append(True)
        if len(admitted)==2:raise ValueError('sample quota unavailable')
        return actual_capacity(*a,**kw)
    monkeypatch.setattr(worker,'capacity',reserve)
    with pytest.raises(ValueError,match='sample quota'):scorer._retain_score_pair(state=root,store=store,score=score,clock=lambda:args['assessed_at'],guard=lambda:None)
    retained=list(store.glob('*'+scorer.SCORE_SUFFIX));assert len(retained)==1
    assert list(store.glob('*'+scorer.SAMPLE_SUFFIX))==[]
    assert index.read_bytes()==view.read_bytes()==b'original checkpoint'
    assert canonical(scorer._read_score(store,dict(score_file_sha256=retained[0].name.split('.')[0])))==canonical(score)


def test_candidate_reserves_report_and_runtime_package(tmp_path, monkeypatch):
    import time
    import component_household_worker as worker
    import household_capture
    from household import multiday_schedule
    calls = []
    def schedule(**options):
        options['reserve'](123)
        return {'status': 'fixture'}
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(household_capture, "_connection", lambda *a: None)
    monkeypatch.setattr(multiday_schedule, "run", schedule)
    monkeypatch.setattr(worker, "capacity", lambda *a, **kw: calls.append((a, kw['write_buckets'])))
    result = scorer._candidate_work(state=tmp_path, clock=lambda: None, guard=lambda: None,
                                    deadline=time.monotonic()+60, source_reads=0)
    assert result == {'status': 'fixture'}
    assert calls == [((tmp_path, 123), ('outcomes', 'packages'))]
