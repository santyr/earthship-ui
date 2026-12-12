"""Read-only counterfactual enrollment against a single live schedule snapshot."""
from collections import Counter
from datetime import datetime, timezone, timedelta
from hashlib import sha256
from pathlib import Path
from time import monotonic
import os

from component_household_capacity import capacity
from household.codec import canonical, loads
from household.calibrated_multiday_pack import retained_candidate_validations
from household.state_storage import read_private_file, signature, _write_new
from household_cycle_pressure import PublicationHeadroom
from multiday_revisions import schedule, check, MAX_ENTRIES
from revision_drill import selected_routes


def pending(marker, origin, previous):
    """One future report per required lead if both acquisitions succeed together."""
    inputs = previous['score']['inputs'] if previous else {}
    available = schedule.clock(marker['available_at'])
    return [h for h in schedule.HORIZONS if
            str(h) not in inputs.get('endpoint_sources', {}) or
            (available <= origin + timedelta(hours=h-1) and str(h) not in inputs.get('hour_sources', {}))]


def inspect(owner, selection, rows, guard):
    check(0 < len(rows) <= 128 and len({row['retention_id'] for row in rows}) == len(rows),
          'bounded distinct census required')
    outcomes = owner / 'outcomes'
    before = signature(outcomes)
    path = outcomes / schedule.INDEX_NAME
    snap = read_private_file(path, schedule.MAX_INDEX_BYTES)
    index = schedule._parse_index(snap[0])
    now = datetime.now(timezone.utc)
    used = 0
    with os.scandir(outcomes) as stream:
        for _ in stream:
            used += 1
            check(used <= MAX_ENTRIES, 'owner exceeded outcome limit')
            if used % 64 == 0:
                guard()
    capacity(owner, 16384, guard=guard)
    initial = set(index['origins'])
    counts = Counter()
    outstanding = Counter()
    with retained_candidate_validations():
        for row in sorted(rows, key=lambda item: (schedule.clock(item['origin']), item['retention_id'])):
            key, name = row['retention_id'], row['name']
            check(schedule.MARKER.fullmatch(name), 'invalid original marker name')
            if key in initial:
                counts['already_enrolled'] += 1
            else:
                check(len(index['origins']) < schedule.MAX_ORIGINS, 'active schedule full')
                check(schedule._enroll_marker(owner, index, name, guard, selection), 'ineligible offer')
                if key not in index['origins']:
                    shard = name[:2]
                    entries = schedule._read_archive_page(owner, shard, index['archive'][shard])[1]
                    check(entries[name]['retention_id'] == key, 'different archived marker')
                    counts['archived'] += 1
                    continue
                counts['proposed'] += 1
            check(index['origins'][key]['marker_path'] == str(owner / 'forecasts' / name), 'marker differs')
        encoded = canonical(index)
        check(len(encoded) <= schedule.MAX_INDEX_BYTES and schedule._parse_index(encoded) == index,
              'unreadable proposed index')
        origins = {row['retention_id']: schedule.clock(row['origin']) for row in rows}
        for key, ref in index['origins'].items():
            marker, origin, previous = schedule._read_scheduled_origin(owner, key, ref, now, guard, selection)
            check(key not in origins or origin == origins[key], 'retained origin changed')
            leads = pending(marker, origin, previous)
            first = schedule._next_outcome_requirement(marker, origin, previous)
            check((first[1] if first else None) == (leads[0] if leads else None), 'scheduler mismatch')
            bucket = 'existing' if key in initial else 'proposed'
            outstanding[bucket] += len(leads)
            outstanding[bucket + '_mature'] += sum(origin + timedelta(hours=h, minutes=5) <= now for h in leads)
    selection.verify()
    guard()
    check(read_private_file(path, schedule.MAX_INDEX_BYTES) == snap and signature(outcomes) == before,
          'live schedule or outcomes changed')
    return dict(at=now.isoformat(), counts=dict(counts), existing_origins=len(initial),
                proposed_total=len(index['origins']), schedule_bytes=len(encoded), required=dict(outstanding),
                entries=used, unreserved=MAX_ENTRIES-used, before=sha256(snap[0]).hexdigest(),
                proposed_sha256=sha256(encoded).hexdigest(), live_writes=False, activation_authorized=False)


if __name__ == '__main__':
    start = monotonic()
    manifest = loads(read_private_file(Path.cwd() / 'CANDIDATE-MANIFEST.private.json', 1 << 20)[0])
    owner = Path(manifest['owner_store'])
    check(os.statvfs(owner).f_flag & os.ST_RDONLY, 'read-only original namespace required')
    selection, _ = selected_routes(owner, manifest['receipt_selection'])
    rows = loads(read_private_file(Path.cwd() / 'census-182733.private.json', 1 << 20)[0])['missing']
    result = inspect(owner, selection, rows, PublicationHeadroom().check)
    result['elapsed'] = monotonic()-start
    name = 'budget-' + schedule.clock(result['at']).strftime('%Y%m%dT%H%M%S') + '.private.json'
    _write_new(Path(__file__).parent / name, canonical(result))
    print(result)
