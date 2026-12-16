"""The shared owner and verification slice are admitted together before any pause.

Once admitted, prearm, effective and recovery checks each use their reserved
worker. They cannot wait for a second independent memory grant or run twice.
"""
import subprocess
from types import SimpleNamespace

import pytest

import household_job_launch as jobs
import household_job_pool as pool
import household_native_lifecycle as life
from household_job_budget import AdmissionDeferred, MiB


def leaf(tmp_path,monkeypatch):
    ctx=SimpleNamespace(now=0,events=[],budgets=[],fault=None,verify_calls=[],reads=0)
    ctx.family=tmp_path/'family'
    ctx.family.mkdir()
    ctx.request=tmp_path/'request.json'
    ctx.reserved=tmp_path/'verification'
    ctx.reserved.mkdir()

    class Process:
        def poll(self):
            return 0
        def wait(self,timeout=None):
            ctx.events.append("reap")
            return 0
        def cancel(self):
            ctx.events.append("cancel")

    def run(command,**options):
        ctx.events.append("start")
        ctx.budgets.append(options)
        if ctx.fault=="launch":
            raise AdmissionDeferred('interrupted during launch')
        if ctx.fault=="interrupted":raise KeyboardInterrupt()
        result=command[command.index('--verification-output')+1]
        assert command[command.index('--verification-request')+1]==str(ctx.request)
        previous=life.read(ctx.request)
        assert command[command.index('--verification-pin')+1]==life._request_pin(previous)
        if ctx.fault=="request":life.save(ctx.request,{'different':True})
        if ctx.fault=="late":ctx.now=options['seconds']
        import pathlib
        life.save(pathlib.Path(result),dict(schema='earthship-native-family-check/v1',
            request_sha256='a'*64 if ctx.fault=='identity' else life._request_pin(previous),
            family=str(ctx.family) if ctx.fault!='family' else 'other',
            effective='--verify-effective' in command,result={'verified':True}))
        return Process()

    def pressure():
        ctx.reads+=1
        if ctx.fault=='pressure' or (ctx.fault=='started' and ctx.reads==2):
            raise AdmissionDeferred('pressure')

    def confirm(process,directory,*,memory_bytes,verify,check):
        ctx.events.append("confirm")
        assert directory==ctx.reserved/ctx.budgets[-1]['unit'] and memory_bytes==256*MiB
        verify()
        check()
        return 1 if ctx.fault=="failed" else None

    def verify_sources(data,*,full=True):
        ctx.verify_calls.append(full)
        if ctx.fault=='source':raise ValueError('source changed')

    def verify(*,managed=True,effective=True):
        life.save(ctx.request,dict(registered=True,manage_observations=managed))
        return life._verify_family(tmp_path,ctx.family,effective=effective)

    monkeypatch.setattr(life,'time',SimpleNamespace(monotonic=lambda:ctx.now,
        sleep=lambda *_:pytest.fail('reserved verifier must not re-enter admission')))
    monkeypatch.setattr(life,'verify_sources',verify_sources)
    monkeypatch.setattr(life,'_verification_pool',lambda:ctx.reserved)
    monkeypatch.setattr(pool,'check_host_pressure',pressure)
    monkeypatch.setattr(jobs,'launch_job',lambda *a,**kw:pytest.fail('second job admission'))
    monkeypatch.setattr(jobs,'start_scope',run)
    monkeypatch.setattr(jobs,'confirm_scope',confirm)
    monkeypatch.setattr(jobs,'stop_scope',lambda unit:ctx.events.append('stop'))
    ctx.verify=verify
    return ctx


@pytest.mark.parametrize(('managed','effective','seconds'),[
    (False,False,10),(False,True,24),(True,False,24),(True,True,32)])
def test_one_reserved_worker_keeps_the_existing_budget(tmp_path,monkeypatch,managed,effective,seconds):
    ctx=leaf(tmp_path,monkeypatch)
    assert ctx.verify(managed=managed,effective=effective)=={'verified':True}
    opts,=ctx.budgets
    assert opts['memory_bytes']==256*MiB
    assert opts['production'] is True and opts['tasks']==24
    assert opts['seconds']==seconds and opts['slice_name']==life.VERIFICATION_SLICE
    assert ctx.verify_calls[0] is False and ctx.verify_calls[-1] is True
    assert ctx.events==['start','confirm','reap']


@pytest.mark.parametrize('why,kind',[
    ('pressure',AdmissionDeferred),('source',ValueError),('occupied',ValueError)])
def test_guard_refusal_never_launches_or_waits(tmp_path,monkeypatch,why,kind):
    ctx=leaf(tmp_path,monkeypatch)
    ctx.fault=why
    if why=='occupied':(ctx.reserved/'current').mkdir()
    with pytest.raises(kind):ctx.verify()
    assert not ctx.events


@pytest.mark.parametrize('why,kind',[
    ('late',TimeoutError),('started',AdmissionDeferred),('interrupted',KeyboardInterrupt),
    ('launch',AdmissionDeferred),('failed',ValueError),('identity',ValueError),
    ('family',ValueError),('request',ValueError)])
def test_ambiguous_or_expired_leaf_is_never_retried(tmp_path,monkeypatch,why,kind):
    ctx=leaf(tmp_path,monkeypatch)
    ctx.fault=why
    with pytest.raises(kind):ctx.verify()
    assert ctx.events.count('start')==1
    if why in ('late','started'):assert ctx.events==['start','confirm','cancel','stop','reap']


def test_running_process_keeps_guard_and_is_reaped_once(tmp_path,monkeypatch):
    ctx=leaf(tmp_path,monkeypatch)
    start=jobs.start_scope
    waits=[]
    def running(*args,**kwargs):
        proc=start(*args,**kwargs)
        proc.poll=lambda:None
        def wait(timeout=None):
            waits.append(timeout)
            if len(waits)==1:raise subprocess.TimeoutExpired('reserved',timeout)
            return 0
        proc.wait=wait
        return proc
    monkeypatch.setattr(jobs,'start_scope',running)
    assert ctx.verify()==dict(verified=True)
    assert ctx.events==['start','confirm'] and waits==[1,1] and ctx.reads>=6
