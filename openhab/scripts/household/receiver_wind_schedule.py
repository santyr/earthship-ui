"""Optional receiver diagnostic within the normal evaluator's unused budget."""
from datetime import timedelta
import sqlite3
from time import monotonic

from weather_learning.production_queue import DATABASE
from .receiver_wind_steps import projection_key, step
from .receiver_wind_store import ReceiverStore
from .weather_originals import retained_input_reads


class Deferred(Exception):
    pass


def worker_headroom(leaf=None):
    """Read unused worker bytes without changing the assigned cgroup."""
    if leaf is None:
        from household_cycle_resources import _leaf
        leaf = _leaf()
    ceiling = int((leaf/'memory.max').read_text())
    used = int((leaf/'memory.current').read_text())
    return ceiling-used


def inactive_clean_estimate(leaf=None):
    """Conservative cache estimate, never counted toward the hard reserve."""
    if leaf is None:
        from household_cycle_resources import _leaf
        leaf = _leaf()
    stats = dict(line.split() for line in (leaf/'memory.stat').read_text().splitlines())
    return max(0, int(stats['inactive_file']) - sum(int(stats[k]) for k in
                  ('file_dirty','file_writeback','shmem')))


def phase_reserve(phase, free, inactive):
    # Measured cold deltas were 17 MiB for capture and 92 MiB for six
    # forecasts. Keep 48 MiB uncredited for publication, even during reads.
    mib = 1024**2
    if phase == 'capture':
        return free >= 80*mib
    if phase != 'assess':
        raise ValueError('unknown receiver phase')
    credit = min(48*mib, max(0,inactive)//2)
    return free >= 96*mib and free + credit >= 144*mib


def run(state, store, *, budget, opener, clock, deadline, guard, available,
        timer=monotonic, extend_for_assessment=None):
    """At most one acquisition and one assessment under the monitor lock."""
    begun = timer()
    now = clock()
    start = (now - timedelta(minutes=2)).replace(minute=0,second=0,microsecond=0) - timedelta(hours=1)
    reserve = 3
    initial = budget.requests
    def admit():
        guard()
        if timer() >= deadline-reserve:
            raise Deferred('publication_reserve')
        if worker_headroom() < 48 * 1024**2:
            raise Deferred('worker_memory_reserve')
    def open_page(request, *, timeout):
        # A slower station must not use the monitor's final publication time.
        admit()
        remaining = deadline - timer() - 4
        if remaining <= 0:
            raise Deferred()
        return opener(request, timeout=min(timeout,remaining))

    def assess_capture(db, selected, captured):
        """Use a second unused slot for this precise capture, never an HTTP read."""
        nonlocal deadline, reserve
        try:
            reserve = 5
            if deadline - timer() < 9:
                raise Deferred('publication_reserve')
            check_phase('assess')
            pin = captured['projection']
            if not isinstance(pin, str) or len(pin) != 64:
                raise ValueError('receiver projection digest required')
            if deadline - timer() < 18 and extend_for_assessment is not None:
                # This is local replay only. The HTTP budget and ordinary
                # readers keep their original deadline and attempts.
                enlarged = extend_for_assessment()
                if enlarged != deadline + 10:
                    raise ValueError('bounded receiver time required')
                deadline = enlarged
                result['extension_ms'] = 10000
            if deadline - timer() < 18:
                raise Deferred('publication_reserve')
            current = clock()
            if current < now:
                raise ValueError('receiver clock regressed')
            with retained_input_reads():
                return step(state, store, db, start=selected, now=current,
                            budget=budget, guard=admit, clock=clock, admit=admit,
                            opener=None, phase_admit=check_phase, retained_projection=pin)
        except Deferred as exc:
            reason = ('worker_memory_reserve' if exc.args == ('worker_memory_reserve',)
                      else 'publication_reserve')
            return dict(status='deferred', reason=reason)
        except (MemoryError, TimeoutError):
            raise
        except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as error:
            guard()
            return dict(status='unavailable', reason=type(error).__name__)

    result = dict(status='deferred', automatic_actuation=False, training_eligible=False)
    try:
        if available < 1:
            result['reason']='observation_reserve'
            return result
        if deadline-timer() < 10:
            result['reason']='publication_reserve'
            return result
        admit()
        result['worker_free_bytes'] = worker_headroom()
        result['inactive_clean_estimate'] = inactive_clean_estimate()
        if result['worker_free_bytes'] < 80 * 1024**2:
            result['reason'] = 'worker_memory_reserve'
            return result
        def phase_admit(phase):
            result['phase'] = phase
            check_phase(phase)
        def check_phase(phase):
            admit()
            free = worker_headroom()
            inactive = inactive_clean_estimate()
            if not phase_reserve(phase, free, inactive):
                raise Deferred('worker_memory_reserve')
        result['capacity'] = ReceiverStore(state,start).capacity()
        path = state.root/DATABASE
        if not path.is_file():
            result.update(status='index_unavailable')
            return result
        db = sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=0.5)
        try:
            # The normal half-hour slots acquire then assess the latest hour.
            # If already complete, rotate through recent hours without selecting
            # by observed error. Never scan all historical rows on a single run.
            slot = int(now.timestamp()//1800)
            offset = 1 + slot % 23
            # A capture in the second slot must still be scored after
            # the clock advances. Only look back first for a retained hour,
            # and keep the second slot available for the newest capture.
            previous = start - timedelta(hours=1)
            prior = (now.minute < 30 and
                     ReceiverStore(state,previous).read('projection',projection_key(previous)) is not None)
            order = (1, 0) if prior else (0, offset)
            if available >= 2:
                # At most five distinct lookups. Consecutive hourly slots
                # advance twice as fast as a target ages, so the relative
                # offset walks each age band independently of outcomes.
                order += (offset, 24 + slot % 48, 72 + slot % 96)
            for hours in dict.fromkeys(order):
                admit()
                selected = start - timedelta(hours=hours)
                with retained_input_reads():
                    outcome = step(state,store,db,start=selected,now=now,budget=budget,
                                   guard=admit,clock=clock,admit=admit,opener=open_page,phase_admit=phase_admit)
                result.pop('digest',None)
                result.update(outcome, target_start=selected.isoformat())
                if outcome['status'] == 'captured' and available >= 2:
                    result['followup'] = assess_capture(db, selected, outcome)
                if outcome['status'] not in ('already_assessed','no_registered_targets'):
                    break
                if deadline-timer() < 10:
                    break
            result['capacity'] = ReceiverStore(state,selected).capacity()
        finally:
            db.close()
    except Deferred as exc:
        reason='worker_memory_reserve' if exc.args==('worker_memory_reserve',) else 'publication_reserve'
        result.update(status='deferred',reason=reason)
    except (OSError,ValueError,KeyError,TypeError,sqlite3.Error) as error:
        guard()
        result.update(status='unavailable',reason=type(error).__name__)
    finally:
        finished = timer()
        result['requests'] = budget.requests-initial
        result['duration_ms'] = max(0, int(1000*(finished-begun)))
        result['remaining_ms'] = max(0, int(1000*(deadline-finished)))
        result['observation_slots'] = available
    return result
