"""Exercise only the pre-dispatch capacity decision with a simulated clock and pool."""
from contextlib import contextmanager
import os
from types import SimpleNamespace

import pytest

import household_cycle_deploy as deploy
import household_job_launch as launch
from household_job_budget import AdmissionDeferred, MiB
import household_job_pool as pool
import household_native_lifecycle as life


def _setup(monkeypatch):
    ctx=SimpleNamespace(t=0.,busy=8,locked=False,starts=0,attempts=[],delays=[],checks=[],before=[],events=[],
                        blocker=None,host=9510*MiB,drift=0,guard=None,late=False,overlap=False)
    def wait(seconds):
        assert not ctx.locked and not ctx.starts
        ctx.delays.append(seconds);ctx.t+=seconds+ctx.drift
    @contextmanager
    def gate(path,*,seconds=15):
        assert 0 < seconds <= 15 and not ctx.locked
        if ctx.t>0:assert seconds<=10-ctx.t
        if ctx.blocker=='lock':raise AdmissionDeferred('another admission')
        ctx.locked=True
        try:yield lambda:ctx.events.append('identity')
        finally:ctx.locked=False
    def values(location):
        assert ctx.locked
        if ctx.blocker=='metadata':raise ValueError('invalid counters')
        ctx.attempts.append(ctx.t)
        # Full commitments in MiB, with separate memory already charged to the parent.
        jobs={'learner':{'limit_bytes':832*MiB,'used_bytes':505*MiB}}
        for index in range(3 if ctx.t<ctx.busy else 2):
            jobs[str(index)]={'limit_bytes':768*MiB,'used_bytes':170*MiB}
        if ctx.overlap:jobs[life.VERIFICATION_SLICE]={'limit_bytes':256*MiB,'used_bytes':0}
        if ctx.late and ctx.t>0:ctx.t+=12
        used=2550*MiB+sum(j['used_bytes'] for j in jobs.values())
        return dict(jobs=jobs,pool_used_bytes=used,pool_limit_bytes=6144*MiB)
    def show(*args):
        if args[0]=='show':
            u=os.getuid()
            return f'/user.slice/user-{u}.slice/user@{u}.service/earthship.slice/earthship-work.slice'
        assert args==('start','test-owner.service') and ctx.locked
        ctx.events.append('start');ctx.starts+=1
        if ctx.blocker=='uncertain':raise AdmissionDeferred('unknown dispatch outcome')
        if ctx.blocker=='manager':raise TimeoutError('manager timeout')
    def pressure():
        assert ctx.locked
        ctx.checks.append(ctx.t)
        if ctx.blocker=='psi' or (ctx.blocker=='later' and ctx.t>0):
            raise pool.HostPressureDeferred('pressure',metric='pressure',value=3.,threshold=1.)
    def pending():
        assert not ctx.locked
        if ctx.guard:ctx.guard()
    def before():
        assert ctx.locked and not ctx.starts
        ctx.before.append(ctx.t);ctx.events.append('before')
        if ctx.blocker=='callback':raise AdmissionDeferred('handoff budget unavailable')
    def counters(path):
        if ctx.blocker=='accounting':raise ValueError('changed owner')
        return {'memory.swap.max':0,'memory.max':256*MiB,'pids.max':24}[path.name]
    monkeypatch.setattr(life,'time',SimpleNamespace(monotonic=lambda:ctx.t,sleep=wait))
    monkeypatch.setattr(deploy,'_systemctl',show)
    monkeypatch.setattr(launch,'admission_gate',gate)
    monkeypatch.setattr(pool,'read_pool',values)
    monkeypatch.setattr(pool,'available_memory',lambda:ctx.host)
    monkeypatch.setattr(pool,'_counter',counters)
    monkeypatch.setattr(pool,'check_host_pressure',pressure)
    ctx.run=lambda:life.start_owner('test-owner.service',before_start=before,check_pending=pending)
    return ctx


def test_child_exit_makes_space_before_one_start(monkeypatch):
    env=_setup(monkeypatch)
    env.run()
    assert env.starts==1 and env.before==[8]
    assert env.delays==[1]*8 and env.attempts==env.checks==list(range(9))
    assert env.events[-4:]==['identity','before','start','identity']


def test_immediate_grant_unchanged(monkeypatch):
    env=_setup(monkeypatch);env.busy=0
    env.run()
    assert not env.delays and env.starts==1 and env.before==[0]


def test_no_long_wait_or_lease_extension(monkeypatch):
    env=_setup(monkeypatch);env.busy=11
    with pytest.raises(AdmissionDeferred,match='insufficient shared RAM headroom'):env.run()
    assert not env.before and not env.starts and env.t<=10
    assert len(env.attempts)<=11 and not env.locked


def test_clock_jump_after_sleep_does_not_dispatch(monkeypatch):
    env=_setup(monkeypatch);env.drift=14
    with pytest.raises(AdmissionDeferred):env.run()
    assert not env.before and not env.starts and len(env.delays)==1


