"""Verify offline air, wall and weather history in the selected learner runtime.

A receipt may support a target under its receiver policy without establishing
the sensor's physical clock. The five-minute table is a sample grid, never five
minutes of continuous valid coverage. Print only into private evidence.
"""
import argparse
from datetime import timedelta
import json
import os
from pathlib import Path
from statistics import median
import time

STEP = timedelta(minutes=5)
ROLES = ('air', 'mass', 'outdoor')


def check(ok, explanation):
    if not ok:
        raise ValueError(explanation)


def gap_summary(mask):
    longest = current = total = 0
    for bit in mask:
        if type(bit) is not bool:
            raise ValueError('explicit point coverage required')
        total += bit
        current = 0 if bit else current + 1
        longest = max(longest, current)
    return dict(covered=total, eligible=len(mask), longest_consecutive_missing=longest)


def read(path, size):
    with path.open('rb') as stream:
        body = stream.read(size + 1)
    check(0 < len(body) <= size, 'bounded input required')
    return body


def original(folder, expected):
    from native_hallway_training import _hash, SCHEMA, MAX_PARTS, MAX_SPAN, _utc
    from household.state_fields import DIGEST
    check(DIGEST.fullmatch(expected), 'expected the original training dataset digest')
    value = json.loads(read(folder / (expected + '.hallway-history-v1.json'), 4 << 20))
    check(value['schema'] == SCHEMA and _hash(value) == expected and
          _hash(value['grid']) == value['grid_sha256'] and 1 <= len(value['sources']) <= MAX_PARTS,
          'wrong thermal training selection')
    duration = _utc(value['sources'][-1]['end']) - _utc(value['sources'][0]['start'])
    check(timedelta(0) < duration <= MAX_SPAN and len(value['grid']) * STEP == duration,
          'uncovered or duplicate 5-minute grid')
    return value


def verify(folder, expected, *, guard):
    from native_hallway_training import collect, _hash
    table = original(folder, expected)
    parts = [(Path(src['snapshot']), Path(src['geometry'])) for src in table['sources']]
    verified, windows = collect(parts, assessed_at=table['assessed_at'], guard=guard)
    check(_hash(verified) == expected and table == verified, 'thermal owner did not reproduce its original dataset')
    observed = {}
    for role, index in zip((*ROLES, 'daylight_radiation'), range(1, 5), strict=True):
        mask = [r[index] is not None for r in table['grid'] if index != 4 or r[5]]
        observed[role] = gap_summary(mask)
    return dict(dataset=expected, grid=table['grid_sha256'], blocks=len(parts), windows=len(windows),
                start=table['sources'][0]['start'], end=table['sources'][-1]['end'],
                assessed_at=table['assessed_at'], usable=observed, calibration=False)


def channel_failures(snapshot):
    """Apply existing range, jump and nonfinite exclusions to their own role.

    Read only the original observed buckets for values. No held or interpolated
    observations can enter a training example through this diagnostic.
    """
    from thermal_model import dataset
    from thermal_model.graduation_policy import _utc
    roles = (*ROLES, 'radiation')
    raw = {k: tuple((_utc(t), v) for t, v in snapshot['series_by_role'][k]) for k in roles}
    buckets, bad, _, _, seen, _ = dataset._bucket_series(raw, _utc(snapshot['start']), _utc(snapshot['end']))
    failed = {}
    for k in roles:
        temperatures = () if k == 'radiation' else (k,)
        failed[k] = (bad[k] | dataset._range_failures(buckets, temperatures, include_radiation=not temperatures)
                     | dataset._jump_failures(seen, temperatures))
    return seen, failed


def separate_point(t, point, seen, failures):
    """Verify the joint refusal before separating it. Unsupported readings stay absent."""
    roles = (*ROLES, 'radiation')
    raw = [seen[k].get(t) for k in roles]
    if not point[5]:
        raw[-1] = 0.
    refused = [k for k in roles if t in failures[k]]
    check(point[1:5] == ([None]*4 if refused else raw), 'joint exclusion differs')
    values = [None if k in refused else v for k, v in zip(roles, raw, strict=True)]
    if not point[5]:
        # This is an astronomical zero in the original model, not a sensor reading.
        values[-1] = 0.
    return values, refused


