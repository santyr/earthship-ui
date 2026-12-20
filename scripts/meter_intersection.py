"""Offline H04 reconciliation of previously qualified held-power intervals.

Use after meter, topology, sign and stream checks. The balance includes
unknown loads, measurement effects and conversion losses. It cannot establish
efficiency, storage capacity, completion or equipment recommendations.
"""
from datetime import timedelta, timezone

from earthship_energy.power_intervals import PowerInterval, account_power_intervals


def reconcile(controller, terminal, inverter, *, start, end):
    """Intersect three ordered half-open streams in linear time for one hour."""
    return partition(controller, terminal, inverter, start=start, end=end, labels=[]).get(None)


def partition(controller, terminal, inverter, *, start, end, labels):
    """Account common seconds by disjoint retrospective labels. Keep gaps under None."""
    if start.utcoffset() is None or end.utcoffset() is None:
        raise ValueError('aware endpoints required')
    start, end = start.astimezone(timezone.utc), end.astimezone(timezone.utc)
    if end-start != timedelta(hours=1):
        raise ValueError('one elapsed hour required')
    streams = (controller, terminal, inverter)
    window = dict(window_start=start, window_end=end)
    for source in streams:
        if not isinstance(source, (list, tuple)) or len(source) > 6000:
            raise ValueError('bounded interval list required')
        account_power_intervals(source, **window)
    if any(i.watts < 0 for stream in (controller, inverter) for i in stream):
        raise ValueError('unsigned controller and inverter output required')
    if not isinstance(labels, (tuple, list)) or len(labels) > 6000:
        raise ValueError('bounded label sequence required')
    spans = []
    previous = start
    for a, b, label in labels:
        if a.utcoffset() is None or b.utcoffset() is None or not isinstance(label, str) or not 1 <= len(label) <= 128:
            raise ValueError('aware label interval and bounded name required')
        a, b = a.astimezone(timezone.utc), b.astimezone(timezone.utc)
        if not previous <= a < b <= end:
            raise ValueError('ordered disjoint in-window labels required')
        if previous < a:
            spans.append((a, None))
        spans.append((b, label))
        previous = b
    if previous < end:
        spans.append((end, None))
    groups = {}
    span = 0
    indices = [0, 0, 0]
    while all(i < len(seq) for i, seq in zip(indices, streams)):
        current = [seq[i] for i, seq in zip(indices, streams)]
        ends = [item.end.astimezone(timezone.utc) for item in current]
        left = max(start, *(item.start.astimezone(timezone.utc) for item in current))
        right = min(end, *ends)
        while left < right:
            while spans[span][0] <= left:
                span += 1
            boundary, label = spans[span]
            stop = min(right, boundary)
            common = groups.setdefault(label, ([], [], []))
            for dest, item in zip(common, current):
                dest.append(PowerInterval(left, stop, item.watts))
            left = stop
        first = min(ends)
        for j, stop in enumerate(ends):
            if stop == first:
                indices[j] += 1
    return {label: _balance(common, window) for label, common in groups.items()}


def _balance(common, window):
    pv, battery, ac = (account_power_intervals(seq, **window) for seq in common)
    return dict(seconds=pv.covered_seconds, controller_kwh=pv.positive_kwh,
                charge_kwh=battery.positive_kwh, discharge_kwh=battery.negative_kwh,
                ac_kwh=ac.positive_kwh, unattributed_kwh=pv.positive_kwh+battery.negative_kwh
                - battery.positive_kwh-ac.positive_kwh)
