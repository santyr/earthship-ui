"""Observation originals under the shared publication lock and aggregate quota.

No pointer, readiness signal, history entry, inference or source selection.
The existing owner must separately qualify and consume a retained preparation.
"""
from pathlib import Path
from hashlib import sha256
import fcntl
import os
import shutil
from .codec import canonical, loads, identity
from .state_fields import clock, DIGEST
from .state_storage import MAX_ARCHIVE_BYTES, recover_pending_links
from .observation_update import PreparedObservationUpdate
from .weather_originals import (MAX_ORIGINAL, encode_input_blob, archive_size,
    retain_under_lock, _read_input_blob, read_weather_blob_for_retention, weather_blob_signature_for_retention)
from household_observation import _directory

SCHEMA = 'earthship-retained-observation-update/v1'
FIELDS = set('schema update_id blob_sha256 blob_signature retained_at receipt_id'.split())
DISK_RESERVE = 32 * 1024**2


def _reference(value, update=None):
    if (not isinstance(value, dict) or set(value) != FIELDS or value['schema'] != SCHEMA
            or len(canonical(value)) > 4096
            or value['receipt_id'] != identity({k:v for k,v in value.items() if k != 'receipt_id'})):
        raise ValueError('closed original observation retention receipt required')
    for name in ('update_id', 'blob_sha256'):
        if not isinstance(value[name], str) or not DIGEST.fullmatch(value[name]):
            raise ValueError('original observation retention identity required')
    signature = value['blob_signature']
    if (not isinstance(signature, list) or len(signature) != 5
            or any(type(v) is not int or v < 0 for v in signature)):
        raise ValueError('original observation blob signature required')
    retained = clock(value['retained_at'])
    if max(signature[-2:]) > int(retained.timestamp() * 1_000_000_000):
        raise ValueError('observation blob changed after retention receipt')
    if update is not None:
        original = update.to_dict()
        if (value['update_id'] != original['update_id']
                or value['blob_sha256'] != sha256(update.content).hexdigest()
                or clock(original['prepared_at']) > retained):
            raise ValueError('original observation retention bytes or clocks differ')
    return loads(canonical(value))


def retain_observation_update(update, *, store, clock_now, guard, maximum_store_bytes=16*1024**2):
    """Retain exact originals first; a returned receipt proves local custody only."""
    if not isinstance(update, PreparedObservationUpdate):
        raise ValueError('immutable observation preparation required')
    if type(maximum_store_bytes) is not int or not 1 <= maximum_store_bytes <= MAX_ARCHIVE_BYTES:
        raise ValueError('bounded shared state retention budget required')
    update = PreparedObservationUpdate(update.content)
    original = update.to_dict()
    def check():
        guard()
        if clock(clock_now().isoformat()) < clock(original['prepared_at']):
            raise ValueError('observation retention cannot precede preparation')
    check()
    encoded = encode_input_blob(update.content)
    pin = sha256(update.content).hexdigest()
    root = Path(store)
    root.mkdir(mode=0o700, parents=True, exist_ok=True); _directory(root)
    blobs = root/'weather-blobs'
    blobs.mkdir(mode=0o700, exist_ok=True); _directory(blobs)
    fd = os.open(root/'publication.lock', os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX|fcntl.LOCK_NB); check()
        recover_pending_links(blobs, maximum=MAX_ORIGINAL)
        target = blobs/(pin+'.json')
        try: old = read_weather_blob_for_retention(root,pin,MAX_ORIGINAL)
        except FileNotFoundError: old = None
        if old is not None and old != encoded:
            raise ValueError('immutable observation blob differs')
        additional = len(encoded) if old is None else 0
        used = archive_size(root,reserve=int(old is None))
        if used + additional > maximum_store_bytes:
            raise ValueError('shared state retention budget exhausted; retain originals')
        if additional and shutil.disk_usage(root).free < 2*additional + DISK_RESERVE:
            raise ValueError('observation retention disk reserve exhausted')
        check(); retain_under_lock(target, encoded); check()
        if read_weather_blob_for_retention(root,pin,MAX_ORIGINAL) != encoded:
            raise ValueError('observation retention readback differs')
        reference = dict(schema=SCHEMA, update_id=original['update_id'], blob_sha256=pin,
            blob_signature=weather_blob_signature_for_retention(root,pin), retained_at=clock_now().isoformat())
        reference['receipt_id'] = identity(reference)
        result = _reference(reference, update); check()
        if (weather_blob_signature_for_retention(root,pin) != result['blob_signature']
                or read_weather_blob_for_retention(root,pin,MAX_ORIGINAL) != encoded):
            raise ValueError('observation original changed before custody return')
        return result
    finally:
        os.close(fd)


def read_observation_update(store, reference, *, guard=lambda:None):
    """Read actual private bytes and replay originals; no continuing lease follows."""
    guard(); reference = _reference(reference)
    raw = _read_input_blob(store, reference)
    update = PreparedObservationUpdate(raw)
    _reference(reference, update); guard()
    # A caller guard can reveal a changed selection, but cannot replace bytes
    # during original decoding without the final file/signature check noticing.
    if _read_input_blob(store, reference) != raw:
        raise ValueError('observation original changed during replay')
    return update
