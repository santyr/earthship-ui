"""Offline minimum error for a verified receipt and persisted openHAB intervals."""
from datetime import timedelta
from math import fsum

from battery_sampling import audit
from multiday_minima import percent
from review_multiday_scores import LEADS, stamp


def summarize(hour):
    """Reduce one validated UTC hour to the two sides of the :00:15 clock."""
    if hour.get('missing') or not hour['segments']:
        return None
    if len(hour['segments']) > 1000:
        raise ValueError('excessive intervals')
    streams = {entry[3] for entry in hour['segments']}
    if len(streams) != 1 or audit([hour])['sampled'] != 1:
        return None
    parts = []
    for left, right in ((0, 15), (15, 3600)):
        spans = [(min(end, right)-max(start, left), soc)
                 for start, end, soc, _ in hour['segments'] if start < right and end > left]
        parts.append((min((v for _, v in spans), default=None), fsum(d for d, _ in spans)))
    sample = next(v for a, b, v, _ in hour['segments'] if a <= 15 < b)
    return (hour['item'], stamp(hour['bank']), streams.pop()), sample, parts


def evaluate(row, hours, lead):
    """Return None for unsupported pairs. A positive gap disqualifies full coverage.

    hours includes the hour containing the terminal observation. As in the
    original hourly score, both endpoints count toward the minimum.
    """
    if type(lead) is not int or lead not in LEADS or len(hours) != lead + 1:
        raise ValueError('expected a complete horizon and endpoint hour')
    if stamp(hours[0]['at']) + timedelta(seconds=15) != stamp(row['origin']):
        raise ValueError('wrong issue window')
    return compare(row, {stamp(h['at']): summarize(h) for h in hours}, lead)


def compare(row, index, lead):
    """Use an index of summarize() results shared across overlapping issues."""
    if type(lead) is not int or lead not in LEADS:
        raise ValueError('unsupported horizon')
    point = row['scores'].get(str(lead), {})
    if point.get('soc') != 'scored':
        return None
    start = stamp(row['origin']) - timedelta(seconds=15)
    samples, values, durations = [], [], []
    identity = None
    for i in range(lead + 1):
        hour = index.get(start + timedelta(hours=i))
        if hour is None:
            return None
        key, sample, parts = hour
        if key[2] != row['stream'] or (identity is not None and key != identity):
            return None
        identity = key
        samples.append(sample)
        # At issue count only the suffix. At the endpoint count only the prefix.
        pieces = parts[1:] if i == 0 else parts[:1] if i == lead else parts
        for low, seconds in pieces:
            durations.append(seconds)
            if low is not None:
                values.append(low)
    if samples[-1] != percent(point['actual']):
        raise ValueError('original endpoint differs from persisted measurement')
    initial = percent(row['initial'])
    low = min(min(values), samples[-1])
    return dict(low=low, hourly=min(samples),
                missing_seconds=round(lead*3600-fsum(durations), 6),
                error=percent(row['lows'][str(lead)])-low, hold_error=initial-low)
