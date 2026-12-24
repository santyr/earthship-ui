"""Assess dependence on hourly issue spacing without inferring storm identities."""
from datetime import timedelta, timezone
from math import isfinite
from statistics import mean

from multiday_minima import percent
from review_multiday_scores import LEADS, spaced_origins


def _metrics(selected):
    matched = [p for p in selected if p is not None]
    return dict(selected=len(selected), matched=len(matched),
                low=min((p['low'] for p in matched), default=None),
                bias=mean(p['error'] for p in matched) if matched else None,
                mae=mean(abs(p['error']) for p in matched) if matched else None,
                hold_mae=mean(abs(p['hold_error']) for p in matched) if matched else None,
                overpredicted=sum(p['error'] > 0 for p in matched),
                fully_covered=sum(p['missing_seconds'] == 0 for p in matched))


def _utc(value):
    if value.utcoffset() is None:
        raise ValueError('offset required')
    return value.astimezone(timezone.utc)


def review(rows, lead, assessed):
    """Pass every scheduled origin, including unsupported pairs as None.

    The ordered sample mirrors review_multiday_scores. Each separate phase
    uses elapsed hours since the first issue, never a count of surviving rows.
    The extra hour keeps the inclusive terminal reading out of the next window.
    """
    if type(lead) is not int or lead not in LEADS or not 1 <= len(rows) <= 4096:
        raise ValueError('expected a bounded receipt schedule and supported lead')
    cutoff = _utc(assessed)
    first = _utc(rows[0][0])
    previous = None
    chosen = set(spaced_origins((_utc(t) for t, _ in rows), lead, cutoff))
    phases = [[] for _ in range(lead + 1)]
    ordered = []
    for origin, score in rows:
        origin = _utc(origin)
        hours, remainder = divmod(origin-first, timedelta(hours=1))
        if remainder or (previous is not None and origin <= previous):
            raise ValueError('expected unique ordered hourly issues')
        previous = origin
        end = origin + timedelta(hours=lead)
        if end > cutoff:
            continue
        if score is not None:
            percent(score['low'])
            for name in ('error', 'hold_error', 'missing_seconds'):
                value = score[name]
                if type(value) not in (int, float) or not isfinite(value):
                    raise ValueError('invalid measurement')
            if not 0 <= score['missing_seconds'] < lead*3600:
                raise ValueError('invalid gap duration')
        if origin in chosen:
            ordered.append(score)
        phases[hours % len(phases)].append(score)
    return dict(ordered=_metrics(ordered), phases=[_metrics(x) for x in phases])
