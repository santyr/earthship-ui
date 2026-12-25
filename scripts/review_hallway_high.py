"""Offline review of verified morning issues and receipt-qualified hallway grids."""

from datetime import datetime, time, timedelta
from math import isfinite
from zoneinfo import ZoneInfo


LOCAL = ZoneInfo('America/Denver')


def local(stamp):
    t = datetime.fromisoformat(stamp)
    if t.utcoffset() is None:
        raise ValueError('timestamp requires offset')
    return t.astimezone(LOCAL)


def compare(record):
    """Accept one preverified extract. Only a complete grid yields error_f."""
    if any(record.get(k) is not True for k in ('sensor_matches', 'epoch_matches')):
        return {'excluded': 'identity'}
    issue = local(record['issue'])
    confirmed = local(record['confirmed'])
    if issue.time() != time(6, 0, 15) or not issue <= confirmed < issue + timedelta(minutes=15):
        raise ValueError('morning confirmation')
    start = issue.replace(hour=8, second=0)
    grid = {start + timedelta(minutes=5*i) for i in range(109)}
    forecast = [(local(p['end']), p['value']) for p in record['points']]
    forecast = [(t, v) for t, v in forecast if start <= t <= start + timedelta(hours=9)]
    if [t for t, _ in forecast] != [issue + timedelta(hours=i) for i in range(2, 11)]:
        raise ValueError('forecast endpoints')
    samples = [(local(t), v) for t, v in record['measurements']]
    if len(dict(samples)) != len(samples) or not grid.issuperset(dict(samples)):
        raise ValueError('duplicate or off-grid observation')
    if any(type(v) not in (int, float) or not isfinite(v) for _, v in samples + forecast):
        raise ValueError('invalid temperature')
    if not samples:
        return {'coverage': 0}
    peak = max(v for _, v in forecast)
    retained = max(v for _, v in samples)
    first = min(t for t, v in samples if v == retained)
    result = dict(coverage=len(samples), forecast_f=peak, retained_max_f=retained,
                  first_max_local=first.isoformat())
    key = 'error_f' if len(samples) == len(grid) else 'error_upper_bound_f'
    result[key] = peak - retained
    return result
