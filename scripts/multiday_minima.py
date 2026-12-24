"""Offline hourly battery minima for verified prospective multiday receipts."""
from collections import defaultdict
from datetime import timedelta
from math import isfinite
from statistics import mean

from review_multiday_scores import LEADS, stamp


def percent(x):
    if type(x) not in (int, float) or not isfinite(x) or not 0 <= x <= 100:
        raise ValueError('invalid charge percentage')
    return x


def audit(rows, at):
    """Require verified endpoint packets and physical bank, capacity and SoC epoch digests."""
    if not 1 <= len(rows) <= 4096 or at.utcoffset() != timedelta(0):
        raise ValueError('bounded schedule and UTC cutoff required')
    observed = defaultdict(dict)
    issues = {}
    for row in rows:
        origin = stamp(row['origin'])
        epoch = row['epoch']
        if origin in issues or origin > at or (epoch is not None and (not isinstance(epoch, str) or not epoch)):
            raise ValueError('missing epoch, duplicate issue or future origin')
        issues[origin] = row
        low = percent(row['initial'])
        for hours in LEADS:
            value = percent(row['lows'][str(hours)])
            if value > low:
                raise ValueError('minimum increased over a longer window')
            low = value
        for lead, point in row['scores'].items():
            if lead not in ('1', '6', '12', '24', '48', '72'):
                raise ValueError('unexpected lead')
            if point.get('soc') != 'scored':
                continue
            if epoch is None:
                raise ValueError('missing epoch for scored measurement')
            t = origin + timedelta(hours=int(lead))
            if not t <= stamp(row['assessed']) <= at:
                raise ValueError('invalid outcome time')
            actual = percent(point['actual'])
            if observed[t].setdefault(epoch, actual) != actual:
                raise ValueError('conflicting same-epoch endpoint')
    results = {}
    for hours in LEADS:
        complete = []
        mature = missing_endpoint = 0
        for origin, row in sorted(issues.items()):
            end = origin + timedelta(hours=hours)
            if end > at:
                continue
            mature += 1
            if row['scores'].get(str(hours), {}).get('soc') != 'scored':
                missing_endpoint += 1
                continue
            values = []
            for step in range(1, hours + 1):
                sample = observed.get(origin + timedelta(hours=step), {})
                if len(sample) != 1 or row['epoch'] not in sample:
                    break
                values.append(sample[row['epoch']])
            if len(values) == hours:
                initial = row['initial']
                complete.append((min(initial, *values), row['lows'][str(hours)], initial, values[-1]))
        results[hours] = dict(
            mature=mature, missing_endpoint=missing_endpoint, complete=len(complete),
            incomplete_grid=mature - missing_endpoint - len(complete),
            observed_min=min((x for x, *_ in complete), default=None),
            mae=mean(abs(x-y) for x, y, _, _ in complete) if complete else None,
            bias=mean(y-x for x, y, _, _ in complete) if complete else None,
            hold_mae=mean(i-x for x, _, i, _ in complete) if complete else None,
            final_above_low=sum(last > x for x, _, _, last in complete),
            hidden_plan_ahead=sum(x <= 40 < last for x, _, _, last in complete),
            hidden_conserve=sum(x < 30 <= last for x, _, _, last in complete))
    return results
