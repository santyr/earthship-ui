"""Exercise spare assessment slots under the existing weather monitor lock."""
from datetime import timedelta

import pytest

from household import receiver_wind_schedule as sched
from test_receiver_wind_schedule import NOW, call
from test_receiver_wind_steps import service, count

PIN = '4' * 64


def test_two_phases_use_one_acquisition_and_post_capture_clock(call):
    seen = []
    time = [NOW]
    def work(*args, **kw):
        seen.append(kw['start'])
        if len(seen) == 1:
            kw['phase_admit']('capture')
            assert kw['now'] == NOW
            for _ in range(6):
                kw['budget'].begin()
            time[0] += timedelta(seconds=5)
            return dict(status='captured', projection=PIN, requests=6)
        assert kw['now'] == time[0]
        assert kw['retained_projection'] == PIN
        assert kw['opener'] is None
        kw['phase_admit']('assess')
        return dict(status='assessed', digest='b'*64, scored=9)
    from weather_learning.monitor_wind_budget import MonitorWindBudget
    elapsed = [0.]
    def sleeper(delay):
        elapsed[0] += delay
    budget = MonitorWindBudget(clock=lambda: elapsed[0], sleeper=sleeper).for_receiver()
    result = call(work, available=2, clock=lambda: time[0], budget=budget)
    assert elapsed == [5.] and budget.requests == budget.max_requests == 6
    assert seen == [NOW.replace(hour=9, minute=0)]*2
    assert result['status'] == 'captured' and result['phase'] == 'capture'
    assert result['projection'] == PIN and result['requests'] == 6
    assert result['followup'] == dict(status='assessed', digest='b'*64, scored=9)
    assert not result['training_eligible'] and not result['automatic_actuation']


@pytest.mark.parametrize('status', ['captured', 'assessed', 'empty_history', 'deferred'])
def test_no_second_slot_from_one_spare_or_a_different_phase(call, status):
    visits = []
    def work(*args, **kw):
        visits.append(kw['start'])
        return dict(status=status, projection=PIN)
    def no_extension():
        pytest.fail('unexpected time extension')
    result = call(work, available=1 if status == 'captured' else 3,
                  extend_for_assessment=no_extension)
    assert len(visits) == 1 and 'followup' not in result


def test_followup_reopens_the_exact_retained_projection_or_refuses_without_http(service):
    run, owner, db, captures, _ = service
    with pytest.raises(ValueError, match='retained projection'):
        run(retained_projection=PIN)
    assert not captures and count(owner) == 0
    prior = run()
    with pytest.raises(ValueError, match='retained projection'):
        run(retained_projection=PIN)
    result = run(retained_projection=prior['projection'])
    assert result['status'] == 'assessed' and result['scored'] == 0
    assert run(retained_projection=prior['projection'])['status'] == 'already_assessed'
    assert count(owner) == 2 and len(captures) == 1


@pytest.mark.parametrize('remaining,expect_extend,expected', [
    (20, False, 'assessed'), (13.4, True, 'assessed'),
    (9, True, 'assessed'), (8.9, False, 'deferred'),
])
def test_ten_seconds_only_for_a_saved_hour_with_time_in_hand(call, remaining, expect_extend, expected):
    ticks = [0.]
    extension = []
    def reserve():
        extension.append(ticks[0])
        return 30
    def work(*args, **kw):
        if not kw.get('retained_projection'):
            ticks[0] = 20 - remaining
            return dict(status='captured', projection=PIN)
        ticks[0] += 11.4
        kw['guard']()
        return dict(status='assessed', scored=8)
    result = call(work, timer=lambda: ticks[0], available=2,
                  extend_for_assessment=reserve)
    assert result['followup']['status'] == expected
    assert len(extension) == int(expect_extend)
    assert result.get('extension_ms', 0) == int(expect_extend)*10000
    assert result['remaining_ms'] >= 5000 and result['requests'] == 0


def test_extension_must_be_bounded(call):
    def work(*args, **kw):
        assert not kw.get('retained_projection')
        return dict(status='captured', projection=PIN)
    result = call(work, deadline=13, available=2, extend_for_assessment=lambda: 24)
    assert result['followup']['status'] == 'unavailable'
    assert result['remaining_ms'] == 13000


