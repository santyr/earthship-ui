"""Offline sensitivity check for previously matched full-charge pairs."""

from datetime import time, timedelta
from math import fsum
from zoneinfo import ZoneInfo

from dense_minima import compare, summarize
from multiday_minima import percent
from review_multiday_scores import stamp


HOUR = timedelta(hours=1)
DENVER = ZoneInfo('America/Denver')


def _bin(segments, minute):
    left = minute * 60
    spans = [(min(end, left + 300) - max(start, left), soc)
             for start, end, soc, _ in segments if end > left and start < left + 300]
    return fsum(s for s, _ in spans), fsum(s for s, v in spans if v < 100)


def followup(issue, day, hours):
    """Join one verified matched_full_charge day to its 18:00:15 nominal issue.

    Supply consecutive persisted hours from the first matched hour through
    the 24-hour endpoint hour. Preserve all pairs and measured gaps.
    """
    origin = stamp(issue['origin'])
    local = origin.astimezone(DENVER)
    if local.time() != time(18, 0, 15) or local.date().isoformat() != day['date']:
        raise ValueError('wrong local issue')
    if not 1 <= len(day['pairs']) <= 72 or day['n'] != len(day['pairs']):
        raise ValueError('expected a nonempty matched day')
    used = set()
    for pair in day['pairs']:
        if len(pair) != 2 or stamp(pair[0]) >= stamp(pair[1]):
            raise ValueError('expected absorption before float')
        for at in map(stamp, pair):
            if (at in used or at + timedelta(minutes=5) > origin
                    or at.astimezone(DENVER).date() != local.date()
                    or at.minute % 5 or at.second or at.microsecond):
                raise ValueError('distinct same-day five-minute bins required')
            used.add(at)

    first = min(used).replace(minute=0)
    start = origin.replace(second=0)
    if len(hours) != (start - first) // HOUR + 25:
        raise ValueError('incomplete hour sequence')
    timeline, raw = {}, {}
    identity = None
    for i, h in enumerate(hours):
        t = stamp(h['at'])
        sample = summarize(h)
        if (t != first + i * HOUR or sample is None or sample[0][2] != issue['stream']
                or (identity is not None and identity != sample[0])):
            raise ValueError('missing observation or changed battery source')
        identity = sample[0]
        timeline[t], raw[t] = sample, h['segments']

    morning = issue['scores'].get('12', {})
    low = compare(issue, timeline, 24)
    if (not low or morning.get('soc') != 'scored' or timeline[start][1] != issue['initial']
            or timeline[start + 12 * HOUR][1] != percent(morning['actual'])):
        raise ValueError('original scores or measured endpoints do not match')
    pairs = []
    for pair in day['pairs']:
        spans = [_bin(raw[t.replace(minute=0)], t.minute) for t in map(stamp, pair)]
        pairs.append(dict(starts=pair, covered_seconds=[s for s, _ in spans],
                          below_full_seconds=[d for _, d in spans],
                          supported=all(s >= 285 and d == 0 for s, d in spans)))
    return dict(date=day['date'], pairs=pairs, observed_min=low['low'],
                low_error=low['error'], missing_seconds=low['missing_seconds'],
                morning_error=percent(morning['forecast']) - morning['actual'])
