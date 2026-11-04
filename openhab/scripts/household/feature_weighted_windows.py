"""V3 historical features with explicit, bounded held-value time support.

This estimates a time mean from observed samples; it never asserts that a point
sample measured an interval mean. V1 and v2 transformations remain unchanged.
"""
from datetime import timedelta
from math import fsum, isfinite

from .codec import identity
from .episodes import _facts
from .feature_windows import SPEC_KEYS
from .state_fields import clock, UNITS


def _microseconds(delta):
    return (delta.days*86400+delta.seconds)*1000000+delta.microseconds


def _window(rows, *, start, end, spec):
    # Keep every competing original at the latest predecessor clock. Picking
    # one by arrival order would silently resolve conflicting observations.
    before = [r for r in rows if clock(r['event_at']) <= start]
    anchor = max((clock(r['event_at']) for r in before), default=None)
    rows = [r for r in rows if (anchor is not None and clock(r['event_at']) == anchor)
            or start < clock(r['event_at']) < end]
    groups = {}
    for row in rows:
        groups.setdefault(clock(row['event_at']), []).append(row)
    times = sorted(groups)
    reasons, refs, epochs, covered, weighted = set(), set(), set(), [], []
    contributing, estimates = 0, False
    for index, at in enumerate(times):
        left = max(at, start)
        right = min(times[index+1] if index+1 < len(times) else end, end)
        if right <= left:
            continue
        group = groups[at]
        refs.update(r['fact_id'] for r in group)
        if len(group) != 1:
            reasons.add('ambiguous_observation_clock')
            continue
        row = group[0]
        epoch = row.get('epoch')
        if not epoch:
            reasons.add('mixed_or_unknown_epoch')
            continue
        epochs.add(epoch)
        if (row.get('kind') not in ('measurement', 'operator_report', 'derived_estimate')
                or type(row.get('value')) not in (int, float)
                or not isfinite(row['value']) or row.get('reason') is not None
                or row.get('valid_until') is None
                or clock(row['available_at']) < at):
            reasons.add('missing_or_invalid_sample')
            continue
        # An invalidation/new observation ends the old hold, even if its value
        # is missing. Neither its expiry nor the explicit hold bound renews.
        until = min(right, clock(row['valid_until']),
                    at + timedelta(seconds=spec['maximum_gap_seconds']))
        micros = max(0, _microseconds(until-left))
        if micros:
            covered.append(micros)
            weighted.append(row['value'] * (micros/_microseconds(end-start)))
            contributing += 1
            estimates = estimates or row.get('kind') == 'derived_estimate'
    coverage = sum(covered)
    duration = _microseconds(end-start)
    if coverage != duration:
        reasons.add('window_coverage_gap')
    if len(epochs) > 1:
        reasons.add('mixed_or_unknown_epoch')
    if contributing < spec['minimum_samples']:
        reasons.add('insufficient_samples')
    value = None if reasons else fsum(weighted)
    if value is not None and not isfinite(value):
        reasons.add('nonfinite_result')
        value = None
    reasons = sorted(reasons)
    return dict(value=value, unit=spec['unit'], reason=reasons[0] if reasons else None,
        censor_reasons=reasons, source_ids=sorted(refs), sample_count=contributing,
        covered_seconds=coverage/1000000, missing_seconds=(duration-coverage)/1000000,
        contains_estimate=True, contains_estimated_input=estimates,
        support_semantics='source_validity_bounded_hold',
        window_start=start.isoformat(), window_end=end.isoformat())


def build_weighted_features(*, snapshot, history_reader, feature_specs, origin, known_at):
    if not isinstance(feature_specs, list) or not 1 <= len(feature_specs) <= 64:
        raise ValueError('bounded explicit feature set required')
    end, known = clock(origin), clock(known_at)
    if known > end:
        raise ValueError('historical features cannot use knowledge after origin')
    values, refs = {}, set()
    for spec in feature_specs:
        if (not isinstance(spec, dict) or set(spec) != SPEC_KEYS or spec['version'] != 'v3'
                or spec['transform_id'] != 'held_time_mean/v3'
                or spec['permitted_use'] not in ('predictive', 'effect-analysis', 'diagnostic')
                or spec['epoch_policy'] != 'single' or spec['unit'] not in UNITS['number']):
            raise ValueError('explicit v3 weighted feature registry required')
        if (not isinstance(spec['feature_id'], str) or not 1 <= len(spec['feature_id']) <= 128
                or spec['feature_id'] in values
                or type(spec['window_seconds']) is not int
                or not 1 <= spec['window_seconds'] <= 7*86400
                or type(spec['minimum_samples']) is not int
                or not 1 <= spec['minimum_samples'] <= 4096
                or type(spec['maximum_gap_seconds']) is not int
                or not 1 <= spec['maximum_gap_seconds'] <= 86400):
            raise ValueError('bounded unique weighted window policy required')
        start = end-timedelta(seconds=spec['window_seconds'])
        lower = start-timedelta(seconds=spec['maximum_gap_seconds'])
        originals = history_reader(keys=[spec['key']], as_of=origin, known_at=known_at,
            policy={'limit':4096, 'event_from':lower.isoformat()})
        if not isinstance(originals, list) or len(originals) > 4096:
            raise ValueError('bounded original weighted observations required')
        # The existing ledger validator verifies immutable identities, numeric
        # units, correction visibility and duplicate deliveries before weighting.
        rows = _facts(originals, key=spec['key'], unit=spec['unit'], known_at=known_at)
        rows = [r for r in rows if lower <= clock(r['event_at']) < end]
        value = _window(rows, start=start, end=end, spec=spec)
        values[spec['feature_id']] = value
        refs.update(value['source_ids'])
    body = dict(schema='earthship-household-features/v3', snapshot_id=snapshot['snapshot_id'],
        origin=origin, known_at=known_at, registry_id=identity({'specs':feature_specs}),
        values=values, source_ids=sorted(refs))
    return {**body, 'feature_set_id':identity(body)}
