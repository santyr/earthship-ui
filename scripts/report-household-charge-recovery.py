#!/usr/bin/env python3
"""Replay a bounded terminal-power and SoC capture, including an unfinished recovery."""
import argparse
import gzip
from datetime import datetime, timedelta
from hashlib import sha256
from io import BytesIO
from math import fsum
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'openhab/scripts'))
from household.codec import canonical, identity, loads
from household.state_storage import read_private_file
from earthship_energy.bms_evidence import build_soc_intervals
from earthship_energy.power_evidence import build_power_intervals, parse_power_evidence
from earthship_energy.power_intervals import account_power_intervals
from earthship_energy.series import local_day_bounds

LIMIT = 8 * 1024**2
clock = datetime.fromisoformat


def observations(directory, index, item):
    cursor = clock(index['start'])
    for number, ref in enumerate(index['chunks']):
        if ref['path'] != f'chunk-{number:02d}.json.gz':
            raise ValueError('unexpected capture chunk path')
        compressed = read_private_file(directory / ref['path'], LIMIT + 65536)[0]
        with gzip.GzipFile(fileobj=BytesIO(compressed)) as stream:
            raw = stream.read(LIMIT + 1)
        if len(raw) > LIMIT or sha256(raw).hexdigest() != ref['sha256']:
            raise ValueError('capture chunk differs')
        chunk = loads(raw)
        left, right = clock(chunk['start']), clock(chunk['end'])
        if left != cursor or right - left != timedelta(minutes=30):
            raise ValueError('discontinuous capture chunks')
        cursor = right
        rows = chunk['observations'][item]
        if len(rows) != ref['rows'][item] or len(rows) > 4096:
            raise ValueError('capture count differs')
        for row in rows:
            at = clock(row['persisted_at'])
            if at >= right:
                raise ValueError('receipt outside original capture')
            if number == 0 or at >= left:
                yield at, row['raw']
    if cursor != clock(index['end']):
        raise ValueError('capture ended early')


def coverage_gaps(soc, left, right):
    def gaps():
        cursor = left
        for sample in soc:
            if sample.end <= left:
                continue
            if sample.start >= right:
                break
            if sample.start > cursor:
                yield cursor, sample.start
            cursor = max(cursor, min(sample.end, right))
        if cursor < right:
            yield cursor, right

    count = 0
    longest = None
    for start, end in gaps():
        count += 1
        if longest is None or end - start > longest[1] - longest[0]:
            longest = start, end
    return dict(count=count, longest=None if longest is None else dict(
        start=longest[0].isoformat(), end=longest[1].isoformat(),
        seconds=(longest[1] - longest[0]).total_seconds()))