def test_admission_overrun_cannot_dispatch(monkeypatch):
    env=_setup(monkeypatch);env.busy=1;env.late=True
    with pytest.raises(AdmissionDeferred):env.run()
    assert not env.before and not env.starts


def test_recheck_stops_wait_on_earlier_deadline_or_changed_source(monkeypatch):
    env=_setup(monkeypatch)
    def check():
        if env.t>=2:raise TimeoutError('original deadline')
    env.guard=check
    with pytest.raises(TimeoutError,match='original deadline'):env.run()
    assert env.t==2 and not env.before and not env.starts


@pytest.mark.parametrize('problem,exc',[
    ('host',AdmissionDeferred),('psi',pool.HostPressureDeferred),
    ('lock',AdmissionDeferred),('metadata',ValueError),('overlap',AdmissionDeferred)])
def test_protected_failure_is_immediate(monkeypatch,problem,exc):
    env=_setup(monkeypatch);env.blocker=problem
    if problem=='host':env.host=6600*MiB
    if problem=='overlap':env.overlap=True
    with pytest.raises(exc):env.run()
    assert not env.starts and not env.before and not env.delays


def test_new_pressure_after_wait_stops_without_dispatch(monkeypatch):
    env=_setup(monkeypatch);env.blocker='later'
    with pytest.raises(pool.HostPressureDeferred):env.run()
    assert env.t==1 and not env.before and not env.starts


@pytest.mark.parametrize('problem,exc,starts',[
    ('uncertain',AdmissionDeferred,1),('manager',TimeoutError,1),
    ('callback',AdmissionDeferred,0),('accounting',ValueError,1)])
def test_never_retry_ambiguous_or_changed_start(monkeypatch,problem,exc,starts):
    env=_setup(monkeypatch);env.blocker=problem;env.busy=1
    with pytest.raises(exc):env.run()
    assert env.delays==[1] and env.before==[1] and env.starts==starts


def test_plain_call_preserves_single_admission(monkeypatch):
    env=_setup(monkeypatch)
    with pytest.raises(AdmissionDeferred):life.start_owner('test-owner.service')
    assert not env.delays and not env.starts


@pytest.mark.parametrize("fault",[
    "changed","guard","late","released","concurrent","late_release","late_status","successful"])
def test_pending_recheck_keeps_first_ownership_boundary(tmp_path,monkeypatch,fault):
    from test_native_activation_reservation import reservation_constructor_fixture
    import household_native_training as training
    module,_,state,previous,start=reservation_constructor_fixture(tmp_path,monkeypatch)
    clock=[0.]
    attempts=[]
    def guard():
        if clock[0]>0 and fault=="guard":raise RuntimeError("pressure")
    monkeypatch.setattr(module,'time',SimpleNamespace(monotonic=lambda:clock[0],sleep=lambda s:None))
    monkeypatch.setattr(training,"effective_selection",lambda: dict(previous,deployment_sha256="f"*64) if fault=="changed" and clock[0] else previous)
    def pending(unit,*,before_start,check_pending):
        area,=(state/'activation-reservations').iterdir()
        first=module.read(area/'request.json')
        assert not attempts and not first['start_attempted'] and first['expires']==600
        clock[0]=8.
        if fault=="late":clock[0]=600.
        if fault=="released":
            module.save(area/'request.json',dict(first,phase="release"))
        if fault=="concurrent":
            module.save(area/'status.json',dict(phase='other'))
        check_pending()
        assert not attempts and module.read(area/'request.json')==first
        if fault=="late_release":
            module.save(area/'request.json',dict(first,phase="release"))
        if fault=="late_status":
            module.save(area/'status.json',dict(phase='other'))
        start(unit,before_start=before_start)
    monkeypatch.setattr(module,'start_owner',pending)
    def reserve():
        return module.Reservation(state,tmp_path/'run',previous,guard=guard,before_launch=lambda:attempts.append(clock[0]))
    if fault=="successful":
        held=reserve()
        assert attempts==[8] and module.read(held.request)['expires']==600
        assert module.read(held.status)['phase']=='reserved'
    else:
        with pytest.raises((RuntimeError,ValueError,TimeoutError,AdmissionDeferred)):reserve()
        assert not attempts
        area,=(state/'activation-reservations').iterdir()
        if fault in ("released","late_release"):
            assert module.read(area/'request.json')['phase']=='release'
            assert not (area/'status.json').exists()
            assert not module._finished_attempt(area)
        elif fault in ("concurrent","late_status"):
            assert module.read(area/'status.json')=={'phase':'other'}
            assert not module.read(area/'request.json')['start_attempted']
            assert not module._finished_attempt(area)
        else:
            assert module.read(area/'status.json')['phase']=='never_armed'
            assert module._finished_attempt(area)
