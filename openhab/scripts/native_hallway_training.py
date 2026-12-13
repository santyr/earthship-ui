"""Replay chronological openHAB sensor windows for the native hourly response."""
from collections import Counter
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from time import monotonic
from uuid import UUID

from astro_geometry_series import replay_series
import hallway_curves as curves
from thermal_model import dataset
from thermal_model.actions import DENVER
from thermal_model.forcing_capture import _canonical
from thermal_model.graduation_policy import _utc
from thermal_model.training_inputs import read_training_inputs_v2

SCHEMA = 'earthship-native-hallway-training/v1'
# Nine weekly captures cover two months, including overlapping endpoint days.
MAX_PARTS = 10
MAX_SPAN = timedelta(days=70)


def _hash(value):
    return sha256(_canonical(value)).hexdigest()


def _points(record, geometry, check):
    start, end = map(_utc, (record['start'], record['end']))
    if not timedelta(0) < end-start <= timedelta(days=10):
        raise ValueError('bounded observed hallway window required')
    data = {role: tuple((_utc(t), v) for t, v in record['series_by_role'][role])
            for role in ('air','mass','outdoor','radiation')}
    buckets, bad, _, _, seen, _ = dataset._bucket_series(data, start, end)
    roles = ('air','mass','outdoor')
    rejected = dataset._range_failures(buckets, roles, include_radiation=True)
    rejected |= dataset._jump_failures(seen, roles)
    for role in data:
        rejected.update(bad[role])
    t = start
    while t < end:
        if t.minute == 0:
            check()
        lit = geometry.elevation_sin(t) > 0
        values = [seen[role].get(t) for role in roles]
        values.append(seen['radiation'].get(t) if lit else 0.)
        yield t, [*([None]*4 if t in rejected else values), lit]
        t += curves.STEP


def collect(parts, *, assessed_at, guard):
    """Oldest first. Resolve overlaps by first capture and reject epoch changes."""
    from native_thermal_artifact import _read, LIMITS
    if not 1 <= len(parts) <= MAX_PARTS:
        raise ValueError('bounded source list required')
    table, sources = {}, []
    first = previous = binding = None
    for snapshot, geometry_path in parts:
        guard()
        record = read_training_inputs_v2(Path(snapshot), maximum_bytes=LIMITS['snapshot'])
        raw, packet = _read(Path(geometry_path), LIMITS['geometry'])
        geometry = replay_series(raw, request=packet['request'],
                                 expected_series_sha256=packet['series_sha256'],
                                 expected_native_runtime=packet['native_runtime'])
        descriptor = geometry.descriptor()
        epochs = {k: v['sensor_epoch'] for k,v in record['temperature_evidence']['roles'].items()}
        if set(epochs) != {'air','mass','outdoor'} or any(
                str(UUID(v)) != v or not UUID(v).int for v in epochs.values()):
            raise ValueError('complete temperature phases required')
        current = (epochs, descriptor['site'], descriptor['timezone'], packet['native_runtime'])
        start, end = map(_utc, (record['start'], record['end']))
        if first is None:
            first, binding = start, current
        if (binding != current or start < first or end-first > MAX_SPAN or
                (previous is not None and not start <= previous < end) or
                not end <= _utc(record['captured_at']) <= _utc(assessed_at) or
                _utc(descriptor['available_at']) > _utc(assessed_at)):
            raise ValueError('incompatible hallway source epochs, coverage or clocks')
        for t, point in _points(record, geometry, guard):
            table.setdefault(t, point)
        sources.append(dict(snapshot=str(snapshot), geometry=str(geometry_path),
                            snapshot_sha256=record['snapshot_sha256'], geometry_series_sha256=geometry.sha256,
                            start=start.isoformat(), end=end.isoformat()))
        previous = end
    if previous-first < timedelta(days=42):
        raise ValueError('six weeks of compatible hourly history required')
    guard()
    # Store the bounded, derived grid in the original dataset. Serving checks
    # the exact bytes without reopening two months of source archives per issue.
    grid = [[t.isoformat(),*r] for t,r in sorted(table.items())]
    manifest = dict(schema=SCHEMA, sources=sources, assessed_at=_utc(assessed_at).isoformat(),
                    sensor_epochs=epochs, grid=grid, grid_sha256=_hash(grid))
    return manifest, curves.windows(table)


