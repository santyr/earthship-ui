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


def _validated_states(chain, start, stop, schedule=None):
    published, originals = {}, {}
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
        if schedule is not None and start <= origin < stop and origin not in schedule:
            raise ValueError('off-grid forecast origin')
        pair = (state['bundle'], until)
        if published.setdefault(origin, pair) != pair:
            raise ValueError('different bundle or deadline for one origin')
    return published, originals


def review(chain, rows, *, begin, end):
    """Use ascending generation order, including one state on either side of the day."""
    start, stop = instant(begin), instant(end)
    if stop - start != timedelta(days=1) or not 2 <= len(chain) <= 700 or not 1 <= len(rows) <= 400:
        raise ValueError('expected a bounded 24-hour trace')
    if instant(chain[0]['at']) >= start or instant(chain[-1]['at']) < stop:
        raise ValueError('incomplete observation window')
    schedule = {start + i * STEP for i in range(288)}
    published, originals = _validated_states(chain, start, stop, schedule)
    projections = set()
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


def _usable_interval(row, left, right, target):
    """Intersect the confirmed generation, bundle and optional product clocks."""
    if left >= right or not row['available']:
        return None
    right = min(right, instant(row['until']))
    if target is not None:
        window = row['windows'].get(target)
        if window is None:
            return None
        available, expires = map(instant, window)
        if expires <= available:
            raise ValueError('invalid product window')
        left, right = max(left, available), min(right, expires)
    return (left, right) if left < right else None


def confirmed_coverage(chain, *, begin, end, target=None):
    """Measure validity of the latest confirmed state, independent of capture cadence.

    Inputs are verified generations in sequence. Confirmation is the boundary
    for this metric. This is not a measurement of what a particular client saw.
    """
    start, stop = instant(begin), instant(end)
    if not timedelta() < stop-start <= timedelta(days=1) or not 2 <= len(chain) <= 700:
        raise ValueError('expected a bounded confirmation window')
    _validated_states(chain, start, stop)
    times = [instant(row['confirmed']) for row in chain]
    if times[0] > start or times[-1] < stop:
        raise ValueError('incomplete confirmation window')
    if any(a >= b for a, b in zip(times, times[1:])):
        raise ValueError('confirmation order differs from generation order')
    gaps = []

    def missing(a, b):
        if a >= b:
            return
        if gaps and gaps[-1][1] == a:
            gaps[-1] = (gaps[-1][0], b)
        else:
            gaps.append((a, b))

    for row, left, right in zip(chain, times, times[1:]):
        left, right = max(left, start), min(right, stop)
        interval = _usable_interval(row, left, right, target)
        if interval is None:
            missing(left, right)
        else:
            missing(left, interval[0])
            missing(interval[1], right)
    duration = sum((b-a for a, b in gaps), timedelta())
    return dict(begin=start.isoformat(), end=stop.isoformat(),
                unavailable_seconds=duration.total_seconds(),
                gaps=[dict(begin=a.isoformat(), end=b.isoformat(),
                           seconds=(b-a).total_seconds()) for a, b in gaps])


def confirmed_cadence(chain, *, begin, end, target=None):
    """Partition complete five-minute slots into new, carried and unavailable time.

    The caller pins the first scheduled origin. A confirmation at the next
    boundary is already late, even if its original deadline is still ahead.
    """
    coverage = confirmed_coverage(chain, begin=begin, end=end, target=target)
    start, stop = instant(begin), instant(end)
    count, remainder = divmod(stop - start, STEP)
    if remainder:
        raise ValueError('complete five-minute slots required')
    slots = [start + STEP * i for i in range(count)]
    _validated_states(chain, start, stop, set(slots))
    first = {}
    current = carried = timedelta()
    for row, successor in zip(chain, chain[1:]):
        interval = _usable_interval(row, max(start, instant(row['confirmed'])),
                                    min(stop, instant(successor['confirmed'])), target)
        if interval is None:
            continue
        left, right = interval
        origin = instant(row['origin'])
        # A generation can be current only in its own slot. The remainder
        # may cover multiple later slots, always up to the original expiry.
        boundary = min(origin + STEP, right)
        if origin >= start and left < boundary:
            first.setdefault(origin, left - origin)
            current += boundary - left
            left = boundary
        carried += right - left
    unavailable = stop - start - current - carried
    if unavailable.total_seconds() != coverage['unavailable_seconds']:
        raise ValueError('cadence and confirmation coverage disagree')
    return dict(slots=count, no_timely_issue=[t.isoformat() for t in slots if t not in first],
                current_slot_seconds=current.total_seconds(), carried_seconds=carried.total_seconds(),
                unavailable_seconds=unavailable.total_seconds(),
                max_first_confirmation_seconds=max(first.values()).total_seconds() if first else None)


def product_windows(state):
    """Extract bounded windows from a validated original, excluding ambiguous targets."""
    from collections import Counter
    bundle = state['forecast']
    if bundle is None:
        return {}
    products = bundle['products']
    counts = Counter(p['target'] for p in products)
    applicability = state['applicability'].get('products', {})
    return {p['target']: (p['available_at'], p['valid_until']) for p in products
            if counts[p['target']] == 1 and p['quality'] != 'unavailable'
            and applicability.get(p['target'], {}).get('available', True) is True}


def review_confirmations(store, latest_id, *, begin, end, targets, guard, cadence=False):
    """Read each confirmed original once, keeping only clocks and identities."""
    from household.state_confirmation import read_confirmed_state

    start, stop = instant(begin), instant(end)
    if not timedelta() < stop-start <= timedelta(days=1):
        raise ValueError('expected a bounded confirmation window')
    if (not isinstance(targets, (list, tuple)) or not 1 <= len(targets) <= 64
            or any(not isinstance(k, str) or not 1 <= len(k) <= 128 for k in targets)
            or len(set(targets)) != len(targets)):
        raise ValueError('distinct bounded product targets required')
    chain = []
    key = latest_id
    for _ in range(700):
        guard()
        marker, state = read_confirmed_state(store, key, guard=guard)
        bundle = state['forecast']
        chain.append(dict(state=key, seq=state['generation_sequence'],
                          previous=state['previous_state_id'], at=state['published_at'],
                          confirmed=marker['confirmed_at'], bundle=marker['bundle_id'],
                          origin=bundle and bundle['origin'], until=bundle and bundle['valid_until'],
                          available=state['component_status']['forecast']['available'],
                          windows=product_windows(state)))
        if instant(marker['confirmed_at']) <= start:
            break
        key = state['previous_state_id']
    else:
        raise ValueError('confirmation chain exceeds review bound')
    chain.reverse()
    overall = confirmed_coverage(chain, begin=begin, end=end)
    products = {}
    for target in targets:
        guard()
        products[target] = confirmed_coverage(chain, begin=begin, end=end, target=target)
    result = dict(first=chain[0]['state'], last=latest_id, confirmations=len(chain),
                  forecast=overall, products=products)
    if cadence:
        guard()
        result['cadence'] = confirmed_cadence(chain, begin=begin, end=end)
        by_target = result['cadence']['by_target'] = {}
        for target in targets:
            guard()
            by_target[target] = confirmed_cadence(chain, begin=begin, end=end, target=target)
    return result
