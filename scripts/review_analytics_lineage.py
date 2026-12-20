"""Compare independently verified shared-state and Solar_PV marker records offline."""
from datetime import datetime, timedelta, timezone
from math import ceil
import re

STEP = timedelta(minutes=5)


def instant(text):
    t = datetime.fromisoformat(text)
    if t.utcoffset() is None:
        raise ValueError('source clock needs an offset')
    return t.astimezone(timezone.utc)


def review(chain, rows, *, begin, end):
    """Use ascending generation order, including one state on either side of the day."""
    start, stop = instant(begin), instant(end)
    if stop - start != timedelta(days=1) or not 2 <= len(chain) <= 700 or not 1 <= len(rows) <= 400:
        raise ValueError('expected a bounded 24-hour trace')
    if instant(chain[0]['at']) >= start or instant(chain[-1]['at']) < stop:
        raise ValueError('incomplete observation window')
    schedule = {start + i * STEP for i in range(288)}
    published, projections, originals = {}, set(), {}
    previous = None
    for state in chain:
        key = state['state']
        at, confirmed = instant(state['at']), instant(state['confirmed'])
        if (not re.fullmatch('[0-9a-f]{64}', key) or key in originals or confirmed < at
                or type(state['seq']) is not int or type(state['available']) is not bool):
            raise ValueError('invalid state record')
        if previous and (previous['state'] != state['previous'] or previous['seq']+1 != state['seq']
                         or instant(previous['at']) >= at):
            raise ValueError('broken publication sequence')
        originals[key] = state
        previous = state
        if state['bundle'] is None:
            if state['available'] or state['origin'] is not None or state['until'] is not None:
                raise ValueError('missing bundle with forecast data')
            continue
        origin, until = instant(state['origin']), instant(state['until'])
        if origin > at or until <= origin or (state['available'] and at >= until):
            raise ValueError('invalid forecast clocks')
        if start <= origin < stop and origin not in schedule:
            raise ValueError('off-grid forecast origin')
        pair = (state['bundle'], until)
        if published.setdefault(origin, pair) != pair:
            raise ValueError('different bundle or deadline for one origin')
    delays = []
    origins = set()
    seen = set()
    before_confirmation = 0
    unavailable = 0
    for row in rows:
        key = row['state']
        state = originals.get(key)
        if not state or key in seen:
            raise ValueError('unknown or repeated analytics state')
        seen.add(key)
        issued, captured = instant(row['issued']), instant(row['captured'])
        if (issued != instant(state['at']) or captured < issued
                or instant(row['confirmed']) != instant(state['confirmed'])
                or any(row[k] != state[k] for k in ('origin', 'until', 'bundle'))):
            raise ValueError('analytics lineage differs')
        if type(row['current']) is not bool or (row['current'] and
                (not state['bundle'] or captured >= instant(state['until']))):
            raise ValueError('expired forecast marked current')
        if row['origin'] is None or instant(row['origin']) not in schedule:
            continue
        origins.add(instant(row['origin']))
        projections.add(key)
        delays.append((captured - issued).total_seconds())
        before_confirmation += captured < instant(state['confirmed'])
        unavailable += not row['current']
    def stamps(times):
        return [t.isoformat() for t in sorted(times)]
    return dict(slots=len(schedule), confirmed_states=len(chain), captured_states=len(projections),
                distinct_origins=len(origins), extra_states_for_same_origin=len(projections)-len(origins),
                no_new_issue=stamps(schedule - published.keys()),
                issued_without_capture=stamps((schedule & published.keys()) - origins),
                unavailable_at_capture=unavailable, captured_before_confirmation=before_confirmation,
                p90_capture_seconds=sorted(delays)[ceil(.9*len(delays))-1] if delays else None,
                retirement_authorized=False)
