"""Reconcile previously missing offers against selected, archived and retained inputs."""
from collections import Counter
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import os
from pathlib import Path
from time import monotonic

from household import multiday_schedule as schedule
from household import shared_energy_schedule as core
from household.calibrated_receipt_selection import ReceiptSelection
from household.calibrated_multiday_pack import retained_candidate_validations
from household.codec import canonical, identity, loads
from household.state_fields import clock
from household.state_storage import read_private_file
from household_cycle_pressure import PublicationHeadroom
from multiday_revisions import check


def packet_coverage(issues, lookup, now):
    """Count each candidate and lead separately even for overlapping target clocks."""
    cache = {}
    totals = Counter()
    by_lead = {str(h): Counter() for h in schedule.HORIZONS}
    details = {}
    check(0 < len(issues) <= 128, 'bounded reconciliation batch required')
    for key, (issued, available, inputs) in issues.items():
        details[key] = {}
        for h in schedule.HORIZONS:
            lead = str(h)
            target = issued + timedelta(hours=h)
            need_hour = available <= target - timedelta(hours=1) and lead not in inputs.get('hour_sources', {})
            need_endpoint = lead not in inputs.get('endpoint_sources', {})
            if now < target + timedelta(minutes=5):
                status = 'immature'
            elif not (need_hour or need_endpoint):
                status = 'retained_in_candidate'
            else:
                if target not in cache:
                    cache[target] = tuple(identity(p) if p is not None else None for p in lookup(target))
                hour, endpoint = cache[target]
                missing = []
                if need_hour and hour is None:
                    missing.append('hour')
                if need_endpoint and endpoint is None:
                    missing.append('endpoint')
                status = 'missing_' + '_'.join(missing) if missing else 'packets_present'
            totals[status] += 1
            by_lead[lead][status] += 1
            details[key][lead] = status
    return dict(totals=dict(totals), by_lead=by_lead, details=details,
                targets={t.isoformat(): v for t, v in cache.items()})


def reconcile(owner, shared, candidates, selection, guard):
    check(0 < len(candidates) <= 128, 'bounded candidate census required')
    index_path = owner / 'outcomes' / schedule.INDEX_NAME
    core_path = owner / 'outcomes' / 'shared-index.json'
    before = {p: read_private_file(p, 1 << 20) for p in (index_path, core_path)}
    index = schedule._parse_index(before[index_path][0])
    now = datetime.now(timezone.utc)
    membership = {}
    issues = {}
    with retained_candidate_validations():
        for row in candidates:
            guard()
            key, name = row['retention_id'], row['name']
            check(schedule.MARKER.fullmatch(name) and key not in issues, 'invalid census row')
            ref = index['origins'].get(key)
            shard = name[:2]
            pin = index.get('archive', {}).get(shard)
            archived = schedule._read_archive_page(owner, shard, pin)[1].get(name) if pin else None
            if archived:
                check(ref is None and archived['retention_id'] == key, 'archive membership differs')
                ref = archived['reference']
                membership[key] = 'archived'
            elif ref:
                membership[key] = 'enrolled'
            else:
                # Isolate each test enrollment, including when the real schedule is nearly full.
                local = dict(index, origins={})
                check(schedule._enroll_marker(owner, local, name, guard, selection), 'ineligible marker')
                ref = local['origins'][key]
                membership[key] = 'missing'
            check(ref['marker_path'] == str(owner / 'forecasts' / name), 'candidate path differs')
            marker, origin, previous = schedule._read_scheduled_origin(owner, key, ref, now, guard, selection)
            check(clock(row['origin']) == origin, 'candidate origin differs')
            issues[key] = (origin, clock(marker['available_at']), previous['score']['inputs'] if previous else {})
    def lookup(target):
        guard()
        return core.retained_source_packets(owner_store=owner, shared_store=shared, target=target,
                                            now=now, guard=guard)
    result = packet_coverage(issues, lookup, now)
    selection.verify()
    guard()
    for path, snap in before.items():
        check(read_private_file(path, 1 << 20) == snap, 'scoring index changed')
    result.update(at=now.isoformat(), membership=membership, counts=dict(Counter(membership.values())),
                  indexes={p.name: sha256(s[0]).hexdigest() for p, s in before.items()},
                  measurements_acquired=False, operational_selection_changed=False, automatic_actuation=False)
    return result


if __name__ == '__main__':
    start = monotonic()
    manifest = loads(Path('CANDIDATE-MANIFEST.private.json').read_bytes())
    owner = Path(manifest['owner_store'])
    shared = owner.parent / 'shared-state'
    for root in (owner, shared):
        check(os.statvfs(root).f_flag & os.ST_RDONLY, 'read-only production input required')
    check(Path(schedule.__file__).resolve().is_relative_to(Path(manifest['candidate'])), 'unexpected scorer')
    route = manifest['receipt_selection']
    selected = ReceiptSelection(Path(route['path']), manifest_sha256=route['sha256'], owner_store=owner)
    rows = loads(Path('census-182733.private.json').read_bytes())['missing']
    output = reconcile(owner, shared, rows, selected, PublicationHeadroom().check)
    output['elapsed'] = monotonic() - start
    name = 'coverage-' + clock(output['at']).strftime('%Y%m%dT%H%M%S') + '.private.json'
    with (Path(__file__).parent / name).open('xb') as stream:
        stream.write(canonical(output))
    print(name, output['counts'], output['totals'], len(output['targets']), output['elapsed'])
