"""Read-only offline adapter for a pinned HOME multiday schedule snapshot."""
from hashlib import sha256
from pathlib import Path

from household import multiday_schedule as schedule
from household.codec import identity, loads
from household.state_fields import clock
from household_observation import _private_file
from review_dc_forecast import FIRST, issues
from score_dc_forecast import evaluate


def references(owner, index, guard):
    for key, ref in index['origins'].items():
        yield key, ref, None
    for shard, pin in index.get('archive', {}).items():
        guard()
        _, entries = schedule._read_archive_page(owner, shard, pin)
        for entry in entries.values():
            yield entry['retention_id'], entry['reference'], entry['report_id']


def records(owner, index, selection, guard):
    """Stream verified slots only, keeping at most one archive page open."""
    slots = set(issues())
    seen = set()
    selection.verify()
    for key, ref, archived in references(owner, index, guard):
        guard()
        if key in seen:
            raise ValueError('duplicate schedule identity')
        seen.add(key)
        path = Path(ref['marker_path'])
        if path.parent != owner/'forecasts' or not schedule.MARKER.fullmatch(path.name):
            raise ValueError('invalid marker path')
        raw, _ = _private_file(path, 32768)
        marker = loads(raw)
        if (sha256(raw).hexdigest() != ref['marker_sha256'] or marker['retention_id'] != key
                or identity({k: v for k, v in marker.items() if k != 'retention_id'}) != key):
            raise ValueError('marker differs from pinned schedule')
        # Retention cannot precede the issue. Older markers cannot fill a slot.
        available = clock(marker['available_at'])
        if available < FIRST:
            continue
        original, receipt, origin, report = schedule._original(owner, ref, guard, selection)
        if (original != marker or marker['candidate_id'] != receipt['candidate']['candidate_id']
                or available < origin or marker['available_while_fresh'] is not True
                or marker['population'] != 'prospective_candidate'
                or marker['operationally_selected'] is not False or marker['automatic_actuation'] is not False):
            raise ValueError('original multiday marker differs')
        if archived is not None and (report is None or archived != report['report_id']):
            raise ValueError('archived report differs')
        if report is not None and (report['promotion_allowed'] is not False
                                   or report['automatic_actuation'] is not False
                                   or clock(report['score']['inputs']['availability']['available_at']) != available):
            raise ValueError('original availability or authority differs')
        if origin in slots:
            yield dict(origin=origin.isoformat(), receipt=receipt, score=None if report is None else report['score'])
    selection.verify()
    guard()


def review(owner, raw, digest, selection, at, guard):
    """Caller pins raw index and selection to the same read-only snapshot."""
    if len(raw) > schedule.MAX_INDEX_BYTES or sha256(raw).hexdigest() != digest:
        raise ValueError('schedule snapshot differs')
    index = schedule._parse_index(raw)
    result = evaluate(records(owner, index, selection, guard), at)
    selection.verify()
    guard()
    return dict(result, schedule_sha256=digest, assessed_at=at.isoformat())