def describe(manifest, examples, coefficients, *, check):
    """Recompute robust loss, physical range, support and local identifiability."""
    import numpy as np
    curves.validate_coefficients(tuple(coefficients))
    residual = curves.residual_function(examples, check)
    initial = np.asarray(curves.INITIAL)
    def loss(p):
        errors = residual(p)
        return float(np.sum(np.sqrt(1+errors**2)-1))
    before, after = loss(initial), loss(coefficients)
    if not 0 <= after <= before < float('inf'):
        raise ValueError('non-improving hallway fit')
    for i, (_, (a,m), weather, _) in enumerate(examples):
        if i % 128 == 0:
            check()
        curves.predict(coefficients, a, m, weather)
    # Normalize sensitivity by each parameter's admissible span.
    basis = np.diag(np.subtract(curves.UPPER, curves.LOWER))
    jac = np.column_stack([(residual(initial+v*1e-6)-residual(initial-v*1e-6))/2e-6 for v in basis])
    rank = int(np.linalg.matrix_rank(jac))
    if rank != len(initial):
        raise ValueError('unidentified hallway response')
    counts = Counter(str(len(x)) for _, _, x, _ in examples)
    days = len({t.astimezone(DENVER).date() for t, *_ in examples})
    if days < 28:
        raise ValueError('insufficient distinct measured hallway days')
    latest = manifest['sources'][-1]
    return dict(schema=curves.FIT_SCHEMA, model_rule=curves.RULE, solar_feature=curves.solar_feature_contract(),
                dataset_sha256=_hash(manifest), geometry_series_sha256=latest['geometry_series_sha256'],
                source_snapshot_sha256=latest['snapshot_sha256'], sensor_epochs=manifest['sensor_epochs'],
                training_start=manifest['sources'][0]['start'], training_end=latest['end'],
                mode='provisional', confidence='low', coefficients=list(coefficients),
                initial_coefficients=list(curves.INITIAL), initial_objective=before, final_objective=after,
                regularization_strength=0., conditioning_rank=rank, normalized_condition_number=float(np.linalg.cond(jac)),
                endpoint_count=len(examples), horizon_support=dict(counts), independent_origin_dates=days,
                fit_executed=True, stability_assessed=False, graduated=False, prediction_intervals=None,
                as_issued_forecast=False, release_authorized=False, automatic_actuation=False)


def train(parts, *, assessed_at, guard, deadline):
    def check():
        guard()
        if monotonic() >= deadline:
            raise ValueError('hallway training budget exhausted')
    manifest, examples = collect(parts, assessed_at=assessed_at, guard=check)
    coefficients = curves.fit(examples, deadline=deadline, guard=check)
    fit = describe(manifest, examples, coefficients, check=check)
    check()
    return manifest, fit


def replay(manifest, fit, *, snapshot, geometry, guard):
    deadline = monotonic()+85
    def check():
        guard()
        if monotonic() >= deadline:
            raise ValueError('hallway replay budget exhausted')
    if not isinstance(manifest.get('sources'), list) or len(manifest['sources']) > MAX_PARTS:
        raise ValueError('bounded hallway source manifest required')
    parts = [(Path(r['snapshot']),Path(r['geometry'])) for r in manifest['sources']]
    if not parts or parts[-1] != (snapshot,geometry):
        raise ValueError('detached latest hallway observations')
    verified, examples = collect(parts, assessed_at=manifest['assessed_at'], guard=check)
    if _canonical(verified) != _canonical(manifest):
        raise ValueError('original hallway history differs')
    expected = describe(verified, examples, fit['coefficients'], check=check)
    if _canonical(expected) != _canonical(fit):
        raise ValueError('hallway fit evidence differs from original history')
    check()


def preceding_windows(state, snapshot, geometry, record, *, guard):
    """Find contiguous originals, using learner dates only to narrow discovery.

    Walk backward from the earliest uncovered clock. An overlap is allowed,
    but a gap or a hardware change can never be filled from another epoch.
    """
    import re
    from native_thermal_artifact import _read, LIMITS
    from thermal_model.graduation_policy import _sha
    start, end = map(_utc, (record['start'], record['end']))
    parts = [(snapshot, geometry)]
    used = {record['snapshot_sha256']}
    epochs = {k: v['sensor_epoch'] for k,v in record['temperature_evidence']['roles'].items()}
    while end-start < timedelta(days=56) and len(parts) < MAX_PARTS:
        choices = []
        for delta in range(3):
            day = (start+timedelta(days=delta)).strftime('%Y%m%d')
            for i, folder in enumerate(state.glob(day+'-*')):
                guard()
                if i >= 64:
                    raise ValueError('unexpected daily training archive fanout')
                if not re.fullmatch(day+'-[0-9a-f]{32}', folder.name):
                    continue
                path = folder/'fit-evidence.json'
                if not path.exists():
                    continue
                _, evidence = _read(path, LIMITS['fit_evidence'])
                fit = evidence['fit']
                cutoff = _utc(fit['training_end'])
                pin = _sha(fit['source_snapshot_sha256'])
                if pin in used or cutoff < start or cutoff >= end or fit['sensor_epochs'] != epochs:
                    continue
                name = _sha(fit['geometry_series_sha256'])
                earlier = folder/'assembly'/(pin+'.training-inputs-v2.json')
                angles = folder/'geometry'/(name+'.native-geometry-series-v1.json')
                if earlier.exists() and angles.exists():
                    choices.append((cutoff,earlier,angles))
            if choices:
                break
        if not choices:
            break
        _, earlier, angles = min(choices)
        previous = read_training_inputs_v2(earlier, maximum_bytes=LIMITS['snapshot'])
        if not _utc(previous['start']) < start <= _utc(previous['end']):
            raise ValueError('retained source does not extend hallway history')
        used.add(previous['snapshot_sha256'])
        start = _utc(previous['start'])
        parts.insert(0, (earlier, angles))
    return parts
