"""Compare original hourly offers with a pinned schedule, without writing state."""
import argparse
from bisect import bisect_right
from collections import Counter
from datetime import timedelta
from hashlib import sha256
import json
import os
from pathlib import Path
import time

from component_household_capacity import forecast_entry_limit
from household import multiday_schedule as schedule
from household.calibrated_receipt_selection import ReceiptSelection
from household.codec import identity, loads
from household.state_fields import clock
from household_observation import _private_file


def directory_pin(path):
    stat = path.stat()
    return stat.st_dev, stat.st_ino, stat.st_mtime_ns, stat.st_ctime_ns


def inspect_marker(owner, index, name, raw, guard, selection):
    # Separate scratch membership for each probe, even at the active limit.
    probe = dict(index, origins=index['origins'].copy())
    if not schedule._enroll_marker(owner, probe, name, guard, selection):
        return None
    key = loads(raw)['retention_id']
    if key in index['origins']:
        state, ref = 'active', index['origins'][key]
    elif key in probe['origins']:
        state, ref = 'unscheduled', probe['origins'][key]
    else:
        pin = index['archive'][name[:2]]
        _, entries = schedule._read_archive_page(owner, name[:2], pin)
        state, ref = 'archived', entries[name]['reference']
    if (ref['marker_path'] != str(owner / 'forecasts' / name)
            or ref['marker_sha256'] != sha256(raw).hexdigest()):
        raise ValueError('marker differs from schedule')
    marker, _, origin, report = schedule._original(owner, ref, guard, selection)
    if marker != loads(raw):
        raise ValueError('original marker changed')
    return dict(origin=origin.isoformat(), available_at=marker['available_at'],
                marker_sha256=ref['marker_sha256'], membership=state,
                has_report=report is not None)


def coverage(owner, start, end, selection, guard, *, priority=False, progress=False):
    if priority and progress:
        raise ValueError('choose either priority or progress')
    if not timedelta() < end - start <= timedelta(hours=48):
        raise ValueError('positive window up to 48 hours required')
    path = owner / 'outcomes' / schedule.INDEX_NAME
    raw, signature = _private_file(path, schedule.MAX_INDEX_BYTES)
    index = schedule._parse_index(raw)
    folder = owner / 'forecasts'
    pin = directory_pin(folder)
    limit = forecast_entry_limit()
    inventory = {}
    rows = []
    receipts = {}
    markers = in_window = 0
    with os.scandir(folder) as files:
        for number, entry in enumerate(files):
            guard()
            if number >= limit:
                raise ValueError('forecast inventory exceeds selected capacity')
            inventory[entry.name] = None
            if not schedule.MARKER.fullmatch(entry.name):
                continue
            markers += 1
            marker, inventory[entry.name] = _private_file(Path(entry.path), 32768)
            if not start <= clock(loads(marker)['available_at']) < end:
                continue
            in_window += 1
            if in_window > 1024:
                raise ValueError('split the availability window')
            row = inspect_marker(owner, index, entry.name, marker, guard, selection)
            if row:
                rows.append(row)
                receipts[row["marker_sha256"]] = entry.name.split(".")[0]
    if progress:
        # Count every marker, including those outside the eligibility window.
        # This is the deployed cursor's lexical order, not issue-time order.
        names = sorted(name for name, signature_ in inventory.items() if signature_ is not None)
        start_position = bisect_right(names, index['cursor']) if index['cursor'] else 0
        for offset, row in enumerate(rows):
            if row['membership'] == 'unscheduled':
                name = receipts[row['marker_sha256']] + '.multiday-retention-v2.json'
                position = bisect_right(names, name)
                if not position or names[position - 1] != name:
                    raise ValueError('marker missing from discovery order')
                rows[offset] = dict(row, cursor_distance=(position - 1 - start_position) % len(names) + 1)
        guard()
    # Directory timestamps alone can miss changes within one clock tick.
    with os.scandir(folder) as files:
        for entry in files:
            guard()
            if entry.name not in inventory:
                raise ValueError('inventory changed during audit')
            expected = inventory.pop(entry.name)
            if expected is not None:
                st = entry.stat(follow_symlinks=False)
                if expected != (st.st_dev, st.st_ino, st.st_mode, st.st_size,
                                st.st_mtime_ns, st.st_ctime_ns):
                    raise ValueError('marker changed during audit')
    if inventory:
        raise ValueError('inventory changed during audit')
    if selection is not None:
        selection.verify()
    guard()
    if (directory_pin(folder) != pin
            or _private_file(path, schedule.MAX_INDEX_BYTES) != (raw, signature)):
        raise ValueError('inventory or index changed during audit')
    rows.sort(key=lambda r: (r['origin'], r['marker_sha256']))
    if priority:
        pairs = [receipts[r['marker_sha256']] + ':' + r['marker_sha256']
                 for r in rows if r['membership'] == 'unscheduled']
        if len(pairs) > 64:
            raise ValueError('split the discovery priority window')
        return ','.join([identity(index.get('archive', {})), *pairs]) if pairs else ''
    result = dict(schema='earthship-hourly-coverage/v1', index_sha256=sha256(raw).hexdigest(),
                available_from=start.isoformat(), available_until=end.isoformat(),
                markers=markers, in_window=in_window, active=len(index['origins']),
                membership=Counter(row['membership'] for row in rows),
                distinct_origins=len({row['origin'] for row in rows}),
                issues=rows)
    if progress:
        result.update(schema='earthship-hourly-coverage/v2',
                      active_slots_free=schedule.MAX_ORIGINS-len(index['origins']))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('owner', type=Path)
    parser.add_argument('start', type=clock)
    parser.add_argument('end', type=clock)
    parser.add_argument('--selection')
    parser.add_argument('--selection-sha256')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--cursor-progress', action='store_true',
                      help='include marker distances and active headroom in the v2 report')
    mode.add_argument('--discovery-priority', action='store_true',
                        help='emit a bounded private scorer hint instead of the coverage report')
    args = parser.parse_args()
    if (args.selection is None) != (args.selection_sha256 is None):
        parser.error('supply the receipt selection and its digest together')
    deadline = time.monotonic() + 120

    def check():
        if time.monotonic() >= deadline:
            raise TimeoutError('coverage audit deadline')

    selected = None
    if args.selection is not None:
        selected = ReceiptSelection(args.selection, manifest_sha256=args.selection_sha256,
                                    owner_store=args.owner)
    result = coverage(args.owner, args.start, args.end, selected, check,
                      priority=args.discovery_priority, progress=args.cursor_progress)
    print(result if args.discovery_priority else json.dumps(result, sort_keys=True))
