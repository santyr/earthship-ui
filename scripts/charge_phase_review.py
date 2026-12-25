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


def stage_returns(codes, labels):
    """Retrospective native Bulk to Float sequences, never battery cycle labels.

    Use the native clock for durations. Require an ordered, non-interleaving
    text witness for each code. A paired change history cannot prove liveness
    between changes or establish that the battery reached its capacity.
    """
    from household.power_snapshot import CHARGER_STAGES

    if len(codes) != len(labels) or len(codes) > 4096:
        raise ValueError('bounded paired event histories required')
    last = None
    for (at, code), (seen, label) in zip(codes, labels, strict=True):
        if at.utcoffset() is None or seen.utcoffset() is None or not _number(code):
            raise ValueError('native code and offset event clocks required')
        if last is not None and min(at, seen) <= last:
            raise ValueError('overlapping transition witnesses')
        last = max(at, seen)
        # Preserve the frozen phase mapper and its source identity.
        expected = 'Absorption Exit Pending' if code == 786 else CHARGER_STAGES.get(code, (None,))[0]
        if expected is None or expected != label:
            raise ValueError('charger transition mapping mismatch')

    result = []
    for i in range(1, len(codes)-1):
        if codes[i-1][1] != 769 or codes[i][1] != 770:
            continue
        pending = codes[i+1][1] == 786
        j = i + 2 if pending else i + 1
        if j >= len(codes) or codes[j][1] != 773:
            continue
        if any(phase_bracket(codes, codes[k][0].isoformat()) is None
               for k in (i-1, i)):
            continue
        exit_at, floated = codes[i+1][0], codes[j][0]
        if floated - codes[i][0] > timedelta(days=1):
            continue
        result.append(dict(bulk_at=codes[i-1][0].isoformat(),
                           absorption_at=codes[i][0].isoformat(),
                           absorption_end=exit_at.isoformat(), float_at=floated.isoformat(),
                           pending_seconds=(floated-exit_at).total_seconds() if pending else None,
                           max_skew_ms=max(abs(codes[k][0]-labels[k][0])/timedelta(milliseconds=1)
                                           for k in range(i-1, j+1))))
    return result


def _pair_day(rows):
    """Match disjoint intervals by irradiance distance, then lag and start."""
    from statistics import mean

    edges = []
    for i, (start, a) in enumerate(rows):
        if a['phase'] != 'absorption':
            continue
        for j in range(i + 1, len(rows)):
            later, b = rows[j]
            delta = abs(a['solar'] - b['solar'])
            if b['phase'] == 'float' and delta <= 25:
                edges.append((delta, later - start, i, j))
    used, pairs = set(), []
    for _, _, i, j in sorted(edges):
        if i not in used and j not in used:
            pairs.append((rows[i][1], rows[j][1]))
            used.update((i, j))

    def means(key):
        return [mean(p[i][key] for p in pairs) for i in (0, 1)] if pairs else None

    return dict(n=len(pairs), battery=means('battery_w'), light=means('solar'),
                pairs=[[a['start'], b['start']] for a, b in pairs])


def matched_full_charge(hours, *, through):
    """Describe terminal power at 100% within Denver days, never array potential.

    Caller verifies retained scores, brackets the entire bin with charger events
    and binds the station proxy at its midpoint. battery_w is null below 285 s
    battery coverage. covered is controller input coverage in seconds.
    """
    from zoneinfo import ZoneInfo
    from household.state_fields import DIGEST

    if not 0 < len(hours) <= 24 * 31:
        raise ValueError('bounded hourly observations required')
    cutoff = clock(through)
    zone = ZoneInfo('America/Denver')
    days, scores = {}, set()
    previous = cohort = None
    for h in hours:
        start = clock(h['start'])
        end = start + timedelta(hours=1)
        if (start.minute or start.second or start.microsecond or end > cutoff
                or (previous is not None and start < previous) or len(h['bins']) != 12):
            raise ValueError('complete ordered hours required')
        previous = end
        identity = (h['meter'], h['policy'], h['model'])
        if (any(not isinstance(v, str) or not DIGEST.fullmatch(v) for v in (*identity, h['score']))
                or h['score'] in scores or (cohort is not None and identity != cohort)):
            raise ValueError('distinct scores from one cohort required')
        cohort = identity
        scores.add(h['score'])
        day = days.setdefault(start.astimezone(zone).date().isoformat(), [])
        for i, b in enumerate(h['bins']):
            at = clock(b['start'])
            soc, light, power, coverage = (b[k] for k in ('soc', 'solar', 'battery_w', 'covered'))
            if (at != start + timedelta(minutes=i * 5)
                    or not _number(coverage) or not 0 <= coverage <= 300
                    or (light is not None and not (_number(light) and 0 <= light <= 1600))
                    or (power is not None and not _number(power))
                    or (soc is not None and (not isinstance(soc, list) or len(soc) != 3
                        or not all(_number(v) and 0 <= v <= 100 for v in soc)))):
                raise ValueError('invalid five-minute observation')
            if (soc == [100]*3 and coverage >= 285 and power is not None
                    and light is not None and light >= 100 and b['phase'] in ('absorption', 'float')):
                day.append((at, b))
    return dict(schema='earthship-reported-full-pairs/v1', through=through,
                meter=cohort[0], policy=cohort[1], model=cohort[2], hours=len(hours),
                score_ids=[h["score"] for h in hours],
                days=[dict(date=d, **_pair_day(rows)) for d, rows in days.items()],
                automatic_actuation=False, promotion_allowed=False)
