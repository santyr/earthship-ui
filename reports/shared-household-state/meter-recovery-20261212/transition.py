"""Bounded multiday recovery. Only exact, replayed, complete reports are eligible."""
from pathlib import Path
from time import monotonic
import os

from component_household_capacity import capacity
from weather_learning.worker import collector_lock
from grouped import (check, now, read, read_private_file, sha256, canonical,
                     schedule, retained_candidate_validations, _write_new)
from rehearsal import eligible, projected, verify_added


def prepare(owner, folder, selection, guard):
    snapshot = read_private_file(owner/'outcomes'/schedule.INDEX_NAME,schedule.MAX_INDEX_BYTES)
    before = snapshot[0]
    rows = read(folder.parent/'census-182733.private.json')['missing']
    check(len(rows) == len({r['retention_id'] for r in rows}) == 73, 'fixed census required')
    with retained_candidate_validations():
        additions = eligible(folder,owner,rows,before,selection,guard)
    after = projected(before,additions)
    check(projected(after,additions,True) == before, 'unverified rollback')
    files = {}
    for ref in additions.values():
        dest = Path(ref['report_path'])
        check(dest == owner/'outcomes'/(ref['report_sha256']+schedule.SUFFIX), 'unexpected report path')
        data = read_private_file(folder/'reports'/dest.name,schedule.MAX_BYTES+327680)[0]
        check(sha256(data).hexdigest() == ref['report_sha256'], 'different private outcome')
        files[dest] = data
    check(len(files) == len(additions), 'duplicate proposed report')
    selection.verify()
    guard()
    return snapshot, additions, files


def pins(owner, selection, additions):
    return dict(schema='earthship-private-complete-outcome-recovery/v1',owner=str(owner),
                receipt_selection_id=selection.id,additions=additions)


def change(owner, selection, snapshot, additions, files, evidence, guard, reverse=False):
    """Preserve unrelated entries. Write reports first and flip the index once."""
    started = monotonic()
    path = owner/'outcomes'/schedule.INDEX_NAME
    before = snapshot[0]
    after = projected(before, additions, reverse)
    check(projected(after, additions, not reverse) == before, 'irreversible change')
    check(set(files) == {Path(ref['report_path']) for ref in additions.values()}
          and len(files) == len(additions), 'report set differs')
    for ref in additions.values():
        dest = Path(ref['report_path'])
        check(dest == path.parent/(sha256(files[dest]).hexdigest()+schedule.SUFFIX)
              and dest.name == ref['report_sha256']+schedule.SUFFIX, 'different report bytes')
    count = len(additions)
    plan = pins(owner,selection,additions)
    intent = dict(plan=plan,reverse=reverse,at=now().isoformat(),before=sha256(before).hexdigest(),
                  after=sha256(after).hexdigest())
    _write_new(evidence/'before.json',before)
    _write_new(evidence/'intent.json',canonical(intent))
    _write_new(evidence/'after.json',after)
    schedule._sync_index_directory(evidence/'intent.json')
    def reserve(size):
        capacity(owner,size,guard=guard,reserve_entries=4)
    with collector_lock(owner/'worker.lock'), collector_lock(path.parent/'worker.lock'):
        guard()
        check(read_private_file(path,schedule.MAX_INDEX_BYTES) == snapshot, 'concurrent schedule change')
        index = schedule._parse_index(before)
        selection.verify()
        for key,ref in additions.items():
            name = Path(ref['marker_path']).name
            check(schedule.MARKER.fullmatch(name) and str(owner/'forecasts'/name) == ref['marker_path'],
                  'different marker path')
            pin = index.get('archive',{}).get(name[:2])
            if pin:
                check(name not in schedule._read_archive_page(owner,name[:2],pin)[1], 'already archived')
            if not reverse:
                local = dict(index,origins={})
                check(schedule._enroll_marker(owner,local,name,guard,selection), 'ineligible marker')
                check(local['origins'][key] == dict(ref,report_path=None,report_sha256=None),
                      'unexpected marker selection')
        if not reverse:
            capacity(owner,sum(map(len,files.values()))+len(after)+16384,guard=guard,reserve_entries=count+4)
            for dest,raw in files.items():
                guard()
                check(not os.path.lexists(dest), 'existing unselected report requires reconciliation')
                schedule._immutable(dest,raw)
        verify_added(owner,additions,selection,guard)
        check(read_private_file(path,schedule.MAX_INDEX_BYTES) == snapshot, 'changed during staging')
        schedule._save_index(path,schedule._parse_index(after),reserve=reserve,guard=guard)
        check(read_private_file(path,schedule.MAX_INDEX_BYTES)[0] == after, 'index readback failed')
        verify_added(owner,additions,selection,guard)
        check(all(read_private_file(p,len(data))[0] == data for p,data in files.items()), 'original changed')
    result = dict(intent,completed=now().isoformat(),elapsed=monotonic()-started)
    _write_new(evidence/'completed.json',canonical(result))
    schedule._sync_index_directory(evidence/'completed.json')
    return result
