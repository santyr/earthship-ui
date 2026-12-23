"""Offline summary of observed battery DC energy by retrospective charger phase."""
from collections import defaultdict
from datetime import timedelta
from math import fsum, isfinite
from statistics import median

from household.charge_learning import phase_bracket
from household.state_fields import clock


def _number(x):
    return type(x) in (int, float) and isfinite(x)


def review(rows, events, through):
    """Group disjoint, coverage-checked five-minute records from one bank.

    Caller verifies original meter identities and binds light at the midpoint.
    A later charger event can close a historical bracket only through the
    assessment time. Keep boundary crossings and uncovered phases distinct.
    """
    if not 0 < len(rows) <= 288 or len(events) > 4096:
        raise ValueError('bounded daily input required')
    cutoff = clock(through)
    groups = defaultdict(list)
    last = None
    for r in rows:
        start = clock(r['start'])
        end = start + timedelta(minutes=5)
        if end > cutoff or (last is not None and start < last):
            raise ValueError('completed ordered intervals required')
        last = end
        samples = r['soc']
        if len(samples) != 3 or not all(_number(x) and 0 <= x <= 100 for x in samples):
            raise ValueError('three reported charge samples required')
        seconds, charge, discharge = (r[k] for k in ('battery_seconds', 'charge_kwh', 'discharge_kwh'))
        if (not all(_number(x) for x in (seconds, charge, discharge)) or
                not 285 <= seconds <= 300 or min(charge, discharge) < 0):
            raise ValueError('qualified battery coverage and energy required')
        light = r['light']
        if light is not None and not (_number(light) and 0 <= light <= 1600):
            raise ValueError('invalid light proxy')
        bracket = phase_bracket(events, r['start'], through=through)
        phase = 'unknown' if not bracket else (
            'transition' if clock(bracket['right']) < end else bracket['phase'])
        if min(samples) == 100:
            band = 'reported_full'
        elif min(samples) > 90:
            band = 'above_90'
        elif max(samples) <= 90:
            band = 'through_90'
        else:
            band = 'crossing_90'
        groups[band, phase].append((seconds, charge, discharge, light))

    result = []
    for (band, phase), records in sorted(groups.items()):
        watts = [(q-d)*3600000/s for s, q, d, _ in records]
        lights = [x for _, _, _, x in records if x is not None]
        result.append(dict(band=band, phase=phase, intervals=len(records),
                           covered_seconds=fsum(x[0] for x in records),
                           charge_kwh=fsum(x[1] for x in records),
                           discharge_kwh=fsum(x[2] for x in records),
                           median_net_w=median(watts), peak_interval_net_w=max(watts),
                           light_count=len(lights), median_light=median(lights) if lights else None))
    return result
