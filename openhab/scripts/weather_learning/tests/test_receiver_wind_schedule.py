from datetime import datetime,timezone,timedelta
from types import SimpleNamespace
import sqlite3
import pytest
from household import receiver_wind_schedule as scheduler
from openhab_runtime_io import ReadBudget

NOW=datetime(2026,12,13,10,22,tzinfo=timezone.utc)


@pytest.fixture
def call(tmp_path,monkeypatch):
    monkeypatch.setattr(scheduler,'worker_headroom',lambda:300*1024**2)
    monkeypatch.setattr(scheduler,'inactive_clean_estimate',lambda:0)
    with sqlite3.connect(tmp_path/scheduler.DATABASE) as db:
        db.execute('create table existing(value)')
    def run(fn,**kw):
        monkeypatch.setattr(scheduler,'step',fn)
        kwargs=dict(budget=ReadBudget(18,max_requests=32),clock=lambda:NOW,
                    deadline=20,guard=lambda:None,opener=None,available=1,timer=lambda:0)
        return scheduler.run(SimpleNamespace(root=tmp_path),None,**(kwargs|kw))
    return run


def test_slot_uses_latest_complete_hour_shared_allowance_and_readonly_index(call):
    def capture(state,store,db,**kw):
        with pytest.raises(sqlite3.OperationalError):
            db.execute('insert into existing values(1)')
        assert kw['start']==NOW.replace(hour=9,minute=0)
        kw['budget'].begin()
        return dict(status='captured')
    r=call(capture)
    assert r['status']=='captured' and r['requests']==1 and not r['training_eligible']
    assert r['capacity']['month']=='202612'
    assert r['duration_ms']==0 and r['remaining_ms']==20000 and r['observation_slots']==1


def test_report_costs_on_optional_refusal(call):
    ticks = [2.]
    def fail(*args,**kwargs):
        ticks[0] += 3.25
        raise ValueError('never expose details')
    result = call(fail, timer=lambda: ticks[0], available=2)
    assert result['reason']=='ValueError'
    assert result['duration_ms']==3250 and result['remaining_ms']==14750
    assert result['requests']==0 and result['observation_slots']==2


def test_reserve_and_optional_refusal(call):
    def forbidden(*args,**kw):pytest.fail('unexpected work')
    unspent=call(forbidden,available=0)
    assert unspent['reason']=='observation_reserve' and unspent['requests']==0
    assert call(forbidden,deadline=9)['reason']=='publication_reserve'
    def fail(*args,**kw):raise ValueError('do not include detail')
    assert call(fail)['reason']=='ValueError'
    def deadline(*args,**kw):raise scheduler.Deferred()
    assert call(deadline)['status']=='deferred'


def test_completed_hour_rotates_once_without_scanning_entire_archive(call):
    targets=[]
    def done(*args,**kwargs):
        targets.append(kwargs['start'])
        return dict(status='already_assessed',digest='a')
    assert call(done)['status']=='already_assessed'
    assert len(targets)==2 and timedelta(0)<targets[0]-targets[1]<timedelta(days=1)


def test_prior_hour_within_maturity_period(call):
    def check(*args,**kwargs):
        assert kwargs['start']==NOW.replace(hour=8,minute=0)
        return dict(status='assessed')
    assert call(check,clock=lambda:NOW.replace(minute=1))['status']=='assessed'


def test_paced_request_cannot_consume_publication_reserve(call):
    ticks=[0]
    def late(state,store,db,**kwargs):
        ticks[0]=16.25
        kwargs['opener'](None,timeout=3)
        pytest.fail('expected deferral')
    assert call(late,timer=lambda:ticks[0])['reason']=='publication_reserve'


def test_no_write_when_index_missing(tmp_path,monkeypatch):
    monkeypatch.setattr(scheduler,"worker_headroom",lambda:300*1024**2)
    r=scheduler.run(SimpleNamespace(root=tmp_path),None,budget=ReadBudget(19,max_requests=32),
                    clock=lambda:NOW,deadline=20,guard=lambda:None,opener=None,available=1,timer=lambda:0)
    assert r['status']=='index_unavailable' and r['requests']==0 and not list(tmp_path.iterdir())


def test_worker_free_bytes(tmp_path):
    (tmp_path/'memory.max').write_text(str(256*1024**2))
    (tmp_path/'memory.current').write_text(str(60*1024**2))
    measured=scheduler.worker_headroom(tmp_path)
    assert measured==196*1024**2


def test_worker_reserve_does_not_raise_budget(call,monkeypatch):
    monkeypatch.setattr(scheduler,'worker_headroom',lambda:79*1024**2)
    result=call(lambda *a,**kw:pytest.fail('memory reserve spent'))
    assert result['reason']=='worker_memory_reserve' and result['requests']==0


def test_measured_worker_headroom_allows_step_but_rechecks_before_commit(call,monkeypatch):
    monkeypatch.setattr(scheduler,'worker_headroom',lambda:162172928)
    assert call(lambda *args,**kw:dict(status='captured'))['status']=='captured'
    def falling(*args,**kw):
        monkeypatch.setattr(scheduler,'worker_headroom',lambda:47*1024**2)
        kw['admit']()
        pytest.fail('must defer before commit')
    result=call(falling)
    assert result['status']=='deferred' and result['reason']=='worker_memory_reserve'


def test_capture_in_second_slot_is_assessed_after_hour_boundary(call,tmp_path):
    previous=NOW.replace(hour=8,minute=0)
    archive=scheduler.ReceiverStore(SimpleNamespace(root=tmp_path),previous)
    archive.commit('projection',scheduler.projection_key(previous),{'stub':True},admit=lambda:None)
    visited=[]
    def assess(*args,**kwargs):
        visited.append(kwargs['start'])
        return dict(status='assessed')
    assert call(assess)['status']=='assessed'
    assert visited==[previous]
    visited.clear()
    def done(*args,**kwargs):
        visited.append(kwargs['start'])
        if kwargs['start']==previous:
            return dict(status='already_assessed',digest='old')
        return dict(status='captured')
    assert 'digest' not in call(done)
    assert visited==[previous,previous+timedelta(hours=1)]
    visited.clear()
    call(done,clock=lambda:NOW.replace(minute=52))
    assert visited==[previous+timedelta(hours=1)]


def test_phase_specific_admission_and_uncredited_reserve(tmp_path):
    m=1024**2
    assert scheduler.phase_reserve('capture',121679872,0)
    assert not scheduler.phase_reserve('capture',79*m,300*m)
    assert not scheduler.phase_reserve('assess',121679872,0)
    assert scheduler.phase_reserve('assess',121679872,64*m)
    assert not scheduler.phase_reserve('assess',95*m,512*m)
    assert scheduler.phase_reserve('assess',144*m,0)
    (tmp_path/'memory.stat').write_text('inactive_file 1000\nfile_dirty 300\nfile_writeback 20\nshmem 120\n')
    assert scheduler.inactive_clean_estimate(tmp_path)==560


def test_low_headroom_only_defers_the_heavier_phase(call,monkeypatch):
    monkeypatch.setattr(scheduler,'worker_headroom',lambda:121679872)
    def run(phase):
        def step(*args,**kw):
            kw['phase_admit'](phase)
            return dict(status='executed')
        return call(step)
    assert run('capture')['status']=='executed'
    assert run('assess')['status']=='deferred'
