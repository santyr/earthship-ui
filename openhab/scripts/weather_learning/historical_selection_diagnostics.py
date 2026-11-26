"""Explain validator refusals without changing the pinned serving manifest."""
from datetime import timedelta
from hashlib import sha256
import json
from pathlib import Path

from weather_source_files import _read
from .contracts import digest, identity, instant
from .historical_serving import load_selection

FEATURES = sorted(('google_c','lead_days','hour_sin','hour_cos','season_sin','season_cos','origin_bias_decay_c'))
REASONS = {
    'original historical outdoor feature contract required': 'feature_contract_mismatch',
    'selected outdoor sensor epoch differs': 'sensor_epoch_mismatch',
    'historical numerical or training-feature runtime changed': 'training_runtime_mismatch',
    'historical candidate unavailable or expired': 'selection_clock',
}


class HistoricalSelectionRefusal(ValueError):
    def __init__(self, message, report):
        super().__init__(message)
        self.report = report


def _details(path, pointer, reason, *, kind, now, sensor_epoch):
    selection = json.loads(pointer)
    if (_read(path,16384) != pointer or selection['kind'] != kind
            or selection['selection_sha256'] != identity({
                key: value for key, value in selection.items() if key != 'selection_sha256'})):
        raise ValueError('historical selection changed during diagnostic')
    result = dict(reason=reason, model_sha256=digest(selection['model_sha256']),
                  selection_original_sha256=digest(selection['selection_sha256']),
                  experiment_receipt_sha256=digest(selection['experiment_receipt_sha256']))
    if reason == 'sensor_epoch_mismatch':
        if selection['sensor_epoch'] == sensor_epoch:
            raise ValueError('original sensor epoch refusal could not be bound')
        return result
    model = _read(Path(selection['model_path']),4*1024**2)
    if sha256(model).hexdigest() != selection['model_file_sha256']:
        raise ValueError('original historical model bytes changed')
    model = json.loads(model)
    if model['model_sha256'] != selection['model_sha256']:
        raise ValueError('original historical model binding changed')
    if reason == 'feature_contract_mismatch':
        if model['feature_names'] == FEATURES:
            raise ValueError('original feature refusal could not be bound')
        return dict(result, trained_features_sha256=identity({'feature_names':model['feature_names']}),
                    serving_features_sha256=identity({'feature_names':FEATURES}))
    if reason == 'selection_clock':
        trained, available = instant(model['trained_at']), instant(selection['available_at'])
        expires = trained + timedelta(days=14)
        if available < trained or available <= now < expires:
            raise ValueError('invalid or inconsistent historical selection clock')
        return dict(result, reason='model_not_yet_available' if now < available else 'model_expired',
                    available_at=selection['available_at'], valid_until=expires.isoformat())
    experiment = _read(Path(selection['experiment_path']),262144)
    if sha256(experiment).hexdigest() != selection['experiment_file_sha256']:
        raise ValueError('original historical experiment bytes changed')
    manifest = json.loads(experiment)['runtime_manifest']
    modules = ('site_calibration.py','historical_pairs.py','contracts.py') if kind == 'outdoor_temperature_c' else ('weather_response.py','contracts.py')
    if model['schema'] in ('earthship-site-calibration/v2','earthship-site-weather-gain/v2'):
        modules += ('weights.py',)
    for name in modules:
        active = sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
        original = manifest.get('openhab/scripts/weather_learning/'+name)
        if original != active:
            try:
                original = digest(original)
            except ValueError:
                original = None
            return dict(result, source_module=name, trained_source_sha256=original, serving_source_sha256=active)
    raise ValueError('original validator mismatch could not be bound')


def inspect_historical_selection(path, *, kind, now, sensor_epoch, guard):
    """Use the exact serving check as authority, then bind its read-only report."""
    pointer = _read(path,16384)
    guard()
    try:
        return load_selection(path,kind=kind,now=now,sensor_epoch=sensor_epoch)
    except ValueError as error:
        reason = REASONS.get(str(error))
        if reason is None:
            raise
        guard()
        report = _details(path,pointer,reason,kind=kind,now=now,sensor_epoch=sensor_epoch)
        guard()
        raise HistoricalSelectionRefusal(str(error),report) from error