def summarize(soc, power, end, *, include_soc_evidence=False):
    evidence = {'return_observation': None} if include_soc_evidence else {}
    if not soc:
        return dict(**evidence, status='no_supported_soc', segments=[])
    # Use the largest observed drop. A capture can start at a lower SoC
    # before a later charge and discharge. Equal drops keep the first trough.
    peak = soc[0]
    previous = low = None
    largest_drop = 0
    for sample in soc:
        drop = peak.soc - sample.soc
        if drop > largest_drop:
            previous, low, largest_drop = peak, sample, drop
        if sample.soc >= peak.soc:
            peak = sample
    if low is None:
        return dict(**evidence, status='no_observed_decline', segments=[])
    recovered = next((s for s in soc if s.start > low.start and s.soc >= previous.soc), None)

    def segment(left, right, initial, final):
        energy = account_power_intervals(power, window_start=left, window_end=right)
        supported = fsum((min(s.end, right) - max(s.start, left)).total_seconds()
                         for s in soc if s.end > left and s.start < right)
        coverage = {}
        if include_soc_evidence:
            coverage['soc_gaps'] = coverage_gaps(soc, left, right)
        return dict(**coverage, start=left.isoformat(), end=right.isoformat(), initial_soc=initial, final_soc=final,
                    bms_covered_seconds=supported, bms_missing_seconds=energy.window_seconds-supported,
                    terminal_covered_seconds=energy.covered_seconds, terminal_missing_seconds=energy.missing_seconds,
                    terminal_charge_kwh=energy.positive_kwh if energy.covered_seconds else None,
                    terminal_discharge_kwh=energy.negative_kwh if energy.covered_seconds else None)

    right = recovered.start if recovered else end
    final = soc[-1].soc if soc[-1].end == end else None
    if recovered is not None:
        final = recovered.soc
    if include_soc_evidence and recovered is not None:
        evidence['return_observation'] = dict(
            soc=recovered.soc, observed_at=recovered.record.observed_at.isoformat(),
            scale_observed_at=recovered.record.scale_observed_at.isoformat(),
            recorded_at=recovered.record.recorded_at.isoformat(), persisted_at=recovered.persisted_at.isoformat())
    return dict(**evidence, status='observed_return_to_prior_soc' if recovered else 'return_not_observed_by_cutoff',
                minimum_soc=low.soc, minimum_first_observed_at=low.start.isoformat(),
                segments=[segment(previous.start, low.start, previous.soc, low.soc),
                          segment(low.start, right, low.soc, final)])


def replay(directory, pin, *, include_soc_evidence=False):
    raw = read_private_file(directory / 'index.json', 262144)[0]
    if sha256(raw).hexdigest() != pin:
        raise ValueError('fixed original capture index required')
    index = loads(raw)
    start, end = clock(index['start']), clock(index['end'])
    if not 1 <= len(index['chunks']) <= 96 or not start < end <= clock(index['knownAt']):
        raise ValueError('bounded completed capture required')
    zone = ZoneInfo(index['bankPolicy']['timezone'])
    bank, = [b for b in index['bankPolicy']['epochs'] if b['current_analytics']
             and b['start_local_date'] <= start.astimezone(zone).date().isoformat()
             and (b['end_local_date_exclusive'] or '9999') > (end-timedelta(microseconds=1)).astimezone(zone).date().isoformat()]
    bank_start = local_day_bounds(clock(bank['start_local_date']).date(), zone.key)[0]
    soc = build_soc_intervals(observations(directory, index, 'BMS_SOC_Evidence_JSON'), start, end, epoch_start=bank_start)
    soc_epochs = {s.record.stream_epoch for s in soc}
    power_epochs = set()

    def terminal_rows():
        for at, raw_value in observations(directory, index, 'Power_Evidence_JSON'):
            receipt = parse_power_evidence(raw_value, at)
            if receipt is not None:
                power_epochs.add(receipt.stream_epoch)
            yield at, raw_value

    power = build_power_intervals(terminal_rows(), 'battery.dc_power_w', start, end, cutover=clock(index['cutover']))
    if len(soc_epochs) > 1 or len(power_epochs) > 1:
        raise ValueError('charge episode crosses stream epochs')
    result = dict(schema='earthship-observed-charge-recovery/v2' if include_soc_evidence else 'earthship-observed-charge-recovery/v1', index_sha256=pin, bank_epoch=bank['id'],
                  soc_epochs=sorted(soc_epochs), power_epochs=sorted(power_epochs), start=index['start'], end=index['end'],
                  known_at=index['knownAt'], physical_completion='unknown', recoverable_capacity_kwh=None,
                  **summarize(soc, power, end, include_soc_evidence=include_soc_evidence))
    return dict(**result, diagnostic_id=identity(result))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, required=True)
    parser.add_argument('--index-sha256', required=True)
    parser.add_argument('--soc-evidence', action='store_true',
                        help='Emit v2 with SoC coverage gaps and original return receipt clocks.')
    args = parser.parse_args()
    print(canonical(replay(args.directory.resolve(), args.index_sha256, include_soc_evidence=args.soc_evidence)).decode())
