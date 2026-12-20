"""Paired controller capture errors on a predeclared series of three-hour mornings.

The caller must bind original issues and verify meter, bank and time continuity
before passing any observations. This module cannot fit, actuate or promote.
"""
from collections import Counter
from datetime import timedelta
from math import isfinite
from statistics import mean


def _bounded(x):
    return type(x) in (float, int) and isfinite(x) and x >= 0


def _errors(row, fraction):
    if not isinstance(row, dict) or set(row) != {'seconds', 'captured', 'rejected', 'potential', 'actual'}:
        raise ValueError('closed meter comparison required')
    if not all(_bounded(x) for x in row.values()) or not 3564 <= row['seconds'] <= 3600:
        raise ValueError('finite energy and 99 percent simultaneous coverage required')
    captured, rejected, potential = row['captured'], row['rejected'], row['potential']
    if abs(captured + rejected - potential) > 1e-8:
        raise ValueError('forecast energy balance differs')
    estimates = (captured, captured + fraction * rejected, potential)
    return tuple(abs(value * (row['seconds']/3600) - row['actual']) for value in estimates)


def _metrics(rows):
    if not rows:
        return None
    return dict(mae_kwh=mean(mean(day) for day in rows),
                hourly_mae_kwh=[mean(hour) for hour in zip(*rows)],
                worst_kwh=max(max(day) for day in rows))


def trial(first, last, days, fraction):
    """Require one result or explicit exclusion per evening, with no substitutions."""
    if not _bounded(fraction) or fraction > 1 or not 0 <= (last-first).days < 366:
        raise ValueError('bounded fraction and comparison period required')
    expected = [first+timedelta(days=i) for i in range((last-first).days+1)]
    if len(days) != len(expected) or set(expected) != set(days):
        raise ValueError('every original evening must be accounted for')
    original, candidate, potential = [], [], []
    excluded = Counter()
    affected = worse = 0
    for day in expected:
        hours = days[day]
        if isinstance(hours, str) and 0 < len(hours) <= 80:
            excluded[hours] += 1
            continue
        if not isinstance(hours, list) or len(hours) != 3:
            raise ValueError('complete three-hour series or explicit exclusion required')
        a, b, c = zip(*(_errors(row, fraction) for row in hours))
        original.append(a)
        candidate.append(b)
        potential.append(c)
        affected += any(row['captured'] + fraction*row['rejected'] != row['captured'] for row in hours)
        worse += mean(b) > mean(a)
    return dict(first=first.isoformat(), last=last.isoformat(), fraction=fraction,
                paired=len(original), excluded=dict(excluded), affected=affected, worse_days=worse,
                original=_metrics(original), candidate=_metrics(candidate), potential=_metrics(potential),
                promotion_allowed=False, automatic_actuation=False)