def test_never_borrow_the_publication_reserve(call):
    ticks = [0.]
    def work(*args, **kw):
        if not kw.get('retained_projection'):
            return dict(status='captured', projection=PIN)
        ticks[0] = 15
        kw['guard']()
        pytest.fail('attempted commit without reserve')
    result = call(work, available=2, timer=lambda: ticks[0])
    assert result['status'] == 'captured'
    assert result['followup'] == dict(status='deferred', reason='publication_reserve')


def test_assessment_memory_rechecked_before_extending(call, monkeypatch):
    def work(*args, **kw):
        assert not kw.get('retained_projection')
        kw['phase_admit']('capture')
        monkeypatch.setattr(sched, 'worker_headroom', lambda: 90*1024**2)
        return dict(status='captured', projection=PIN)
    result = call(work, deadline=13, available=2,
                  extend_for_assessment=lambda: pytest.fail('memory denied'))
    assert result['phase'] == 'capture' and result['status'] == 'captured'
    assert result['followup'] == dict(status='deferred', reason='worker_memory_reserve')


@pytest.mark.parametrize('cause', [ValueError('private'), OSError('private'), KeyError('private')])
def test_failed_assessment_keeps_the_capture_receipt(call, cause):
    def work(*args, **kw):
        if kw.get('retained_projection'):
            raise cause
        return dict(status='captured', projection=PIN)
    result = call(work, available=2)
    assert result['projection'] == PIN and result['status'] == 'captured'
    assert result['followup'] == dict(status='unavailable', reason=type(cause).__name__)
    assert 'private' not in str(result)


def test_memory_failure_propagates(call):
    def work(*args, **kw):
        if kw.get('retained_projection'):
            raise MemoryError()
        return dict(status='captured', projection=PIN)
    with pytest.raises(MemoryError):
        call(work, available=2)


def test_prioritizes_unscored_recent_hour_and_opens_no_more_than_five(call):
    def perform(now):
        seen = []
        def done(*args, **kw):
            seen.append(kw['start'])
            return dict(status='already_assessed', digest='a'*64)
        call(done, available=2, clock=lambda: now)
        assert 3 <= len(seen) <= 5 and len(set(seen)) == len(seen)
        assert seen[0] == now.replace(minute=0)-timedelta(hours=1)
        assert all(seen[0]-timedelta(hours=167) <= start <= seen[0] for start in seen)
        return seen
    assert perform(NOW) == perform(NOW)
    # With the newest complete, rotation visits every older age band.
    times = [NOW.replace(minute=52)+timedelta(hours=h) for h in range(96)]
    visits = [perform(slot) for slot in times]
    for slot, calls in zip(times, visits):
        assert any(24 <= (calls[0]-s).total_seconds()/3600 < 72 for s in calls)
        assert any(72 <= (calls[0]-s).total_seconds()/3600 < 168 for s in calls)


def test_older_candidate_uses_same_read_only_index_only_until_work_found(call):
    visits = []
    def step(*args, **kw):
        start = kw['start']
        visits.append(start)
        if visits[0]-start >= timedelta(hours=24):
            return dict(status='assessed', scored=8)
        return dict(status='already_assessed', digest='a'*64)
    response = call(step, available=2)
    assert response['status'] == 'assessed' and response['scored'] == 8
    assert 'digest' not in response and len(visits) <= 4


def test_timeout_in_transport_does_not_abort_the_ordinary_report(call):
    def timeout(*args, **kw):
        raise TimeoutError('local history read timed out')
    result = call(timeout, available=2)
    assert result['status'] == 'unavailable' and result['reason'] == 'TimeoutError'
    assert 'followup' not in result


def test_expired_worker_guard_propagates_even_if_assessment_has_begun(call):
    expired = []
    def guard():
        if expired:
            raise TimeoutError('worker')
    def work(*args, **kw):
        if not kw.get('retained_projection'):
            return dict(status='captured', projection=PIN)
        expired.append(True)
        kw['guard']()
    with pytest.raises(TimeoutError, match='worker'):
        call(work, available=2, guard=guard)


def test_capture_just_completed_is_not_replayed_if_clock_went_backwards(call):
    times = iter((NOW, NOW-timedelta(microseconds=1)))
    def work(*args, **kw):
        assert not kw.get('retained_projection')
        return dict(status='captured', projection=PIN)
    result = call(work, available=2, clock=lambda: next(times))
    assert result['status'] == 'captured'
    assert result['followup'] == dict(status='unavailable', reason='ValueError')
