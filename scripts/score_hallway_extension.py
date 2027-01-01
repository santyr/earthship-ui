"""Score an experimental continuation from matched, read-only receiver evidence.

Each role can fail independently. Keep the measured wall, observed air and
their epochs separate, even when both arrived in one receiver envelope.
"""
from datetime import timedelta
from hallway_curves import HOUR
from household.codec import identity
from household.state_fields import clock
from thermal_model.graduation_policy import _utc
from thermal_model.temperature_history import _validate_sensor_receipt
from thermal_model.recent_cycles import compare_v2


def _matched(record, when, epoch, stream):
    if record is None:
        return 'absent'
    if record['sensorEpoch'] != epoch:
        return 'sensor_epoch_change'
    if record['streamEpoch'] != stream:
        return 'stream_epoch_change'
    _validate_sensor_receipt(record, when, sensor_epoch=epoch)
    return 'measured'


def evaluate(original, extension, *, assessed_at, read, guard):
    """Use a receipt reader of (role, endpoint, assessed_at) -> receipt | None.

    Call only with verified originals. The supplied reader must preserve
    point-in-time visibility. Operational scoring and release remain separate.
    """
    t, end = clock(original['issue']), _utc(assessed_at)
    rows = extension['rows']
    if (extension['schema'] != 'earthship-hallway-continuation/v1'
            or identity({k: v for k, v in extension.items() if k != 'review_id'}) != extension['review_id']
            or any(original[k] != extension[k] for k in ('state', 'bundle', 'issue', 'confirmed_at'))
            or set(rows) != {'3', '48', '72'} or original['published_points_matched'] != 24
            or extension['automatic_actuation'] is not False or extension['training_allowed'] is not False
            or extension['promotion_allowed'] is not False
            or not t <= clock(extension['confirmed_at']) <= end
            or not clock(extension['confirmed_at']) < clock(extension['original_deadline'])):
        raise ValueError('expected a matched original and extension')
    result = {}
    for index, role in enumerate(('air', 'mass')):
        start = original['original_receipts'][role]
        epoch = original['epochs'][role]
        stream = start['streamEpoch']
        _validate_sensor_receipt(start, t, sensor_epoch=epoch)
        current = start['temperatureF']

        def historical(points, assessment):
            if assessment != t or any(target >= t for target in points):
                raise ValueError('recent-cycle comparator looked past origin')
            selected = []
            for moment in points:
                guard()
                record = read(role, moment, t)
                status = _matched(record, moment, epoch, stream)
                # Saved receipts carry ISO strings. The native comparator
                # requires aware datetimes when it hashes trusted cycles.
                # Keep the original receipt intact for identity checks.
                receipt = None
                if status == 'measured':
                    receipt = dict(record)
                    for key in ('receivedAt', 'storedAt', 'validUntil'):
                        receipt[key] = _utc(record[key])
                selected.append((moment, receipt))
            return selected

        records = {}
        for key in ('3', '48', '72'):
            guard()
            target = t + int(key)*HOUR
            source = rows[key]
            support = source['status']
            expected = 'issued' if key == '3' else 'experimental'
            if support == expected:
                value = source['values'][index]
                if type(value) not in (int, float) or not -40 <= value <= 140:
                    raise ValueError('invalid temperature')
                if key == '3' and value != original['issued'][2][role+'_f']:
                    raise ValueError('three-hour prediction differs from the issue')
            else:
                if key == '3' or 'values' in source:
                    raise ValueError('unsupported path supplied temperatures')
                value = None
            result_row = records[key] = dict(forecast=value, basis=support, at=target,
                                              status='pending', measured=None, errors=None)
            if end < target + timedelta(minutes=5):
                continue
            # Keep the native comparator's 49-hour contract. A repeated day
            # would silently define a different reference for the 72h target.
            recent = (compare_v2(issue=t, target=target, current_f=current, grid_reader=historical, sensor_epoch=epoch)
                      if key != '72' else dict(status='beyond_policy', prediction_f=None))
            result_row.update(recent=recent, persistence=current)
            actual = read(role, target, end)
            status = _matched(actual, target, epoch, stream)
            result_row.update(status=status)
            if status == 'measured':
                measured = actual['temperatureF']
                predictions = dict(forecast=value, persistence=current, recent=recent['prediction_f'])
                result_row.update(measured=measured, receipt=identity(actual),
                                  errors={k: None if v is None else v-measured for k, v in predictions.items()})
        result[role] = records
    guard()
    return dict(schema='earthship-hallway-continuation-review/v1', review_id=extension['review_id'],
                issued_at=t, assessed_at=end, observations=result, measured_mass='wall_proxy',
                unit='degF', comparison='retrospective', automatic_actuation=False,
                training_allowed=False, promotion_allowed=False)
