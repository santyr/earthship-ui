"""Prepare one bounded set of as-issued hallway examples for offline review."""

from hallway_alignment import observer
from hallway_curves import HOUR, NativeHallway, hourly, predict
from household.codec import identity
from thermal_model.graduation_policy import _utc
from thermal_model.temperature_history import _validate_sensor_receipt

# Same leads as hallway_curves.windows, indexed by elapsed time from the issue.
LEADS = (1, 3, 6, 9, 12, 18, 24)
ROLES = ('air', 'mass')


def _pair(values):
    return (type(values) is tuple and len(values) == 2
            and all(type(x) in (float, int) and -40 <= x <= 140 for x in values))


def _outcome(target, records, latest):
    if records is None:
        return 'missing_pair', None
    if type(records) is not dict or set(records) != set(ROLES):
        raise ValueError('separate air and mass receipt fields required')
    missing = []
    for role in ROLES:
        row = records[role]
        if row is None:
            missing.append(role)
            continue
        receipt = latest[role]
        _validate_sensor_receipt(row, target, sensor_epoch=receipt['sensorEpoch'])
        if row['streamEpoch'] != receipt['streamEpoch']:
            raise ValueError('temperature stream changed')
    if missing:
        return 'missing_' + ('pair' if len(missing) == 2 else missing[0]), None
    return None, tuple(records[r]['temperatureF'] for r in ROLES)


def issue_examples(*, model, origin, confirmed_at, valid_until, available_at, proof, sensor_epochs,
                   initial, forcing, published, targets, cutoff, guard):
    """Replay one verified original before joining independently retained labels.

    The caller checks archive identities and supplies the original conditioned
    forecast, receipt proof, model, geometry and issued endpoints. Target keys
    are aware datetimes. The cutoff limits which measurements may be used.
    No fitting, later weather substitution or model selection occurs here.
    """
    guard()
    t, confirmed, available, end = map(_utc, (origin, confirmed_at, available_at, cutoff))
    if (type(model) is not NativeHallway or type(forcing) is not tuple or len(forcing) != 288
            or type(published) is not tuple or len(published) != 24
            or not all(map(_pair, published)) or not _pair(initial)
            or not available <= t <= confirmed <= end or confirmed >= _utc(valid_until)):
        raise ValueError('complete confirmed native issue required')
    if type(proof) is not dict or _utc(proof.get('assessed_at')) > t:
        raise ValueError('origin proof required by issue time')
    mass = observer(proof, assessed_at=proof['assessed_at'], sensor_epochs=sensor_epochs)
    latest = {r: proof['roles'][r]['grid'][-1][1] for r in ROLES}
    if initial != (latest['air']['temperatureF'], mass):
        raise ValueError('origin differs from served observer')

    path = model.rollout(origin_at=t, air_f=initial[0], mass_f=initial[1],
                         forcings=forcing, guard=guard)
    if path.states[11::12] != published:
        raise ValueError('published endpoints differ')
    # The rollout validates every five-minute instant and forcing. Use the
    # native hourly transform directly to preserve the actual issue offset.
    features = tuple(hourly([(r.outdoor_f, r.radiation_wm2, model.geometry.elevation_sin(r.at) > 0)
                             for r in forcing[i:i+12]]) for i in range(0, 288, 12))
    if tuple(predict(model.coefficients, *initial, features)) != published:
        raise ValueError('training and serving inputs diverge')
    feature_id = identity(dict(version=1, origin=t, available_at=available, initial=initial,
                               proof_id=identity(proof), geometry=model.geometry.sha256,
                               hourly=features))

    guard()
    leads = {t + h*HOUR: h for h in LEADS}
    if type(targets) is not dict or len(targets) > len(leads) or not targets.keys() <= leads.keys():
        raise ValueError('native elapsed-hour targets required')
    examples, excluded = [], []
    for at, lead in leads.items():
        guard()
        if at > end:
            excluded.append((lead, 'future'))
            continue
        reason, values = _outcome(at, targets.get(at), latest)
        if reason:
            excluded.append((lead, reason))
        else:
            examples.append((t, initial, features[:lead], values))
    return dict(feature_id=feature_id, examples=tuple(examples), excluded=tuple(excluded),
                promotion_allowed=False, automatic_actuation=False)
