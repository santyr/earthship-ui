"""Optimistic, read-only calibrated owner inventory within the admitted policy.

The caller may retain the completed byte pages with the returned manifest.
Neither the page hashes nor namespace membership establish collection authority.
"""
from collections import Counter
from hashlib import sha256
import os
from pathlib import Path
import re

from component_household_capacity import (archive_limits, FORECAST_READER_MAX_ENTRIES,
                                          NAMESPACE_RECOVERY_POLICY)
from .codec import canonical, identity
from .state_archive_ownership import CALIBRATED, HASH
from .state_original_hash import original_sha256
from .state_storage import require_private_directory, signature

PAGE_FILES = 256
PAGE_BYTES = 1 << 20
TOTAL_METADATA = 64 << 20


def capture_owner_pages(store, *, archive_policy, guard):
    """Use the owner's byte and entry limits without changing RuntimeFiles limits."""
    if archive_policy != NAMESPACE_RECOVERY_POLICY:
        raise ValueError('explicit calibrated namespace policy required')
    max_entries, max_bytes = archive_limits(archive_policy)
    owner = Path(store)
    if not owner.is_absolute() or owner.resolve() != owner:
        raise ValueError('literal owner required')
    directories = {}
    originals = {}
    counts = Counter()
    total = entries = 0

    def scan(folder, bucket=None):
        nonlocal total, entries
        guard()
        require_private_directory(folder)
        directories[str(folder)] = signature(folder)
        maximum = FORECAST_READER_MAX_ENTRIES if bucket == 'forecasts' else 10000
        with os.scandir(folder) as stream:
            for index, entry in enumerate(stream):
                if index % 64 == 0:
                    guard()
                entries += 1
                if entries > max_entries or (bucket and index >= maximum):
                    raise ValueError('calibrated owner entry limit exceeded')
                path = Path(entry.path)
                if entry.is_dir(follow_symlinks=False):
                    if bucket is not None or entry.name not in CALIBRATED:
                        raise ValueError('unexpected owner directory')
                    scan(path, entry.name)
                elif entry.is_file(follow_symlinks=False):
                    stamp = signature(path)
                    total += stamp[5]
                    if total > max_bytes:
                        raise ValueError('calibrated owner byte limit exceeded')
                    originals[path] = (bucket, stamp)
                else:
                    raise ValueError('regular original required')

    scan(owner)
    pages = []
    metadata_bytes = 0
    paths = sorted(originals)
    for start in range(0, len(paths), PAGE_FILES):
        guard()
        rows = []
        for path in paths[start:start + PAGE_FILES]:
            bucket, stamp = originals[path]
            pin = original_sha256(path, expected_signature=stamp, guard=guard)
            name = str(path)
            known = bucket in CALIBRATED and any(
                re.fullmatch(HASH + re.escape(suffix), path.name) for suffix in CALIBRATED[bucket])
            kind = 'recognized_immutable_archive' if known else 'protected_owner_control_or_unknown'
            counts[kind] += 1
            rows.append(dict(id=identity(dict(path=name, bytes_sha256=pin)), kind='physical_file',
                             path=name, bytes=stamp[5], bytes_sha256=pin, signature=stamp,
                             roles=['owner_inventory_original'], dependencies=[], retain_until=None,
                             owner_relative_path=str(path.relative_to(owner)), owner_classification=kind))
        page = canonical(dict(ordinal=len(pages), objects=rows))
        metadata_bytes += len(page)
        if len(page) > PAGE_BYTES or metadata_bytes > TOTAL_METADATA:
            raise ValueError('owner inventory metadata limit exceeded')
        pages.append(page)
    for i, (path, (_, stamp)) in enumerate(originals.items()):
        if i % 64 == 0:
            guard()
        if signature(path) != stamp:
            raise ValueError('original changed during inventory')
    guard()
    for name, stamp in directories.items():
        if signature(Path(name)) != stamp:
            raise ValueError('owner namespace changed during inventory')
    result = dict(schema='earthship-calibrated-owner-inventory-pages/v1',
                  store=str(owner), archive_policy=archive_policy, directories=directories,
                  entries=entries, total_bytes=total, counts=dict(counts), metadata_bytes=metadata_bytes,
                  pages=[sha256(page).hexdigest() for page in pages], file_inventory_complete=True,
                  semantic_dependencies_qualified=False, live_consumer_inventory_qualified=False,
                  reader_leases_qualified=False, lifecycle_qualified=False, execution_authorized=False,
                  automatic_actuation=False)
    result['inventory_id'] = identity(result)
    return result, tuple(pages)
