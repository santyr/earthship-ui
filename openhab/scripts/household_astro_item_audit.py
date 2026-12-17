"""Compare a confirmed forecast with later openHAB Astro persistence exports."""
import argparse
from bisect import bisect_left
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean

from household.codec import loads

FIELDS = {'Sun_Azimuth': 'azimuth_degrees',
          'Sun_Position_Elevation': 'elevation_degrees'}
MAX_OFFSET_SECONDS = 12


def compare(item, raw, targets, confirmed, cutoff):
    field = FIELDS[item]
    data = loads(raw)
    rows = data.get('data')
    if (data.get('name') != item or data.get('unit') != '°'
            or not isinstance(rows, list) or len(rows) > 10000
            or str(len(rows)) != str(data.get('datapoints'))):
        raise ValueError('expected complete bounded Astro degree export')
    times, values = [], []
    low, high = (0, 360) if item == 'Sun_Azimuth' else (-90, 90)
    for row in rows:
        if (not isinstance(row, dict) or type(row.get('time')) is not int
                or type(row.get('state')) not in (str, float, int)):
            raise ValueError('invalid persistence row')
        at = datetime.fromtimestamp(row['time']/1000, timezone.utc)
        angle = float(row['state'])
        if not low <= angle <= high or (times and at <= times[-1]):
            raise ValueError('invalid angle or out-of-order persistence')
        times.append(at)
        values.append(angle)
    matched, missing = [], []
    for at, position in targets:
        i = bisect_left(times, at)
        options = [j for j in (i-1, i) if 0 <= j < len(times)
                   and confirmed < at and confirmed < times[j] <= cutoff
                   and abs((times[j]-at).total_seconds()) <= MAX_OFFSET_SECONDS]
        if not options:
            missing.append(at.isoformat())
            continue
        j = min(options, key=lambda k: abs(times[k]-at))
        issued = position[field]
        error = values[j] - issued
        if field == 'azimuth_degrees':
            error = (error+180) % 360 - 180
        matched.append(dict(target=at.isoformat(), observed=times[j].isoformat(),
                            offset_seconds=(times[j]-at).total_seconds(),
                            issued=issued, item=values[j], item_minus_issued=error))
    errors = [abs(row['item_minus_issued']) for row in matched]
    return dict(source=sha256(raw).hexdigest(), matched=len(matched), missing=missing,
                mae=mean(errors) if errors else None, maximum=max(errors, default=None),
                max_offset=max((abs(r['offset_seconds']) for r in matched), default=None),
                rows=matched)


def audit(store, state_id, exports, steps, guard):
    from household.forecast_originals import _read_preparation_blob
    from household.state_confirmation import read_confirmed_state
    from household_observation import _private_file
    from astro_geometry_series import replay_series
    from native_thermal_forecast import _canonical

    if not 1 <= steps <= 288:
        raise ValueError('select one to 288 five-minute endpoints')
    cutoff = datetime.now(timezone.utc)
    marker, state = read_confirmed_state(store, state_id, guard=guard)
    confirmed = datetime.fromisoformat(marker['confirmed_at'])
    capture = _read_preparation_blob(store, state['forecast']['selection_id'])['thermal']['capture']
    start = datetime.fromisoformat(capture['issued_at'])
    if start + timedelta(minutes=steps*5, seconds=MAX_OFFSET_SECONDS) > cutoff:
        raise ValueError('window has not matured')
    packet = capture['geometry']
    guard()
    geometry = replay_series(_canonical(packet), request=packet['request'],
                             expected_series_sha256=capture['geometry_series_sha256'],
                             expected_native_runtime=packet['native_runtime'])
    angles = {datetime.fromisoformat(row['at']): row
              for cache in geometry.to_dict()['caches'] for row in cache['positions']}
    grid = [start+timedelta(minutes=5*i) for i in range(1, steps+1)]
    if any(at not in angles for at in grid):
        raise ValueError('incomplete issued geometry')
    result = dict(schema='earthship-astro-item-audit/v1', issued=start.isoformat(),
                  confirmed=confirmed.isoformat(), state=state_id, series=geometry.sha256,
                  cutoff=cutoff.isoformat(), steps=steps, tolerance_seconds=MAX_OFFSET_SECONDS)
    for item in FIELDS:
        guard()
        raw, _ = _private_file(exports/(item+'.json'), 1048576)
        result[item] = compare(item, raw, [(at, angles[at]) for at in grid], confirmed, cutoff)
    guard()
    return result


if __name__ == '__main__':
    from household_cycle_pressure import PublicationHeadroom
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('store', type=Path)
    parser.add_argument('state_id')
    parser.add_argument('exports', type=Path)
    parser.add_argument('--steps', type=int, required=True)
    args = parser.parse_args()
    print(json.dumps(audit(**vars(args), guard=PublicationHeadroom().check), allow_nan=False))
