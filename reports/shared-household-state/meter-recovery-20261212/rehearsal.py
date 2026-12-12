"""Rehearse a bounded candidate merge against an isolated schedule copy only."""
from pathlib import Path
from time import monotonic
import os
import sys

from grouped import (check, read, read_private_file, now, canonical, schedule,
                     PublicationHeadroom, retained_candidate_validations,
                     ReceiptSelection, sha256, clock, _write_new)
from grouped_budget import proposal


def projected(raw, additions, reverse=False):
    index = schedule._parse_index(raw)
    check(canonical(index) == raw and 1 <= len(additions) <= 6, 'bounded canonical transition required')
    active = index['origins']
    for key, ref in additions.items():
        check(schedule.DIGEST.fullmatch(key), 'invalid retention key')
        if reverse:
            check(active.get(key) == ref, 'selected reference changed')
            del active[key]
        else:
            check(key not in active, 'active candidate conflict')
            active[key] = ref
    data = canonical(index)
    check(len(data) <= schedule.MAX_INDEX_BYTES and schedule._parse_index(data) == index, 'index limit')
    return data


def isolated(owner, work):
    check(work.resolve() == work and owner.samefile(work/'mock') and
          (owner/'outcomes').samefile(work/'mock/outcomes') and
          not owner.samefile(work/'live'), 'isolated owner required')
    for src in (work/'live', work/'live/outcomes', owner/'forecasts', owner/'packages'):
        check(os.statvfs(src).f_flag & os.ST_RDONLY, 'read-only original required')
    for name in ('forecasts', 'packages'):
        check((owner/name).samefile(work/'live'/name), 'different original source')


def eligible(folder, owner, rows, initial, selection, guard):
    additions = {}
    assessed = now()
    index = schedule._parse_index(initial)
    for row in sorted(rows, key=lambda r:r['origin']):
        guard()
        key, name = row['retention_id'], row['name']
        check(schedule.DIGEST.fullmatch(key) and schedule.MARKER.fullmatch(name), 'invalid original')
        if key in index['origins'] or not (folder/(key+'.replay.private.json')).exists():
            continue
        local = dict(index, origins={})
        check(schedule._enroll_marker(owner,local,name,guard,selection), 'ineligible original')
        if key not in local['origins']:
            pin = index['archive'][name[:2]]
            archived = schedule._read_archive_page(owner,name[:2],pin)[1][name]
            check(archived['retention_id'] == key, 'archive identity differs')
            continue
        ref = local['origins'][key]
        marker, origin, previous = schedule._read_scheduled_origin(owner,key,ref,assessed,guard,selection)
        check(previous is None and origin == clock(row['origin']), 'different original')
        report, size = proposal(folder,owner,key,ref,marker,origin,assessed)
        check(report is not None and size > 0, 'missing evidence')
        if schedule._next_outcome_requirement(marker,origin,report) is not None:
            continue
        check(key not in additions, 'duplicate fixed key')
        additions[key] = ref
        if len(additions) == 6:
            break
    return additions


def verify_added(owner, additions, selection, guard):
    for key, ref in additions.items():
        marker, origin, report = schedule._read_scheduled_origin(owner,key,ref,now(),guard,selection)
        check(report is not None and schedule._next_outcome_requirement(marker,origin,report) is None,
              'incomplete historical outcome')
    selection.verify()


def main():
    start = monotonic()
    root = Path.cwd()
    folder = root/'meter-recovery'
    work = Path(sys.argv[1])
    manifest = read(root/'CANDIDATE-MANIFEST.private.json')
    owner = Path(manifest['owner_store'])
    check(work.parent == folder and work.name.startswith('drill-'), 'private rehearsal directory required')
    isolated(owner,work)
    check(Path(schedule.__file__).resolve().is_relative_to(Path(manifest['candidate'])), 'different scorer')
    guard = PublicationHeadroom().check
    route = manifest['receipt_selection']
    selection = ReceiptSelection(Path(route['path']),manifest_sha256=route['sha256'],owner_store=owner)
    rows = read(root/'census-182733.private.json')['missing']
    check(len(rows) == len({r['retention_id'] for r in rows}) == 73, 'fixed distinct census')
    source = work/'live/outcomes'/schedule.INDEX_NAME
    snapshot = read_private_file(source,schedule.MAX_INDEX_BYTES)
    before = snapshot[0]
    index = schedule._parse_index(before)
    _write_new(owner/'outcomes'/schedule.INDEX_NAME,before)
    for shard, pin in index.get('archive',{}).items():
        guard()
        path = schedule._archive_page_path(owner,pin)
        _write_new(path,read_private_file(source.parent/path.name,schedule.MAX_INDEX_BYTES)[0])
        schedule._read_archive_page(owner,shard,pin)
    from transition import prepare, change
    isolated(owner,work)
    original, additions, files = prepare(owner,folder,selection,guard)
    check(original[0] == before, 'private snapshot differs')
    for name in ('forward','return'):
        (work/name).mkdir(mode=0o700)
    with retained_candidate_validations():
        forward = change(owner,selection,original,additions,files,work/'forward',guard)
    isolated(owner,work)
    new_snapshot = read_private_file(owner/'outcomes'/schedule.INDEX_NAME,schedule.MAX_INDEX_BYTES)
    after = new_snapshot[0]
    check(sha256(after).hexdigest() == forward['after'], 'changed forward index')
    with retained_candidate_validations():
        reverse = change(owner,selection,new_snapshot,additions,files,work/'return',guard,reverse=True)
    check(reverse['after'] == forward['before'] and
          read_private_file(owner/'outcomes'/schedule.INDEX_NAME,schedule.MAX_INDEX_BYTES)[0] == before,
          'return differs from original')
    check(read_private_file(source,schedule.MAX_INDEX_BYTES) == snapshot, 'live index advanced during rehearsal')
    result = dict(at=now().isoformat(),elapsed=monotonic()-start,active=len(index['origins']),
                  added=len(additions),archive_pages=len(index.get('archive',{})),
                  original=sha256(before).hexdigest(),projected=sha256(after).hexdigest(),
                  restored_exactly=True, production_writes=False)
    _write_new(work/'result.private.json',canonical(result))
    print(result)


if __name__ == '__main__':
    main()
