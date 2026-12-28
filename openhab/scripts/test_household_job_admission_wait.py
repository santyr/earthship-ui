"""Bounded waiting may resample admission, never replay an executed command."""
import pytest
from household_job_budget import AdmissionDeferred,MiB

class Clock:
    def __init__(self):self.now=0;self.sleeps=[]
    def __call__(self):return self.now
    def sleep(self,seconds):self.sleeps.append(seconds);self.now+=seconds

def run(command,**kwargs):
    from household_job_run import launch_with_admission_wait
    return launch_with_admission_wait(command,**kwargs)

def test_default_is_immediate_deferral():
    clock=Clock();calls=[]
    def launch(*args,**kwargs):calls.append(kwargs);raise AdmissionDeferred('busy')
    with pytest.raises(AdmissionDeferred):run(['/usr/bin/true'],launch=launch,clock=clock,sleep=clock.sleep)
    assert len(calls)==1 and clock.sleeps==[]

def test_refused_prestart_resamples_then_spawns_once_with_original_budget():
    clock=Clock();calls=[];spawns=[]
    budget=dict(minimum_bytes=512*MiB,preferred_bytes=2048*MiB,child_minimum_bytes=256*MiB,tasks=48,seconds=1800,production=True)
    def spawn(*args,**kwargs):spawns.append((args,kwargs));return object()
    def launch(command,**kwargs):
        calls.append(kwargs)
        if len(calls)==1:raise AdmissionDeferred('busy')
        kwargs['spawn'](command,unit='fixture',memory_bytes=512*MiB,production=True,tasks=48,seconds=1800)
        return 0
    assert run(['/usr/bin/true'],wait_seconds=120,launch=launch,spawn=spawn,clock=clock,sleep=clock.sleep,**budget)==0
    assert clock.sleeps==[2] and len(spawns)==1 and len(calls)==2
    assert all({k:v for k,v in call.items() if k!='spawn'}==budget for call in calls)

def test_deadline_never_launches_another_attempt_after_wait_expires():
    clock=Clock();attempts=[]
    def launch(*args,**kwargs):attempts.append(clock());raise AdmissionDeferred('still busy')
    with pytest.raises(AdmissionDeferred,match='still busy'):
        run(['/usr/bin/true'],wait_seconds=3,launch=launch,clock=clock,sleep=clock.sleep)
    assert attempts==[0,2] and clock.sleeps==[2,1] and clock()==3

@pytest.mark.parametrize('when',['first','after_defer'])
@pytest.mark.parametrize('admitted_at',[5,6])
def test_wait_deadline_is_rechecked_at_spawn_after_slow_admission(when,admitted_at):
    clock=Clock();attempts=[];spawns=[]
    def spawn(*a,**kw):spawns.append(True);return object()
    def launch(command,**kwargs):
        attempts.append(clock())
        if when=='after_defer' and len(attempts)==1:raise AdmissionDeferred('busy')
        clock.now=admitted_at
        kwargs['spawn'](command)
        return 0
    with pytest.raises(AdmissionDeferred):
        run(['/usr/bin/true'],wait_seconds=5,launch=launch,spawn=spawn,clock=clock,sleep=clock.sleep)
    assert not spawns and len(attempts)==(2 if when=='after_defer' else 1)
    assert clock.sleeps==([2] if when=='after_defer' else [])


def test_zero_wait_preserves_normal_single_admission_start():
    clock=Clock();spawns=[]
    def launch(command,**kwargs):
        clock.now=5;kwargs['spawn'](command);return 0
    assert run(['/usr/bin/true'],wait_seconds=0,launch=launch,spawn=lambda *a,**kw:spawns.append(True),
        clock=clock,sleep=clock.sleep)==0
    assert spawns==[True] and clock.sleeps==[]


def test_wait_expiry_after_spawn_does_not_cancel_or_repeat_started_work():
    clock=Clock();spawns=[]
    def launch(command,**kwargs):
        clock.now=4;kwargs['spawn'](command);clock.now=8;return 75
    assert run(['/usr/bin/true'],wait_seconds=5,launch=launch,spawn=lambda *a,**kw:spawns.append(True),
        clock=clock,sleep=clock.sleep)==75
    assert spawns==[True] and clock.sleeps==[]


def test_expired_spawn_releases_actual_admission_gate_without_creating_a_scope(tmp_path):
    import fcntl,os
    from household_job_launch import launch_job
    from household_job_budget import GiB
    from test_household_job_pool import pool
    root,child=pool(tmp_path)
    for path in child.iterdir():path.unlink()
    child.rmdir();(root/'memory.current').write_text('0')
    gate=tmp_path/'gate.lock';clock=Clock();spawns=[]
    class Process:
        def poll(self):return 0
        def cancel(self):pass
    def spawn(*a,**kw):spawns.append(True);return Process()
    def slow_health():clock.now=5
    with pytest.raises(AdmissionDeferred):
        run(['/usr/bin/true'],wait_seconds=5,launch=launch_job,spawn=spawn,clock=clock,sleep=clock.sleep,
            pool_path=root,lock_path=gate,minimum_bytes=256*MiB,preferred_bytes=256*MiB,
            reserve_bytes=3*GiB,available=lambda:5*GiB,health=slow_health)
    assert spawns==[] and not list(root.glob('earthship-job-*'))
    fd=os.open(gate,os.O_RDWR)
    try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    finally:os.close(fd)


