"""Offline duration support at the December HOME advice thresholds.

Accept consecutive UTC hours from validated, bounded build_soc_intervals
results. Stream changes do not imply continuity. Count only observed
half-open intervals. Never infer advice, forecast accuracy or event counts.
"""
from datetime import timedelta
from itertools import groupby

from battery_sampling import audit
from review_multiday_scores import stamp


def support(hours):
    start = cursor = previous_stream = minimum = first_minimum = None
    gap = longest = ahead = conserve = timedelta()
    segments = changes = empty = 0
    for index, row in enumerate(hours):
        if index >= 24*366 or row.get('missing') or len(row['segments']) > 1000:
            raise ValueError('bounded original hours required')
        at = stamp(row['at'])
        identity = row['item'], stamp(row['bank'])
        if start is None:
            start = cursor = at
            bank = identity
        if identity != bank or at != start + timedelta(hours=index):
            raise ValueError('one bank and consecutive hours required')
        if not row['segments']:
            audit([row])
            empty += 1
        # Apply the existing single-stream checks to each run, then check
        # temporal ordering across runs and hours before adding durations.
        for stream, run in groupby(row['segments'], key=lambda s: s[3]):
            block = list(run)
            audit([dict(row, segments=block)])
            if previous_stream is not None and previous_stream != stream:
                changes += 1
            previous_stream = stream
            for left, right, soc, _ in block:
                a, b = at + timedelta(seconds=left), at + timedelta(seconds=right)
                if a < cursor or b <= a:
                    raise ValueError('overlapping or sub-resolution interval')
                gap += a - cursor
                longest = max(longest, a - cursor)
                cursor = b
                segments += 1
                if minimum is None or soc < minimum:
                    minimum, first_minimum = soc, a.isoformat()
                if soc <= 40:
                    ahead += b - a
                if soc < 30:
                    conserve += b - a
    if start is None:
        raise ValueError('expected at least one hour')
    end = at + timedelta(hours=1)
    gap += end - cursor
    return dict(start=start.isoformat(), end=end.isoformat(), hours=index+1,
                empty_hours=empty, segments=segments, stream_changes=changes,
                minimum=minimum, first_minimum_at=first_minimum,
                missing_seconds=gap.total_seconds(),
                longest_gap_seconds=max(longest, end-cursor).total_seconds(),
                at_or_below_40_seconds=ahead.total_seconds(),
                below_30_seconds=conserve.total_seconds())
