"""Private recovery assessment. No production writer, enrollment or publication."""
from collections import Counter
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
import gzip
import os
import sys

from household import multiday_schedule as schedule
from household import shared_energy_schedule as shared
from household.calibrated_receipt_selection import ReceiptSelection
from household.calibrated_multiday_pack import retained_candidate_validations
from household.energy_configuration_capture import collect_configuration
from household.codec import canonical, identity, loads
from household.state_fields import clock
from household.state_storage import read_private_file, _write_new
from household_cycle_pressure import PublicationHeadroom
from meter_packets import check, validate, now, GRACE, HOUR, path_for, LIMIT


def sources(origin, available, cutoff, lookup):
    """Include all mature required packets or defer the entire original."""
    hours, endpoints = {}, {}
    for h in schedule.HORIZONS:
        target = origin + timedelta(hours=h)
        if target + GRACE > cutoff:
            break
        hour, endpoint = lookup(target)
        check(endpoint is not None and clock(endpoint['target_at']) == target
              and clock(endpoint['received_at']) <= cutoff, 'missing or later endpoint')
        endpoints[str(h)] = endpoint
        if available <= target-HOUR:
            check(hour is not None and clock(hour['window_start']) == target-HOUR
                  and clock(hour['window_end']) == target and clock(hour['received_at']) <= cutoff,
                  'missing or later load window')
            hours[str(h)] = hour
    check(endpoints, 'no mature observations')
    return hours, endpoints


def select(owner, index, selection, row, guard):
    """Never prepare a second copy of a scheduled or archived observation."""
    name, key = row['name'], row['retention_id']
    check(schedule.MARKER.fullmatch(name) and key not in index['origins'], 'unexpected or enrolled candidate')
    shard = name[:2]
    pin = index.get('archive',{}).get(shard)
    if pin:
        check(name not in schedule._read_archive_page(owner,shard,pin)[1], 'already archived')
    local = dict(index, origins={})
    check(schedule._enroll_marker(owner,local,name,guard,selection), 'ineligible original')
    ref = local['origins'][key]
    marker, origin, previous = schedule._read_scheduled_origin(owner,key,ref,now(),guard,selection)
    check(previous is None and origin == clock(row['origin']) and ref['marker_path']==str(owner/'forecasts'/name),
          'original marker or clock changed')
    return ref, marker, origin


def read(path):
    return loads(read_private_file(path,1<<20)[0])


def assess(owner, row, selection, folder, guard):
    index = owner/'outcomes'/schedule.INDEX_NAME
    core = owner/'outcomes'/'shared-index.json'
    snapshots = {path:read_private_file(path,1<<20) for path in (index,core)}
    ref, marker, origin = select(owner,schedule._parse_index(snapshots[index][0]),selection,row,guard)
    target_rows = read(folder/'private/index.json')['rows']
    late = {clock(r['target']):r['digest'] for r in target_rows}
    check(len(target_rows)==len(late)==33,'bounded original recovery set required')
    chosen = Counter()
    cutoff = now()
    def lookup(target):
        guard()
        pair = shared.retained_source_packets(owner_store=owner,shared_store=owner.parent/'shared-state',
                                             target=target,now=cutoff,guard=guard)
        if target not in late or None not in pair:
            chosen['shared'] += 1
            return pair
        raw = read_private_file(path_for(folder/'private',target),LIMIT)[0]
        check(sha256(raw).hexdigest()==late[target],'changed meter packet')
        captured = loads(raw)
        validate(captured,target,cutoff)
        chosen['late'] += 1
        return tuple(item if item is not None else captured[k]
                     for item,k in zip(pair,('hour','endpoint'),strict=True))
    hours,endpoints = sources(origin,clock(marker['available_at']),cutoff,lookup)
    config = collect_configuration().to_dict()
    marker_path = Path(ref['marker_path'])
    packed = schedule._packed_candidate(selection,owner,marker_path,ref['marker_sha256'],guard)
    args = dict(owner_store=owner, marker_path=marker_path, marker_sha256=ref['marker_sha256'],
                interpreter=sys.executable, scratch=folder/'scratch', hour_sources=hours, endpoint_sources=endpoints,
                outcome_configuration=config, assessed_at=now(), guard=guard, packed_candidate=packed)
    check(sum(origin+timedelta(hours=h)+GRACE <= args['assessed_at'] for h in schedule.HORIZONS)==len(endpoints),
          'maturity changed during assessment')
    report=schedule.seal_retained_outcomes(**args)
    score=report['score']
    check(report['retention_id']==row['retention_id'] and report['automatic_actuation'] is False
          and report['promotion_allowed'] is False and score['inputs']['availability']['available_at']==marker['available_at']
          and score['inputs']['hour_sources']==hours and score['inputs']['endpoint_sources']==endpoints
          and report['report_id']==identity({k:v for k,v in report.items() if k!='report_id'}),
          'original outcome binding differs')
    for path,snapshot in snapshots.items():
        check(read_private_file(path,1<<20)==snapshot,'index changed during read')
    selection.verify()
    guard()
    compressed=gzip.compress(canonical(report),compresslevel=3,mtime=0)
    check(len(compressed)<=schedule.MAX_BYTES+327680,'report too large')
    pin=sha256(compressed).hexdigest()
    output=folder/'reports'/(pin+schedule.SUFFIX)
    _write_new(output,compressed)
    check(read_private_file(output,schedule.MAX_BYTES+327680)[0]==compressed,'readback differs')
    summary=dict(origin=origin.isoformat(), assessed=score['inputs']['assessed_at'], sources=dict(chosen),
                 hours=len(hours), endpoints=len(endpoints), bytes=len(compressed), packed=packed is not None,
                 statuses={k:[v['load']['status'],v['soc']['status']] for k,v in score['output']['by_horizon'].items()},
                 report_sha256=pin,production_writes=False)
    _write_new(folder/'reports'/(row['retention_id']+'.private.json'),canonical(summary))
    return summary


def main():
    folder=Path.cwd()/'meter-recovery'
    manifest=read(Path.cwd()/'CANDIDATE-MANIFEST.private.json')
    owner=Path(manifest['owner_store'])
    for root in (owner,owner.parent/'shared-state',Path(manifest['candidate'])):
        check(os.statvfs(root).f_flag & os.ST_RDONLY,'read-only owner and scorer required')
    check(Path(schedule.__file__).resolve().is_relative_to(Path(manifest['candidate'])), 'wrong scorer')
    route=manifest['receipt_selection']
    selection=ReceiptSelection(Path(route['path']),manifest_sha256=route['sha256'],owner_store=owner)
    rows=read(Path.cwd()/'census-182733.private.json')['missing']
    check(len(rows)==73,'fixed census required')
    row,=[r for r in rows if r['origin']==sys.argv[1]]
    with retained_candidate_validations():
        print(assess(owner,row,selection,folder,PublicationHeadroom().check))


if __name__=='__main__':
    main()
