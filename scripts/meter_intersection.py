"""Offline H04 reconciliation of previously qualified held-power intervals.

Use after meter, topology, sign and stream checks. The balance includes
unknown loads, measurement effects and conversion losses. It cannot establish
efficiency, storage capacity, completion or equipment recommendations.
"""
from datetime import timedelta, timezone

from earthship_energy.power_intervals import PowerInterval, account_power_intervals


def reconcile(controller, terminal, inverter, *, start, end):
    """Intersect three ordered half-open streams in linear time for one hour."""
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
    common = ([], [], [])
    indices = [0, 0, 0]
    while all(i < len(seq) for i, seq in zip(indices, streams)):
        current = [seq[i] for i, seq in zip(indices, streams)]
        ends = [item.end.astimezone(timezone.utc) for item in current]
        left = max(start, *(item.start.astimezone(timezone.utc) for item in current))
        right = min(end, *ends)
        if left < right:
            for dest, item in zip(common, current):
                dest.append(PowerInterval(left, right, item.watts))
        first = min(ends)
        for j, stop in enumerate(ends):
            if stop == first:
                indices[j] += 1
    if not common[0]:
        return None
    pv, battery, ac = (account_power_intervals(seq, **window) for seq in common)
    return dict(seconds=pv.covered_seconds, controller_kwh=pv.positive_kwh,
                charge_kwh=battery.positive_kwh, discharge_kwh=battery.negative_kwh,
                ac_kwh=ac.positive_kwh, unattributed_kwh=pv.positive_kwh+battery.negative_kwh
                - battery.positive_kwh-ac.positive_kwh)
