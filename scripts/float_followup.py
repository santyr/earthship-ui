"""Observed BMS trajectory from a recorded Float transition to next local 08:00."""
from datetime import datetime, time, timedelta, timezone
from math import fsum
from zoneinfo import ZoneInfo

from battery_sampling import audit
from review_multiday_scores import stamp

SITE = ZoneInfo('America/Denver')
HOUR = timedelta(hours=1)


def follow(at, hours):
    """Accept qualified, persistence-ordered hourly segments including the end hour.

    The minimum includes the terminal point. Coverage uses elapsed half-open
    time. A gap cannot turn into a zero or extend the previous record.
    """
    if at.utcoffset() is None or not 1 <= len(hours) <= 34:
        raise ValueError('aware event and bounded hour series required')
    start = at.astimezone(timezone.utc)
    day = start.astimezone(SITE).date() + timedelta(days=1)
    end = datetime.combine(day, time(8), SITE).astimezone(timezone.utc)
    result = dict(event=start.isoformat(), target=end.isoformat(),
                  elapsed_seconds=(end-start).total_seconds(), start=None, end=None,
                  low=None, missing_seconds=None)
    cursor = start.replace(minute=0, second=0, microsecond=0)
    selected = []
    previous = None
    for h in hours:
        t = stamp(h['at'])
        if previous is not None and t <= previous:
            raise ValueError('expected unique chronological hours')
        previous = t
        if cursor <= t <= end:
            if t != cursor or h.get('missing') or not h['segments']:
                return dict(result, status='missing_hour')
            if len(h['segments']) > 1000:
                raise ValueError('hour segment bound exceeded')
            # Include observations intersecting [start, end], not changes
            # earlier in the opening hour or after the terminal sample.
            left, right = (start-t).total_seconds(), (end-t).total_seconds()
            relevant = [s for s in h['segments'] if s[0] <= right and left < s[1]]
            selected.append(dict(h, segments=relevant))
            cursor += HOUR
    if cursor <= end:
        return dict(result, status='missing_hour')
    keys = {(h['item'], stamp(h['bank']), s[3]) for h in selected for s in h['segments']}
    if not keys:
        return dict(result, status='missing_observations')
    if len(keys) != 1:
        return dict(result, status='source_change')
    audit(selected)
    seconds, values = [], []
    for h in selected:
        t = stamp(h['at'])
        left, right = (start-t).total_seconds(), (end-t).total_seconds()
        for a, b, soc, _ in h['segments']:
            if a <= left < b:
                result['start'] = soc
            if a <= right < b:
                result['end'] = soc
                values.append(soc)
            duration = min(right, b)-max(left, a)
            if duration > 0:
                values.append(soc)
                seconds.append(duration)
    result['low'] = min(values, default=None)
    result['missing_seconds'] = round(result['elapsed_seconds']-fsum(seconds), 6)
    complete = result['missing_seconds'] == 0 and None not in (result['start'], result['end'])
    return dict(result, status='covered' if complete else 'partial')
