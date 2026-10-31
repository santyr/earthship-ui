"""Explicit v2 historical sample windows; v1 remains frozen for replay.

A sample mean is not a time-weighted mean. Expiry at the prediction origin
invalidates latest values, not samples that were valid at their event time.
"""
from datetime import timedelta
from math import fsum, isfinite
from .codec import identity
from .state_fields import clock

SPEC_KEYS = {'feature_id', 'version', 'key', 'unit', 'window_seconds',
             'transform_id', 'permitted_use', 'epoch_policy', 'minimum_samples',
             'maximum_gap_seconds'}
TRANSFORMS = {'latest/v2', 'sample_mean/v2', 'delta/v2'}


def build_window_features(*, snapshot, history_reader, feature_specs, origin, known_at):
    if not 1 <= len(feature_specs) <= 64:
        raise ValueError('bounded explicit feature set required')
    t, k = clock(origin), clock(known_at)
    if k > t:
        raise ValueError('historical features cannot use knowledge after origin')
    values, refs = {}, set()
    for spec in feature_specs:
        if (set(spec) != SPEC_KEYS or spec['version'] != 'v2'
                or spec['transform_id'] not in TRANSFORMS
                or spec['permitted_use'] not in ('predictive', 'effect-analysis', 'diagnostic')
                or spec['epoch_policy'] != 'single'):
            raise ValueError('explicit v2 feature registry required')
        if (not isinstance(spec['feature_id'], str) or not spec['feature_id']
                or spec['feature_id'] in values
                or type(spec['window_seconds']) is not int
                or not 0 <= spec['window_seconds'] <= 7 * 86400
                or type(spec['minimum_samples']) is not int
                or not 1 <= spec['minimum_samples'] <= 4096
                or type(spec['maximum_gap_seconds']) is not int
                or not 1 <= spec['maximum_gap_seconds'] <= 86400):
            raise ValueError('bounded unique window policy required')
        start = t - timedelta(seconds=spec['window_seconds'])
        rows = history_reader(keys=[spec['key']], as_of=origin, known_at=known_at,
                              policy={'limit': 4096, 'event_from': start.isoformat()})
        rows = [r for r in rows if r['key'] == spec['key']
                and start <= clock(r['event_at']) <= t
                and clock(r['available_at']) <= k]
        superseded = {r['supersedes_id'] for r in rows if r.get('supersedes_id')}
        rows = sorted((r for r in rows if r['fact_id'] not in superseded),
                      key=lambda r: (clock(r['event_at']), clock(r['available_at']), r['fact_id']))
        reason, value = None, None
        epochs = {r.get('epoch') for r in rows}
        if not rows:
            reason = 'no_point_in_time_support'
        elif None in epochs or '' in epochs or len(epochs) != 1:
            reason = 'mixed_or_unknown_epoch'
        elif any(r.get('unit') != spec['unit'] for r in rows):
            reason = 'unit_mismatch'
        elif any(r.get('kind') not in ('measurement', 'operator_report', 'derived_estimate')
                 or type(r.get('value')) not in (int, float) or not isfinite(r['value'])
                 or r.get('reason') is not None or r.get('valid_until') is None
                 or clock(r['available_at']) < clock(r['event_at'])
                 or clock(r['valid_until']) <= clock(r['event_at']) for r in rows):
            reason = 'missing_or_invalid_sample'
        elif len(rows) < spec['minimum_samples']:
            reason = 'insufficient_samples'
        else:
            times = [start] + [clock(r['event_at']) for r in rows] + [t]
            if any((b - a).total_seconds() > spec['maximum_gap_seconds']
                   for a, b in zip(times, times[1:])):
                reason = 'window_coverage_gap'
            elif spec['transform_id'] == 'latest/v2':
                if clock(rows[-1]['valid_until']) <= t:
                    reason = 'latest_sample_expired'
                else:
                    value = rows[-1]['value']
            elif spec['transform_id'] == 'sample_mean/v2':
                value = fsum(r['value'] for r in rows) / len(rows)
            elif len(rows) < 2:
                reason = 'insufficient_delta_support'
            else:
                value = rows[-1]['value'] - rows[0]['value']
        selected = [r['fact_id'] for r in rows]
        refs.update(selected)
        values[spec['feature_id']] = dict(value=value, unit=spec['unit'], reason=reason,
            source_ids=selected, sample_count=len(rows),
            contains_estimate=any(r.get('kind') == 'derived_estimate' for r in rows),
            window_start=start.isoformat(), window_end=origin)
    body = dict(schema='earthship-household-features/v2', snapshot_id=snapshot['snapshot_id'],
                origin=origin, known_at=known_at, registry_id=identity({'specs': feature_specs}),
                values=values, source_ids=sorted(refs))
    return {**body, 'feature_set_id': identity(body)}
