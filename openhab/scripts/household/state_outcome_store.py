"""Verify original score files and retain validated checkpoint pages."""
from hashlib import sha256
from .codec import canonical, loads
from .state_fields import clock
from .state_outcome_checkpoint import (
    HORIZONS, _digest, LEGACY_CHECKPOINT, PAGE_SIZE, MAX_BYTES, _bucket, _reference_key, _validate_reference,
    encode_checkpoint, reference_from_score, validate_checkpoint, validate_page,
)


def read_owner_reference(store, owner_folder, owner, row, *, horizon_hours=None, guard):
    """Bind one indexed immutable report to its original confirmed forecast."""
    guard()
    if owner == 'shared_energy' and horizon_hours is None:
        from .shared_energy_schedule import read_score
        pin = row['score_file_sha256']
        score = read_score(owner_folder, row)
    elif owner == 'shared_thermal' and type(horizon_hours) is int and horizon_hours in HORIZONS[owner]:
        from .shared_thermal_schedule import read_score
        pin = row['horizons'][str(horizon_hours)]['score_file_sha256']
        score = read_score(owner_folder, row, horizon_hours)
    else:
        raise ValueError('registered outcome owner and horizon required')
    _verify_score_parent(store, score, guard=guard)
    return reference_from_score(owner, score, pin, horizon_hours=horizon_hours)


def read_archived_owner_score(store, owner_folder, reference, *, guard):
    """Verify the exact retained report after its live index entry is gone."""
    _validate_reference(reference)
    owner, pin = reference['owner'], reference['score_file_sha256']
    guard()
    if owner == 'shared_energy':
        from .shared_energy_schedule import read_score_file
        score = read_score_file(owner_folder, pin)
        horizon = None
    else:
        from .shared_thermal_schedule import read_score_file
        score = read_score_file(owner_folder, pin)
        horizon = score['inputs']['horizon_hours']
    if reference_from_score(owner, score, pin, horizon_hours=horizon) != reference:
        raise ValueError('outcome report differs from its retained reference')
    _verify_score_parent(store, score, guard=guard)
    return score


def _verify_score_parent(store, score, *, guard):
    from .state_confirmation import read_confirmed_state

    origin = score['inputs']['forecast_origin']
    marker, state = read_confirmed_state(store, origin['state_id'], guard=guard)
    bundle = state['forecast']
    if (bundle is None or state['snapshot']['snapshot_id'] != origin['snapshot_id']
            or marker['bundle_id'] != origin['bundle_id']
            or marker['confirmation_id'] != origin['publication_confirmation_id']
            or marker['confirmed_at'] != origin['publication_confirmed_at']
            or bundle['input_snapshot_id'] != origin['input_snapshot_id']
            or bundle['origin'] != origin['origin']['issued_at']):
        raise ValueError('outcome report differs from the confirmed forecast parent')


def read_checkpoint(store, watermark, *, count, known_at, guard):
    """Reopen a published checkpoint without following either owner's live index."""
    from .weather_blob_storage import _original_blob
    from .weather_originals import read_weather_blob

    def read(pin, validate):
        if not _digest(pin):
            raise ValueError('original outcome archive identity required')
        guard()
        raw = _original_blob(read_weather_blob(store, pin, MAX_BYTES), pin, maximum=MAX_BYTES)
        value = validate(loads(raw))
        if canonical(value) != raw:
            raise ValueError('canonical outcome original required')
        return value

    checkpoint = read(watermark, validate_checkpoint)
    cutoff = clock(checkpoint['captured_at'])
    if type(count) is not int or checkpoint['count'] != count or cutoff > clock(known_at):
        raise ValueError('public outcome count or knowledge time differs')
    reports = []
    order = []
    previous_bucket = None
    previous_full = False
    legacy = checkpoint['schema'] == LEGACY_CHECKPOINT
    for index, pin in enumerate(checkpoint['pages']):
        page = read(pin, validate_page)['reports']
        if legacy:
            if index + 1 < len(checkpoint['pages']) and len(page) != PAGE_SIZE:
                raise ValueError('only the final legacy outcome page may be partial')
            order.extend(_reference_key(row) for row in page)
        else:
            bucket = _bucket(page[0])
            if (any(_bucket(row) != bucket for row in page)
                    or (bucket == previous_bucket and not previous_full)):
                raise ValueError('outcome page must occupy one ordered UTC partition')
            previous_bucket, previous_full = bucket, len(page) == PAGE_SIZE
            order.extend((bucket, _reference_key(row)) for row in page)
        reports.extend(page)
    keys = [_reference_key(row) for row in reports]
    if (len(reports) != count or order != sorted(order) or len(set(keys)) != count
            or len({row['score_file_sha256'] for row in reports}) != count
            or any(clock(row['assessed_at']) > cutoff for row in reports)):
        raise ValueError('retained outcome references differ from checkpoint')
    return checkpoint, reports