def test_pressure_after_any_spawn_is_not_retried():
    clock=Clock();calls=[];spawns=[]
    def spawn(*args,**kwargs):spawns.append(True);return object()
    def launch(command,**kwargs):
        calls.append(True);kwargs['spawn'](command);raise AdmissionDeferred('running pressure')
    with pytest.raises(AdmissionDeferred,match='running pressure'):
        run(['/usr/bin/true'],wait_seconds=120,launch=launch,spawn=spawn,clock=clock,sleep=clock.sleep)
    assert calls==[True] and spawns==[True] and clock.sleeps==[]

@pytest.mark.parametrize('status',[0,1,75,130])
def test_terminal_child_status_is_returned_without_retry(status):
    clock=Clock();calls=[]
    def launch(*args,**kwargs):calls.append(True);return status
    assert run(['/usr/bin/true'],wait_seconds=120,launch=launch,clock=clock,sleep=clock.sleep)==status
    assert calls==[True] and clock.sleeps==[]

def test_invalid_metadata_is_not_treated_as_temporary_admission():
    clock=Clock()
    def launch(*args,**kwargs):raise ValueError('bad metadata')
    with pytest.raises(ValueError,match='bad metadata'):
        run(['/usr/bin/true'],wait_seconds=120,launch=launch,clock=clock,sleep=clock.sleep)
    assert clock.sleeps==[]

def test_cancellation_during_unreserved_wait_never_spawns():
    calls=[]
    def launch(*args,**kwargs):calls.append(True);raise AdmissionDeferred('busy')
    def sleep(seconds):raise KeyboardInterrupt
    with pytest.raises(KeyboardInterrupt):run(['/usr/bin/true'],wait_seconds=120,launch=launch,clock=lambda:0,sleep=sleep)
    assert calls==[True]

@pytest.mark.parametrize('wait',[-1,True,121,1.5,float('nan'),'5'])
def test_unbounded_or_ambiguous_wait_is_refused_before_launch(wait):
    def forbidden(*args,**kwargs):raise AssertionError('invalid request launched')
    with pytest.raises(ValueError):run(['/usr/bin/true'],wait_seconds=wait,launch=forbidden)

def test_wait_releases_actual_admission_lock_before_resampling(tmp_path):
    import fcntl,os
    from household_job_launch import launch_job
    from test_household_job_pool import pool
    from household_job_budget import GiB
    root,child=pool(tmp_path)
    for p in child.iterdir():p.unlink()
    child.rmdir();(root/'memory.current').write_text('0')
    gate=tmp_path/'gate.lock';clock=Clock();available=[3*GiB];spawned=[]
    class Process:
        def __init__(self):self.polls=0
        def poll(self):self.polls+=1;return None if self.polls==1 else 0
        def authorize(self):pass
        def cancel(self):pass
        def wait(self):return 0
    def spawn(command,*,unit,memory_bytes,**kwargs):
        target=root/unit;target.mkdir();(target/'memory.max').write_text(str(memory_bytes));(target/'memory.swap.max').write_text('0');(target/'memory.current').write_text('0');spawned.append(unit);return Process()
    def sleep(seconds):
        fd=os.open(gate,os.O_RDWR)
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        finally:os.close(fd)
        available[0]=5*GiB;clock.sleep(seconds)
    assert run(['/usr/bin/true'],wait_seconds=10,launch=launch_job,spawn=spawn,clock=clock,sleep=sleep,pool_path=root,lock_path=gate,minimum_bytes=256*MiB,preferred_bytes=256*MiB,reserve_bytes=3*GiB,available=lambda:available[0],health=lambda:None)==0
    assert len(spawned)==1 and clock.sleeps==[2]


@pytest.mark.parametrize('wait',[0,120])
def test_cli_wait_is_opt_in_and_preserves_native_resource_arguments(monkeypatch,wait):
    import os,sys
    import household_job_run as module
    calls=[]
    monkeypatch.setattr(module.subprocess,'check_output',lambda *a,**k:f'/user.slice/user-{os.getuid()}.slice/user@{os.getuid()}.service/earthship.slice/earthship-work.slice\n')
    def immediate(command,**options):calls.append(('immediate',command,options));return 0
    def waiting(command,**options):calls.append(('waiting',command,options));return 0
    monkeypatch.setattr(module,'launch_job',immediate);monkeypatch.setattr(module,'launch_with_admission_wait',waiting)
    monkeypatch.setattr(sys,'argv',['job','--production','--minimum-mib','512','--preferred-mib','2048','--child-minimum-mib','256','--tasks','48','--seconds','1800',*(['--admission-wait-seconds',str(wait)] if wait else []),'--','/usr/bin/true'])
    assert module.main()==0 and len(calls)==1
    mode,command,options=calls[0];assert mode==('waiting' if wait else 'immediate') and command==['/usr/bin/true']
    assert options['minimum_bytes']==512*MiB and options['preferred_bytes']==2048*MiB and options['child_minimum_bytes']==256*MiB
    assert options['tasks']==48 and options['seconds']==1800 and options['production'] is True
    assert (options.get('wait_seconds')==120) is bool(wait)

