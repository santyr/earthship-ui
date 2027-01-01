"""Explain an archived storage low against one completed Solar_PV night.

This is an offline diagnostic. The caller reopens the confirmed product and
its original cohort, and provides the receipt frozen before the target window.
The gauge is not a measurement of stored kWh or an effect of a household action.
"""
from datetime import timedelta
from math import isfinite
from uuid import UUID

from advisory_windows import trough_window
from earthship_energy.bms_evidence import build_soc_intervals, parse_evidence
from earthship_energy.series import local_day_bounds
from earthship_energy.trough_assessment import assess_trough_measurement
from household.state_fields import clock


def _pct(value):
    if type(value) not in (int, float) or not isfinite(value) or not 0 <= value <= 100:
        raise ValueError('reported percent required')
    return value


def _issued_minimum(product, frozen, window):
    if (product['product_id'] != frozen['product'] or product['origin'] != frozen['issue']
            or product['target'] != 'reported_soc' or product['physical_scope'] != 'nominal_storage'
            or product['temporal_kind'] != 'point' or product['unit'] != 'percent'
            or product['scenario_id'] != 'baseline' or product['quality'] != 'conditional'):
        raise ValueError('confirmed baseline gauge product required')
    cursor, seen = clock(product['origin']), clock(frozen['at'])
    if not (cursor <= clock(product['available_at']) <= seen < clock(product['valid_until'])
            and seen < window.start):
        raise ValueError('a timely original frozen before the night is required')
    low, at = _pct(product['initial_value']), cursor
    for point in product['intervals']:
        end = clock(point['end'])
        if clock(point['start']) != cursor or end <= cursor:
            raise ValueError('broken point sequence')
        value = _pct(point['value'])
        if value < low:
            low, at = value, end
        cursor = end
    if cursor != clock(product['horizon_end']) or cursor < window.end:
        raise ValueError('forecast horizon does not cover the full night')
    if not window.contains(at) or (low, at) != (_pct(frozen['predicted']), clock(frozen['target'])):
        raise ValueError('the declared minimum must belong to this night')
    return low, at


def _support(intervals, window, plan_limit, conserve_limit):
    """Describe gaps and ties, retaining the first supported instant of each event."""
    cursor = window.start
    gaps = []
    minimum = first = last = None
    plan = conserve = None
    ties = 0
    for row in intervals:
        if row.start > cursor:
            gaps.append((cursor, row.start))
        cursor = row.end
        if minimum is None or row.soc < minimum:
            minimum, first, ties = row.soc, row.start, 0
        if row.soc == minimum:
            ties += 1
            last = row.end
        if row.soc <= plan_limit and plan is None:
            plan = row.start.isoformat()
        if row.soc < conserve_limit and conserve is None:
            conserve = row.start.isoformat()
    if cursor < window.end:
        gaps.append((cursor, window.end))
    longest = max(gaps, key=lambda item: item[1] - item[0], default=None)
    return dict(gaps=len(gaps),
                gap_seconds=sum((b - a for a, b in gaps), timedelta()).total_seconds(),
                longest_gap_seconds=(longest[1] - longest[0]).total_seconds() if longest else 0,
                longest_gap_start=longest[0].isoformat() if longest else None,
                minimum_segments=ties, first_minimum=first.isoformat() if first else None,
                last_minimum_end=last.isoformat() if last else None,
                first_observed_at_or_below_plan=plan, first_observed_below_conserve=conserve)


def review_night(*, prediction_day, zone, product, frozen, cohort, bank, observations,
                 assessed_at, plan_limit, conserve_limit):
    """Match a predeclared low to the standard 20:00–11:00 local evidence window."""
    window = trough_window(prediction_day, zone)
    prediction, target = _issued_minimum(product, frozen, window)
    if not 0 <= _pct(conserve_limit) <= _pct(plan_limit):
        raise ValueError('ordered planning boundaries required')
    if bank.epoch_id != cohort['physical_bank_epoch'] or bank.start_local_date is None:
        raise ValueError('original physical bank required')
    epoch = cohort['source_epoch']
    if not isinstance(epoch, str) or str(UUID(epoch)) != epoch or epoch != frozen['epoch']:
        raise ValueError('original gauge epoch required')
    start = local_day_bounds(bank.start_local_date, zone)[0]
    end_date = bank.end_local_date_exclusive
    end = local_day_bounds(end_date, zone)[0] if end_date else None
    if start > clock(product['origin']) or (end is not None and end < window.end):
        raise ValueError('night crosses a physical bank change')
    result = dict(product=product['product_id'], issue=product['origin'], bank=bank.epoch_id,
                  forecast_pct=prediction, forecast_at=target.isoformat(),
                  plan_at_or_below_pct=plan_limit, conserve_below_pct=conserve_limit,
                  automatic_actuation=False, training=False, observation=None, difference_pp=None)
    if assessed_at < window.end + timedelta(minutes=5):
        return dict(result, reason='not_mature', measurement=None)
    # The shared assessor alone decides whether coverage qualifies the minimum.
    measurement = assess_trough_measurement(
        prediction_day=prediction_day, site_timezone=zone, assessed_at=assessed_at,
        observations=observations, epoch_start=start, epoch_end=end)
    result['measurement'] = measurement
    if measurement['reason'] not in (None, 'insufficient_validated_coverage'):
        return dict(result, reason=measurement['reason'])
    # Its compact receipt omits times. Use the same segment owner for that detail.
    segments = build_soc_intervals(observations, window.start, window.end,
                                   epoch_start=start, epoch_end=end)
    records = (parse_evidence(raw, at) for at, raw in observations if window.contains(at))
    if (any(row is not None and row.stream_epoch != epoch for row in records)
            or any(segment.record.stream_epoch != epoch for segment in segments)):
        return dict(result, reason='source_epoch_changed')
    support = _support(segments, window, plan_limit, conserve_limit)
    result['observation'] = support
    if (len(segments) != measurement['segment_count']
            or abs(support['gap_seconds'] + measurement['covered_seconds'] - measurement['window_seconds']) > 1e-5):
        raise ValueError('summary and segment coverage disagree')
    if measurement['status'] != 'measured':
        return dict(result, reason=measurement['reason'])
    actual = measurement['min_soc_pct']
    return dict(result, reason=None, difference_pp=actual - prediction,
                observed_minus_predicted_first_seconds=(clock(support['first_minimum']) - target).total_seconds())
