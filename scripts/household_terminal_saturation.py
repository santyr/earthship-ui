"""Offline terminal accounting by contemporaneous BMS support, one original hour at a time."""
from datetime import timedelta
import gzip
from hashlib import sha256
import json
from math import fsum, isclose
from pathlib import Path

from earthship_energy import bms_evidence, power_evidence, power_intervals
from household_pv_window import policy_cutover
from weather_learning import energy_history
from weather_learning.contracts import identity, instant


def _partition(soc, start, end):
    """Include unknown spans so that missing SoC never erases terminal energy."""
    cursor = start
    for segment in soc:
        if cursor < segment.start:
            yield cursor, segment.start, 'unknown_soc'
        yield segment.start, segment.end, 'at_100' if segment.soc == 100 else 'below_100'
        cursor = segment.end
    if cursor < end:
        yield cursor, end, 'unknown_soc'


def _account(intervals, duration, start, end):
    value = power_intervals.account_power_intervals(intervals, window_start=start, window_end=end)
    covered = value.covered_seconds
    if covered > duration + 1e-6:
        raise ValueError('terminal coverage exceeds partition')
    return dict(soc_seconds=duration, covered_seconds=covered, missing_seconds=max(0, duration-covered),
                terminal_charge_kwh=value.positive_kwh if covered else None,
                terminal_discharge_kwh=value.negative_kwh if covered else None)


def reconcile_hour(source, *, expected_start=None, known_at=None):
    """Retrospective only. Keep original validity, recording and persistence barriers."""
    energy_history.validate_source(source)
    start, end = instant(source['start']), instant(source['end'])
    received = instant(source['received_at'])
    if expected_start is not None and start != expected_start:
        raise ValueError('different retained hour')
    if known_at is not None and (known_at.utcoffset() is None or received > known_at):
        raise ValueError('original unavailable at assessment')
    rows = source['rows']
    soc = bms_evidence.build_soc_intervals(
        [(instant(at), raw) for at, raw in rows['soc']], start, end,
        epoch_start=instant(source['bank_start']))
    terminal = power_evidence.build_power_intervals(
        [(instant(at), raw) for at, raw in rows['power']], 'battery.dc_power_w',
        start, end, cutover=policy_cutover(source['policy_raw']))
    groups = {name: [] for name in ('at_100', 'below_100', 'unknown_soc')}
    seconds = dict.fromkeys(groups, 0.)
    pos = 0
    for left, right, name in _partition(soc, start, end):
        seconds[name] += (right-left).total_seconds()
        while pos < len(terminal) and terminal[pos].start < right:
            segment = terminal[pos]
            a, b = max(left, segment.start), min(right, segment.end)
            if a < b:
                groups[name].append(power_intervals.PowerInterval(a, b, segment.watts))
            if segment.end > right:
                break
            pos += 1
    parts = {key: _account(group, seconds[key], start, end) for key, group in groups.items()}
    total = _account(terminal, (end-start).total_seconds(), start, end)
    for field, value in total.items():
        if not isclose(fsum(part[field] or 0 for part in parts.values()), value or 0,
                       rel_tol=1e-10, abs_tol=1e-7):
            raise ValueError('partition differs from original terminal accounting')
    runtime = {Path(path).name: sha256(Path(path).read_bytes()).hexdigest() for path in (
        __file__, energy_history.__file__, bms_evidence.__file__, power_evidence.__file__,
        power_intervals.__file__)}
    report = dict(schema='earthship-terminal-saturation/v1', source_sha256=source['source_sha256'],
                  source_runtime_manifest=runtime, available_at=source['received_at'],
                  start=source['start'], end=source['end'], bank_start=source['bank_start'],
                  interval_semantics='qualified_held_power_at_persisted_soc',
                  completion='unknown', automatic_actuation=False, capacity_qualified=False,
                  recoverable_storage_kwh=None, total=total, **parts)
    return dict(report, report_id=identity(report))


def replay(root, start, hours, *, known_at):
    """Emit missing hours explicitly. Never carry a reading beyond its evidence."""
    if (type(hours) is not int or not 1 <= hours <= 168 or start.utcoffset() != timedelta()
            or start.minute or start.second or start.microsecond or known_at.utcoffset() is None
            or start + timedelta(hours=hours) > known_at):
        raise ValueError('expected one to 168 whole UTC hours')
    limit = 16 * 1024**2
    for i in range(hours):
        at = start + timedelta(hours=i)
        path = root / at.strftime('%Y%m%dT%H.energy.json.gz')
        if not path.exists():
            yield dict(start=at.isoformat(), status='missing_original')
            continue
        if path.is_symlink() or not path.is_file() or path.stat().st_size > limit:
            raise ValueError('bounded original required')
        with gzip.open(path, 'rb') as stream:
            raw = stream.read(limit + 1)
        if len(raw) > limit:
            raise ValueError('original too large')
        yield reconcile_hour(json.loads(raw), expected_start=at, known_at=known_at)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('start', type=instant)
    parser.add_argument('hours', type=int)
    parser.add_argument('--known-at', type=instant, required=True)
    args = parser.parse_args()
    for row in replay(args.root, args.start, args.hours, known_at=args.known_at):
        print(json.dumps(row, allow_nan=False, sort_keys=True), flush=True)
