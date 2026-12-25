"""Offline, coverage-matched comparison of modeled PV capture and controller output."""
from datetime import timedelta
from math import fsum, isfinite
from zoneinfo import ZoneInfo

from household.state_fields import DIGEST, clock

HOUR = timedelta(hours=1)
DENVER = ZoneInfo('America/Denver')


def _nonnegative(value):
    if type(value) not in (float, int) or not isfinite(value) or value < 0:
        raise ValueError('finite nonnegative measurement required')
    return value


def _hour(hour, capture, start):
    origin = clock(capture['origin'])
    if (not origin <= start < origin + HOUR or len(capture['intervals']) != 2
            or len(hour['bins']) != 12 or len(capture['outputs']) != 12):
        raise ValueError('two native capture steps and a complete clock hour required')
    cursor = origin
    energy = []
    for step in capture['intervals']:
        if clock(step['start']) != cursor or clock(step['end']) != cursor + HOUR:
            raise ValueError('noncontiguous capture intervals')
        cursor += HOUR
        energy.append(_nonnegative(step['value']))

    light, seconds, predicted, observed = [], [], [], []
    eligible = 0
    for i, (row, (kwh, covered)) in enumerate(zip(hour['bins'], capture['outputs'], strict=True)):
        left = start + timedelta(minutes=5*i)
        if clock(row['start']) != left or _nonnegative(covered) > 300:
            raise ValueError('invalid bin timing or coverage')
        observed.append(_nonnegative(kwh))
        seconds.append(covered)
        # Allocate the two native hourly totals uniformly. The switch between
        # steps may fall inside a bin. Scale by the actual meter coverage.
        first = min(300, max(0, (origin + HOUR - left).total_seconds()))
        predicted.append((energy[0]*first + energy[1]*(300-first))/3600 * covered/300)
        if row['solar'] is not None:
            light.append(_nonnegative(row['solar']))
        eligible += row['scope'] == 'reference'
    if min(seconds) < 285:
        return None
    return dict(start=hour['start'], score=hour['score'], product=capture['product'],
                local_day=start.astimezone(DENVER).date().isoformat(),
                local_hour=start.astimezone(DENVER).hour,
                mean_light=fsum(light)/12 if len(light)==12 else None,
                seconds=fsum(seconds), capture_kwh=fsum(predicted),
                controller_kwh=fsum(observed), proxy_eligible_bins=eligible)


def _summary(rows):
    seconds = fsum(x['seconds'] for x in rows)
    errors = [x['capture_kwh'] - x['controller_kwh'] for x in rows]
    return dict(hours=len(rows), days=len({x['local_day'] for x in rows}),
                covered_seconds=seconds,
                proxy_eligible_bins=sum(x['proxy_eligible_bins'] for x in rows),
                capture_kwh=fsum(x['capture_kwh'] for x in rows),
                controller_kwh=fsum(x['controller_kwh'] for x in rows),
                mean_signed_w=fsum(errors)*3600000/seconds if seconds else None,
                mean_absolute_w=fsum(map(abs,errors))*3600000/seconds if seconds else None)


def review(hours, captures):
    """Caller verifies the original selected score, state confirmation and meter bytes.

    Group by observed station light only after pairing. No missing outcome is
    imputed. No estimate here is a measurement of unconstrained array potential.
    """
    if not 1 <= len(hours) <= 31*24 or len(hours) != len(captures):
        raise ValueError('bounded paired hours required')
    previous = cohort = None
    seen, missing, insufficient, rows = set(), [], [], []
    groups = {'all': rows, 'below_100': [], 'at_least_100': [], 'unknown_light': []}
    for hour, capture in zip(hours, captures, strict=True):
        start = clock(hour['start'])
        if (start.minute or start.second or start.microsecond or start != clock(capture['start'])
                or (previous is not None and start <= previous)):
            raise ValueError('ordered paired UTC hours required')
        previous = start
        if hour.get('status') == 'no_selected_score' and capture == hour and 'bins' not in hour:
            missing.append(hour['start'])
            continue
        key = (hour['meter'], hour['policy'], hour['model'], capture['model'])
        if (hour['score'] != capture['score'] or hour['score'] in seen
                or any(not isinstance(v, str) or not DIGEST.fullmatch(v)
                       for v in (*key[:3], hour['score'], capture['product']))
                or not isinstance(key[3], str) or not key[3]
                or (cohort is not None and key != cohort)):
            raise ValueError('distinct scores and a common meter, policy and model required')
        cohort = key
        seen.add(hour['score'])
        result = _hour(hour, capture, start)
        if result is None:
            insufficient.append(hour['start'])
            continue
        rows.append(result)
        light = result['mean_light']
        band = 'unknown_light' if light is None else 'below_100' if light < 100 else 'at_least_100'
        groups[band].append(result)
    return dict(schema='earthship-pv-delivery-review/v1', cohort=cohort,
                distribution='uniform_within_native_step', missing=missing,
                insufficient_coverage=insufficient, rows=rows,
                groups={k: _summary(v) for k,v in groups.items()},
                by_local_hour={str(h): _summary([r for r in rows if r["local_hour"] == h])
                               for h in sorted({r["local_hour"] for r in rows})},
                promotion_allowed=False, automatic_actuation=False)
