"""Transient admission must not strand a successfully activated family."""
import pytest
from household_job_budget import AdmissionDeferred,admit_memory,MiB
from household_native_lifecycle import _admit_cleanup_verification


def test_measured_refusal_recovers_after_competing_scope_exits_without_budget_growth():
    elapsed=[0];attempts=[];executions=[]
    # Literal counters from the natural cleanup refusal, not a later sample.
    jobs={'other':dict(limit_bytes=805306368,used_bytes=122724352),
          'learner':dict(limit_bytes=536870912,used_bytes=205946880),
          'manager':dict(limit_bytes=268435456,used_bytes=57659392)}
    def launch(*,seconds,mark_started):
        attempts.append((elapsed[0],seconds))
        active=jobs if elapsed[0]<5 else {k:v for k,v in jobs.items() if k!='other'}
        memory=admit_memory(available_bytes=11101908992,pool_limit_bytes=6442450944,
            pool_used_bytes=5083541504,jobs=active,minimum_bytes=256*MiB,
            preferred_bytes=256*MiB,reserve_bytes=3221225472)
        mark_started();executions.append(memory);elapsed[0]+=12
        return 0
    result=_admit_cleanup_verification(launch,deadline=24,guard=lambda:None,
        monotonic=lambda:elapsed[0],sleep=lambda n:elapsed.__setitem__(0,elapsed[0]+n))
    assert result==0 and executions==[256*MiB] and elapsed[0]==17
    assert attempts==[(i,24-i) for i in range(6)]


def test_permanent_refusal_has_finite_attempts_and_preserves_last_admission_error():
    elapsed=[0];attempts=[]
    def launch(**kwargs):attempts.append(kwargs['seconds']);raise AdmissionDeferred('original RAM refusal')
    with pytest.raises(AdmissionDeferred,match='original RAM refusal'):
        _admit_cleanup_verification(launch,deadline=24,guard=lambda:None,
            monotonic=lambda:elapsed[0],sleep=lambda n:elapsed.__setitem__(0,elapsed[0]+n))
    assert elapsed[0]==23 and attempts==list(range(24,0,-1))


@pytest.mark.parametrize('failure',[ValueError('changed original'),KeyboardInterrupt(),TimeoutError('worker deadline')])
def test_non_admission_failure_is_never_retried(failure):
    calls=[]
    def launch(**kwargs):calls.append(kwargs);raise failure
    with pytest.raises(type(failure)):
        _admit_cleanup_verification(launch,deadline=24,guard=lambda:None,monotonic=lambda:0,
            sleep=lambda n:pytest.fail('must not retry validation/cancellation/timeout'))
    assert len(calls)==1


def test_post_start_pressure_is_not_retried():
    calls=[]
    def launch(*,seconds,mark_started):
        calls.append(seconds);mark_started();raise AdmissionDeferred('running verifier pressure')
    with pytest.raises(AdmissionDeferred,match='running verifier pressure'):
        _admit_cleanup_verification(launch,deadline=24,guard=lambda:None,monotonic=lambda:0,
            sleep=lambda n:pytest.fail('started verifier must not repeat'))
    assert calls==[24]


def test_guard_change_during_wait_prevents_another_admission():
    elapsed=[0];calls=[]
    def guard():
        if elapsed[0]>=1:raise ValueError('source changed')
    def launch(**kwargs):calls.append(kwargs);raise AdmissionDeferred('busy')
    with pytest.raises(ValueError,match='source changed'):
        _admit_cleanup_verification(launch,deadline=24,guard=guard,monotonic=lambda:elapsed[0],
            sleep=lambda n:elapsed.__setitem__(0,elapsed[0]+n))
    assert len(calls)==1


def test_expired_window_never_launches_or_sleeps():
    with pytest.raises(TimeoutError,match='bounded family verification expired'):
        _admit_cleanup_verification(lambda **kw:pytest.fail('expired'),deadline=24,guard=lambda:None,
            monotonic=lambda:24,sleep=lambda n:pytest.fail('expired'))


@pytest.mark.parametrize('mode',['prearm','cleanup','started'])
def test_existing_family_verifier_wires_only_cleanup_prestart_retry(tmp_path,monkeypatch,mode):
    import os
    from pathlib import Path
    from types import SimpleNamespace
    import household_native_lifecycle as life
    import household_job_launch as jobs
    import household_job_pool as pool
    import household_cycle_deploy as deploy
    elapsed=[0];calls=[];family=tmp_path/'family';family.mkdir()
    request=tmp_path/'request.json';data={'fixture':'original'};life.save(request,data)
    monotonic=lambda:elapsed[0]
    sleep=lambda n:elapsed.__setitem__(0,elapsed[0]+n)
    monkeypatch.setattr(life,'time',SimpleNamespace(monotonic=monotonic,sleep=sleep))
    original=life._admit_cleanup_verification
    monkeypatch.setattr(life,'_admit_cleanup_verification',lambda launch,**kwargs:original(launch,monotonic=monotonic,sleep=sleep,**kwargs))
    monkeypatch.setattr(life,'verify_sources',lambda *args,**kwargs:None)
    monkeypatch.setattr(pool,'check_host_pressure',lambda:None)
    monkeypatch.setattr(deploy,'_systemctl',lambda *args:f'/user.slice/user-{os.getuid()}.slice/user@{os.getuid()}.service/earthship.slice/earthship-work.slice')
    monkeypatch.setattr(jobs,'start_scope',lambda *args,**kwargs:object())
    def launch(command,**kwargs):
        calls.append(kwargs)
        assert kwargs['minimum_bytes']==kwargs['preferred_bytes']==256*MiB
        assert kwargs['tasks']==24 and kwargs['production'] is True
        if mode=='started':
            kwargs['spawn'](command);raise AdmissionDeferred('post-start')
        if len(calls)==1:raise AdmissionDeferred('pre-start')
        output=Path(command[command.index('--verification-output')+1])
        life.save(output,dict(schema='earthship-native-family-check/v1',request_sha256=life._request_pin(data),
            family=str(family),effective=True,result={'verified':'unchanged existing validator'}))
        return 0
    monkeypatch.setattr(jobs,'launch_job',launch)
    if mode=='cleanup':
        assert life._verify_family(tmp_path,family,effective=True)=={'verified':'unchanged existing validator'}
        assert [c['seconds'] for c in calls]==[24,23] and elapsed[0]==1
    else:
        with pytest.raises(AdmissionDeferred):life._verify_family(tmp_path,family,effective=mode=='started')
        assert len(calls)==1 and elapsed[0]==0