def extract(table, indices, *, guard, separate=False):
    from astro_geometry_series import replay_series
    from native_thermal_artifact import _read, LIMITS
    from native_hallway_training import _utc, _hash
    from thermal_model.training_inputs import read_training_inputs_v2
    from thermal_model.temperature_history import _validate_sensor_receipt
    from household.codec import identity

    grid = table['grid']
    first = _utc(grid[0][0])
    for i in indices:
        guard()
        ref = table['sources'][i]
        raw, packet = _read(Path(ref['geometry']), LIMITS['geometry'])
        series = replay_series(raw, request=packet['request'], expected_series_sha256=ref['geometry_series_sha256'],
                               expected_native_runtime=packet['native_runtime'])
        position = {p['at']: p for cache in packet['caches'] for p in cache['positions']}
        meta = series.descriptor()
        guard()
        snapshot = read_training_inputs_v2(Path(ref['snapshot']), maximum_bytes=LIMITS['snapshot'])
        known = max(_utc(snapshot['captured_at']), _utc(meta['available_at']))
        check(snapshot['snapshot_sha256'] == ref['snapshot_sha256'] and
              _utc(ref['end']) <= known <= _utc(table['assessed_at']), 'detached sensor snapshot')
        # Drop the overlapping *prefix* of each later source. Never look for
        # a better reading in a file captured after the first one.
        start = _utc(table['sources'][i - 1]['end']) if i else first
        check(_utc(ref['start']) <= start < _utc(ref['end']), 'gap or unsupported overlap')
        native = {k: dict(snapshot['temperature_grids'][k]) for k in ROLES}
        rows, ages, latency = [], {k: [] for k in ROLES}, {k: [] for k in ROLES}
        if separate:
            seen, failures = channel_failures(snapshot)
            exclusions = []
        streams = {k: set() for k in ROLES}
        for j in range((start - first) // STEP, (_utc(ref['end']) - first) // STEP):
            if j % 48 == 0:
                guard()
            at, air, mass, outdoor, light, lit = grid[j]
            t = _utc(at)
            check(first + j * STEP == t and (series.elevation_sin(t) > 0) == lit, 'original daylight grid differs')
            for key, temp in zip(ROLES, (air, mass, outdoor), strict=True):
                r = native[key][at]
                if r is None:
                    check(temp is None, 'missing receiver receipt')
                    continue
                _validate_sensor_receipt(r, t, sensor_epoch=table['sensor_epochs'][key])
                check(temp is None or abs(temp - r['temperatureF']) < 1e-8, 'unmatched temperature point')
                ages[key].append((t - _utc(r['receivedAt'])).total_seconds())
                latency[key].append((_utc(r['storedAt']) - _utc(r['receivedAt'])).total_seconds())
                streams[key].add(r['streamEpoch'])
            if separate:
                values, refused = separate_point(t, grid[j], seen, failures)
                if refused:
                    for k, v in zip(ROLES, values):
                        r = native[k][at]
                        check(v is None or (r is not None and abs(v - r['temperatureF']) < 1e-8),
                              'detached channel')
                    exclusions.append([at, values, refused])
            p = position[at]
            rows.append([at, air, mass, outdoor, light, p['elevation_degrees'], p['azimuth_degrees']])
        check(len(rows) * STEP == _utc(ref['end']) - start, 'partial original sensor block')
        coverage = {k: dict(receipts=len(a), median_age_s=median(a) if a else None,
                            greatest_age_s=max(a, default=None), slowest_store_s=max(latency[k], default=None),
                            receiver_epochs=len(streams[k])) for k, a in ages.items()}
        channels = {} if not separate else dict(
            channels=dict(schema='earthship-channel-evidence/v1', exclusions=exclusions, digest=_hash(exclusions)))
        yield dict(**channels, schema='earthship-private-thermal-grid/v1', dataset=_hash(table), part=i,
                   snapshot=ref['snapshot_sha256'], geometry=series.sha256, site=identity(meta['site']),
                   start=start.isoformat(), end=ref['end'], available_at=known.isoformat(),
                   epochs=table['sensor_epochs'], coverage=coverage, action_records=len(snapshot["events"]),
                   columns='target,air_f,mass_f,outdoor_f,station_proxy_w_m2,elevation_deg,azimuth_deg',
                   grid=rows, grid_digest=_hash(rows), continuous_coverage=None, automatic_actuation=False)


def main():
    from household_cycle import CycleGuard
    from household_cycle_pressure import PublicationHeadroom
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('digest')
    p.add_argument('--separate-channels', action='store_true')
    p.add_argument('--parts', type=int, nargs='+')
    args = p.parse_args()
    check(os.statvfs(args.folder).f_flag & os.ST_RDONLY, 'read-only storage required')
    guard = CycleGuard(PublicationHeadroom().check, deadline=time.monotonic() + 32)
    guard()
    if args.parts:
        table = original(args.folder, args.digest)
        check(0 <= min(args.parts) <= max(args.parts) < len(table['sources']) and
              sorted(set(args.parts)) == args.parts, 'explicit original segments required')
        for segment in extract(table, args.parts, guard=guard, separate=args.separate_channels):
            guard()
            print(json.dumps(segment, allow_nan=False, separators=(',', ':')))
    else:
        print(json.dumps(verify(args.folder, args.digest, guard=guard), allow_nan=False))
    guard()


if __name__ == '__main__':
    main()
