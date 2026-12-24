"""Offline timing diagnostics. Never extend a qualified battery segment."""
from datetime import timedelta

from review_multiday_scores import LEADS

HOUR_US = 3_600_000_000
ISSUE_US = 15_000_000


def classify(previous, following):
    """Return microseconds of persistence delay, post-expiry time, other time.

    Pass adjacent, qualified build_soc_intervals results within one hour and
    stream. An expired segment does not identify the reason for late input.
    """
    end = previous.end
    record = following.record.recorded_at
    start = following.start
    if (start < end or start != max(following.persisted_at, record)
            or previous.record.valid_until < end):
        raise ValueError('unexpected qualified boundaries')
    unit = timedelta(microseconds=1)
    before_record = max(0, (record - end) // unit)
    delay = (start - end) // unit - before_record
    expired = before_record if end == previous.record.valid_until else 0
    return delay, expired, before_record - expired


def window(hours, lead):
    """Clip hourly gaps to an as-issued elapsed window starting at :00:15.

    Each row contains start offset, length and the three classify outputs.
    The delay portion is always last, after the next reading was recorded.
    Supply already verified, single-stream hours with both edges covered.
    """
    if type(lead) is not int or lead not in LEADS or len(hours) != lead + 1:
        raise ValueError('expected supported lead plus endpoint hour')
    totals = [0, 0, 0]
    for i, rows in enumerate(hours):
        if len(rows) > 1000:
            raise ValueError('too many gaps for one persisted hour')
        left = ISSUE_US if i == 0 else 0
        right = ISSUE_US if i == lead else HOUR_US
        last = 0
        for row in rows:
            start, length, delay, expired, other = row
            if (any(type(x) is not int or x < 0 for x in row)
                    or not length or start < last or start + length > HOUR_US
                    or delay + expired + other != length or (expired and other)):
                raise ValueError('invalid gap accounting')
            last = start + length
            boundary = last - delay
            totals[0] += max(0, min(right, last) - max(left, boundary))
            totals[1 if expired else 2] += max(0, min(right, boundary) - max(left, start))
    return tuple(totals)
