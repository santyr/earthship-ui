"""Read-only weather validity audit over retained publication receipts."""
from .state_fields import DIGEST, clock


def audit_confirmed_weather_continuity(store, state_ids, *, guard):
    """Measure uncovered intervals among explicitly supplied confirmed roots."""
    from .state_confirmation import read_confirmed_state

    if (not isinstance(state_ids, list) or len(state_ids) > 512
            or any(not isinstance(value, str) or not DIGEST.fullmatch(value)
                   for value in state_ids)
            or len(set(state_ids)) != len(state_ids)):
        raise ValueError('at most 512 distinct original confirmation identities required')

    intervals = []
    for state_id in state_ids:
        guard()
        marker, state = read_confirmed_state(store, state_id, guard=guard)
        bundle = state['forecast']
        weather = (bundle or {}).get('weather')
        if not weather:
            continue
        confirmed = clock(marker['confirmed_at'])
        start = max(confirmed, clock(bundle['available_at']), clock(weather['available_at']))
        expiry = min(clock(bundle['valid_until']), clock(weather['valid_until']))
        if start < expiry:
            intervals.append((start, expiry, state_id))

    gaps = []
    covered_until = None
    preceding_state_id = None
    for start, expiry, state_id in sorted(intervals):
        if covered_until is not None and start > covered_until:
            gaps.append(dict(
                start=covered_until.isoformat(), end=start.isoformat(),
                seconds=(start - covered_until).total_seconds(),
                preceding_state_id=preceding_state_id, successor_state_id=state_id,
            ))
        if covered_until is None or expiry > covered_until:
            covered_until = expiry
            preceding_state_id = state_id
    return dict(status='observed' if len(intervals) >= 2 else 'insufficient_evidence',
                coverage_scope='supplied_confirmed_roots_only',
                supplied_root_count=len(state_ids), usable_weather_roots=len(intervals),
                gaps=gaps)


def select_opportunity_confirmations(store, *, start, end, guard):
    """Follow a bounded checkpoint window and retain only confirmed candidates."""
    from datetime import timedelta
    from pathlib import Path

    from .forecast_opportunity import read_checkpoint, read_head
    from .state_confirmation import BUCKET, MAX_BYTES
    from .state_storage import read_private_file

    start, end = clock(start), clock(end)
    if not timedelta(0) < end - start <= timedelta(hours=25):
        raise ValueError('weather continuity checkpoint window must be at most 25 hours')
    cursor = read_head(store)
    visited = set()
    candidates = set()
    latest = None
    while cursor is not None:
        guard()
        pin, row = cursor
        recorded = clock(row['recorded_at'])
        if latest is not None and recorded > latest:
            raise ValueError('weather continuity checkpoint clocks reversed')
        if recorded < start:
            break
        if pin in visited or len(visited) >= 1600:
            raise ValueError('bounded acyclic weather continuity checkpoint chain required')
        visited.add(pin)
        latest = recorded
        if recorded < end and row['phase'] == 'prepared':
            candidates.add(row['candidate_state_id'])
        parent = row['previous_checkpoint']
        cursor = None if parent is None else (parent, read_checkpoint(store, parent))

    confirmed = []
    guard()
    for state_id in sorted(candidates):
        guard()
        if not isinstance(state_id, str) or not DIGEST.fullmatch(state_id):
            raise ValueError('prepared weather continuity candidate identity required')
        try:
            read_private_file(Path(store) / BUCKET / (state_id + '.json'), MAX_BYTES)
        except FileNotFoundError:
            continue
        confirmed.append(state_id)
    return dict(state_ids=confirmed, scanned_checkpoints=len(visited),
                prepared_candidates=len(candidates), unconfirmed_candidates=len(candidates)-len(confirmed),
                checkpoint_start=start.isoformat(), checkpoint_end=end.isoformat(),
                reached_preceding_checkpoint=cursor is not None)
