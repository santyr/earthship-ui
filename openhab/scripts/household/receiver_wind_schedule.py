"""Optional receiver diagnostic within the normal evaluator's unused budget."""
from datetime import timedelta
import sqlite3
from time import monotonic

from weather_learning.production_queue import DATABASE
from .receiver_wind_steps import step
from .receiver_wind_store import ReceiverStore
from .weather_originals import retained_input_reads


class Deferred(Exception):
    pass


def worker_headroom(leaf=None):
    """Leave room for the measured cold-process peak plus publication."""
    if leaf is None:
        from household_cycle_resources import _leaf
        leaf = _leaf()
    ceiling = int((leaf/'memory.max').read_text())
    used = int((leaf/'memory.current').read_text())
    return ceiling-used


def run(state, store, *, budget, opener, clock, deadline, guard, available,
        timer=monotonic):
    """At most one acquisition or assessment under the existing monitor lock."""
    now = clock()
    start = (now - timedelta(minutes=2)).replace(minute=0,second=0,microsecond=0) - timedelta(hours=1)
    initial = budget.requests
    def admit():
        guard()
        if timer() >= deadline-3:
            raise Deferred()
    def open_page(request, *, timeout):
        # A slower station must not use the monitor's final publication time.
        admit()
        remaining = deadline - timer() - 4
        if remaining <= 0:
            raise Deferred()
        return opener(request, timeout=min(timeout,remaining))

    result = dict(status='deferred', automatic_actuation=False, training_eligible=False)
    try:
        if available < 1 or deadline-timer() < 10:
            return result
        admit()
        result['worker_free_bytes'] = worker_headroom()
        if result['worker_free_bytes'] < 224 * 1024**2:
            result['reason'] = 'worker_memory_reserve'
            return result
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
            offset = 1 + int(now.timestamp()//1800) % 23
            for hours in (0, offset):
                admit()
                selected = start - timedelta(hours=hours)
                with retained_input_reads():
                    outcome = step(state,store,db,start=selected,now=now,budget=budget,
                                   guard=admit,clock=clock,admit=admit,opener=open_page)
                result.update(outcome, target_start=selected.isoformat())
                if outcome['status'] not in ('already_assessed','no_registered_targets'):
                    break
                if deadline-timer() < 10:
                    break
                result.pop('digest',None)
            result['capacity'] = ReceiverStore(state,selected).capacity()
        finally:
            db.close()
    except Deferred:
        result.update(status='deferred',reason='publication_reserve')
    except (OSError,ValueError,KeyError,TypeError,sqlite3.Error) as error:
        guard()
        result.update(status='unavailable',reason=type(error).__name__)
    finally:
        result['requests'] = budget.requests-initial
    return result
