"""Publish a prepared issue's shared constituents before its durable descriptor."""
import os
from pathlib import Path
import shutil

from household.codec import loads
from household.state_reader_lease import publication_exclusive
from household.state_storage import (
    MAX_ARCHIVE_BYTES, read_private_file, recover_pending_links, require_private_directory,
)
from household.weather_blob_storage import MAX_BYTES, encode_production_issue
from household.weather_originals import archive_inventory, retain_under_lock


def _sync(directory):
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def retain(state, body, *, maximum_store_bytes, guard):
    from .production_emissions import read_issue
    if type(maximum_store_bytes) is not int or not 1 <= maximum_store_bytes <= MAX_ARCHIVE_BYTES:
        raise ValueError('explicit bounded shared retention budget required')
    location = getattr(state, 'production_issue_blob_store', None)
    if location is None:
        raise ValueError('explicit production issue blob store required')
    shared = Path(location)
    if (not shared.is_absolute() or shared.resolve() != shared or state.root.resolve() != state.root
            or shared == state.root or shared in state.root.parents or state.root in shared.parents):
        raise ValueError('separate resolved production issue and shared stores required')

    pin = body['issue_sha256']
    directory = shared / 'weather-blobs'
    path = state.root / 'production-issues' / (pin + '.json')
    with publication_exclusive(shared, guard=guard) as check:
        if path.exists():
            if read_issue(state, pin).to_dict() != body:
                raise ValueError('retained production issue differs')
            _sync(path.parent)
            _sync(state.root)
            return pin

        if directory.exists():
            require_private_directory(directory)
            recover_pending_links(directory, maximum=MAX_BYTES)

        def read_blob(key):
            check()
            return read_private_file(directory / (key + '.json'), MAX_BYTES)[0]

        descriptor, missing = encode_production_issue(body, read_existing_blob=read_blob)
        additional = sum(map(len, missing.values()))
        used = sum(size for _, size in archive_inventory(shared, reserve=len(missing)))
        if used + additional > maximum_store_bytes:
            raise ValueError('shared state retention budget exhausted')
        if additional and shutil.disk_usage(shared).free < additional + 32 * 1024**2:
            raise ValueError('shared state disk reserve exhausted')
        for key, raw in missing.items():
            check()
            retain_under_lock(directory / (key + '.json'), raw)

        # Persist the blob directory entry and the removal of temporary links
        # before another store can durably reference its contents.
        if directory.exists():
            _sync(directory)
        _sync(shared)
        check()
        state._write(path, loads(descriptor), immutable=True, unnamed=True)
        _sync(path.parent)
        _sync(state.root)
        if read_issue(state, pin).to_dict() != body:
            raise ValueError('production original readback differs')
    return pin
