"""Coincident MPPT input and controller output. Offline established score reader.

The meter binding, ordering, ingestion policy and cutover belong to the
selected Solar_PV reader. Intersect intervals before integrating. Neither
a displayed current nor an energy counter is a substitute for these steps.
"""
from datetime import datetime, timedelta
from math import isclose, isfinite

from earthship_energy.power_evidence import build_power_intervals, PowerSequenceError
from earthship_energy.power_intervals import account_common_power

from review_household_meters import _utc, METERS

STEP = timedelta(minutes=5)


def paired_bins(start, accepted, delivered):
    """Return seconds and energies, never a mean of instantaneous ratios."""
    start = _utc(start)
    if start.minute or start.second or start.microsecond:
        raise ValueError('UTC hour required')
    end = start + 12*STEP
    streams = (accepted, delivered)
    for series in streams:
        last = start
        for row in series:
            if not last <= row.start < row.end <= end or not isfinite(row.watts) or row.watts < 0:
                raise ValueError('invalid controller trace')
            last = row.end
    result = []
    for i in range(12):
        t = start + i*STEP
        x,y = account_common_power(accepted,delivered,window_start=t,window_end=t+STEP)
        if not (isclose(x.covered_seconds,y.covered_seconds,rel_tol=0.,abs_tol=1e-6) and
                0 <= x.covered_seconds <= 300.000001):
            raise ValueError('unequal converter coverage')
        known = x.covered_seconds > 0
        result.append(dict(start=t.isoformat(),seconds=x.covered_seconds,
                           accepted_kwh=x.positive_kwh if known else None,
                           delivered_kwh=y.positive_kwh if known else None))
    return result


def intersect(source, reduced):
    """Use the same validated input as reduce_hour, once per scored hour."""
    from household_pv_window import policy_cutover
    if (reduced['source'] != source['source_sha256'] or
            reduced['start'] != source['start'] or reduced['bank'] != source['bank_start']):
        raise ValueError('unrelated meter observation')
    if len(reduced['epochs']['power']) != 1:
        return dict(reason='no_unique_stream', bins=None)
    a,b = (_utc(datetime.fromisoformat(source[k])) for k in ('start','end'))
    if b != a + 12*STEP:
        raise ValueError('hour coverage')
    rows = [(_utc(datetime.fromisoformat(at)),raw) for at,raw in source['rows']['power']]
    cutover = policy_cutover(source['policy_raw'])
    try:
        accepted, delivered = [build_power_intervals(rows,METERS[k],a,b,cutover=cutover)
                               for k in ('mppt_input','controller_output')]
    except (ValueError,PowerSequenceError):
        return dict(reason='ambiguous_source_sequence',bins=None)
    return dict(reason=None,bins=paired_bins(a,accepted,delivered))