class OutcomeAttachmentUnavailable(ValueError):
    """A score-side refusal before the public state pointer is replaced."""


class OutcomeUpdate:
    """An explicit owner attachment for a single state publication."""

    def __init__(self, reports, *, captured_at, energy_owner=None, thermal_config=None, verification_seconds=None):
        raw, pages = encode_checkpoint(reports, captured_at=captured_at)
        self.watermark = sha256(raw).hexdigest()
        self.count = len(reports)
        self._originals = {**pages, self.watermark: raw}
        self.energy_owner = energy_owner
        self.thermal_config = thermal_config
        self.verification_seconds = verification_seconds

    @property
    def captured_at(self):
        return loads(self._originals[self.watermark])['captured_at']

    def summary(self):
        return dict(outcome_count=self.count, outcome_watermark=self.watermark)

    def report_references(self):
        document = validate_checkpoint(loads(self._originals[self.watermark]))
        return [row for pin in document['pages']
                for row in validate_page(loads(self._originals[pin]))['reports']]

    def prepare(self, store, *, history, known_at, predecessor_reports, lock_stack, guard):
        """Verify originals and hold their existing owner locks to pointer commit."""
        from pathlib import Path
        from time import monotonic

        from openhab_runtime_io import SharedScoreLock
        from .state_storage import read_private_file
        from .weather_originals import encode_input_blob

        document = validate_checkpoint(loads(self._originals[self.watermark]))
        if (any(history[key] != value for key, value in self.summary().items())
                or self.count != document['count']
                or clock(document['captured_at']) > clock(known_at)
                or self._originals.keys() != {self.watermark, *document['pages']}
                or any(sha256(raw).hexdigest() != pin for pin, raw in self._originals.items())):
            raise ValueError('selected outcome checkpoint differs from attachment')
        reports = self.report_references()
        # These exact references already passed the transaction on the
        # locked predecessor. Mutable owner indexes cannot change them.
        trusted = {canonical(report) for report in predecessor_reports}
        reports = [report for report in reports if canonical(report) not in trusted]
        owners = {report['owner'] for report in reports}
        folders = {}
        locks = []
        def verify_config():
            pass

        if 'shared_energy' in owners:
            if self.energy_owner is None:
                raise ValueError('shared energy outcome owner required')
            folder = Path(self.energy_owner) / 'outcomes'
            folders['shared_energy'] = folder
            locks.append(folder / 'worker.lock')
        if 'shared_thermal' in owners:
            if self.thermal_config is None:
                raise ValueError('native thermal outcome owner required')
            config = Path(self.thermal_config)
            original = read_private_file(config, 8192)
            settings = loads(original[0])
            if settings.get('schema') != 'earthship-weathernext-thermal-live-config/v2':
                raise ValueError('selected native thermal outcome owner required')
            folders['shared_thermal'] = Path(settings['evidence_directory']) / 'shared-thermal-outcomes'
            locks.append(Path(settings['shared_lock']))

            def verify_config():
                if read_private_file(config, 8192) != original:
                    raise ValueError('selected native thermal outcome owner changed')

        deadline = None if self.verification_seconds is None else monotonic() + self.verification_seconds

        def check_report():
            guard()
            if deadline is not None and monotonic() >= deadline:
                raise TimeoutError('retained outcome offer verification exceeded its allowance')

        check_report()
        leases = [lock_stack.enter_context(SharedScoreLock(path)) for path in sorted(set(locks))]
        for report in reports:
            read_archived_owner_score(store, folders[report['owner']], report, guard=check_report)
        check_report()

        def verify_owner():
            guard()
            for lease in leases:
                lease.verify()
            verify_config()

        verify_owner()
        blobs = {pin: encode_input_blob(raw) for pin, raw in self._originals.items()}
        return blobs, verify_owner