@pytest.mark.parametrize('arguments',[['--admission-wait-seconds','-1'],['--admission-wait-seconds','121'],['--collection','--admission-wait-seconds','1']])
def test_cli_rejects_invalid_or_collection_wait_before_resource_access(monkeypatch,arguments):
    import sys
    import household_job_run as module
    def forbidden(*args,**kwargs):raise AssertionError('invalid request accessed resources')
    monkeypatch.setattr(module.subprocess,'check_output',forbidden)
    monkeypatch.setattr(sys,'argv',['job',*arguments,'--','/usr/bin/true'])
    assert module.main()==1


@pytest.mark.parametrize('clears_at',[6,8])
def test_geometry_pressure_before_lock_cutoff(clears_at):
    from household_job_pool import HostPressureDeferred
    clock=Clock()
    checks=[]
    starts=[]
    def launch(command,*,spawn):
        checks.append(clock())
        if clock()<clears_at:
            raise HostPressureDeferred('sustained host memory pressure',
                metric='psi_full_avg10_pct',value=1.26,threshold=1.0)
        return spawn(command)
    def prepare():
        return run(['geometry'],wait_seconds=7,clock=clock,sleep=clock.sleep,
                   launch=launch,spawn=lambda cmd:starts.append((clock(),cmd)))
    if clears_at==6:
        prepare()
        assert starts==[(6,['geometry'])]
    else:
        with pytest.raises(HostPressureDeferred):
            prepare()
        assert clock()==7 and not starts
    assert checks==[0,2,4,6]


LEARNER = ['/usr/bin/python3', '-B', '/controller/scripts/run-native-cleanup-learner.py',
           '--serving-root', '/source', '--config', '/config.json']
LEARNER_OPTIONS = dict(production=True, child_minimum_bytes=256*MiB, seconds=1800)


@pytest.mark.parametrize('clears_at', [172, 314, 374, 418, 420])
def test_native_learner_wait_respects_deadline_and_spawns_once(clears_at):
    clock = Clock()
    started = []

    def launch(command, *, spawn, **kwargs):
        assert kwargs == LEARNER_OPTIONS
        if clock() < clears_at:
            raise AdmissionDeferred('insufficient shared RAM headroom')
        spawn(command)
        raise AdmissionDeferred('running job stopped')

    with pytest.raises(AdmissionDeferred):
        run(LEARNER, wait_seconds=420, clock=clock, sleep=clock.sleep,
            launch=launch, spawn=started.append, **LEARNER_OPTIONS)
    assert clock() == clears_at
    assert started == ([LEARNER] if clears_at < 420 else [])


@pytest.mark.parametrize('change', [dict(command=['other']), dict(production=False),
    dict(child_minimum_bytes=0), dict(seconds=600), dict(collection=True), dict(wait_seconds=421)])
def test_extended_wait_is_limited_to_native_learning(change):
    def forbidden(*args, **kwargs):
        raise AssertionError('invalid wait attempted admission')
    args = dict(command=LEARNER, wait_seconds=420, launch=forbidden, **LEARNER_OPTIONS)
    with pytest.raises(ValueError):
        run(**{**args, **change})


def test_long_wait_cli_keeps_native_worker_budget(monkeypatch):
    import os
    import sys
    import household_job_run as module
    seen = []
    prefix = f'/user.slice/user-{os.getuid()}.slice/user@{os.getuid()}.service/earthship.slice/'
    monkeypatch.setattr(module.subprocess, 'check_output', lambda *a, **kw: prefix + module.POOL_NAME)
    monkeypatch.setattr(module, 'launch_with_admission_wait',
                        lambda command, **kwargs: seen.append((command, kwargs)) or 75)
    monkeypatch.setattr(module.signal, 'signal', lambda *args: None)
    monkeypatch.setattr(sys, 'argv', ['job', '--production', '--minimum-mib', '1088',
        '--preferred-mib', '1152', '--tasks', '48', '--child-minimum-mib', '256',
        '--seconds', '1800', '--admission-wait-seconds', '420', '--', *LEARNER])
    assert module.main() == 75
    (command, opts), = seen
    assert command == LEARNER
    assert opts['wait_seconds'] == 420 and opts['seconds'] == 1800
    assert (opts['minimum_bytes'], opts['preferred_bytes'], opts['child_minimum_bytes']) == (
        1088*MiB, 1152*MiB, 256*MiB)
    assert opts['tasks'] == 48 and opts['production'] and not opts['collection']
