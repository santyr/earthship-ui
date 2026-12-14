"""Reversible history membership exchange under the existing catalog exclusion."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import os
import shutil
import stat

from .codec import canonical, loads
from .state_history import HISTORY_DISK_RESERVE_BYTES, _digest, _ledger_lock, _sync_directory
from .state_history_catalog import (
    MAX_MEMBERSHIP_PAGE_BYTES, MAX_MEMBERSHIP_STORE_BYTES, MAX_MEMBERSHIP_STORE_PAGES,
    _directory, _read_head,
)
from .state_storage import _write_new, iter_entries, read_private_file, signature

ACTIVE = 'membership'
STANDBY = 'standby-membership'
SCHEMA = 'earthship-history-membership-rollover/v1'
# A recovery intent can contain two full digest-to-byte-count maps.
# A 64-hex key plus JSON delimiters and up to seven digits costs 75 bytes.
# Keep the entire canonical intent bounded, including paths and metadata.
MAX_JOURNAL_BYTES = 16 * 1024**2


def _entry_size(path):
    if path.suffix != '.json' or not _digest(path.stem):
        raise ValueError('unclassified membership rollover entry')
    info = path.lstat()
    if (info.st_mode != (stat.S_IFREG | 0o600) or info.st_uid != os.getuid()
            or info.st_nlink != 1 or not 0 < info.st_size <= MAX_MEMBERSHIP_PAGE_BYTES):
        raise ValueError('private membership rollover entry required')
    return info.st_size


def membership_directory_bytes(path, *, guard):
    """Charge the bounded, stable contents of one membership directory."""
    _directory(path)
    before = signature(path)
    if before[0] != signature(path.parent)[0]:
        raise ValueError('history membership must share the catalog filesystem')
    total = 0
    for index, entry in enumerate(iter_entries(path, maximum=MAX_MEMBERSHIP_STORE_PAGES)):
        # The caller holds the checkpoint lease. Recheck admission between
        # bounded groups of metadata reads and before returning the charge.
        if index % 32 == 0:
            guard()
        total += _entry_size(entry)
    guard()
    if signature(path) != before:
        if path.name == STANDBY:
            raise ValueError('history standby changed during byte accounting')
        raise ValueError('history membership changed during byte accounting')
    return total


def standby_bytes(catalog, *, guard):
    """Charge any retained standby contents under the existing checkpoint lease."""
    path = catalog / STANDBY
    if not path.exists() and not path.is_symlink():
        return 0
    return membership_directory_bytes(path, guard=guard)


def _read_member(path):
    raw, _ = read_private_file(path, MAX_MEMBERSHIP_PAGE_BYTES)
    if sha256(raw).hexdigest() != path.stem:
        raise ValueError('history rollout page bytes differ from their identity')
    return raw


def _inventory(path, *, guard):
    _directory(path)
    before = signature(path)
    rows = {}
    for entry in iter_entries(path, maximum=MAX_MEMBERSHIP_STORE_PAGES):
        guard()
        size = _entry_size(entry)
        if len(_read_member(entry)) != size:
            raise ValueError('history rollout page changed during inventory')
        rows[entry.stem] = size
    if signature(path) != before:
        raise ValueError('history rollout directory changed during inventory')
    return rows


def _record(journal, name, payload):
    raw = canonical(payload)
    if len(raw) > MAX_JOURNAL_BYTES:
        raise ValueError('bounded history rollover journal required')
    _write_new(journal / name, raw)
    _sync_directory(journal)
    return sha256(raw).hexdigest()


def _read(journal, name, *, optional=False):
    try:
        raw, _ = read_private_file(journal / name, MAX_JOURNAL_BYTES)
    except FileNotFoundError:
        if optional:
            return None, None
        raise
    body = loads(raw)
    if canonical(body) != raw:
        raise ValueError('canonical history rollover journal required')
    return body, sha256(raw).hexdigest()


@contextmanager
def _exclusive(catalog, journal, archive, *, verify_owner, guard):
    catalog, journal = _directory(catalog), _directory(journal)
    if (archive.catalog != catalog or journal.is_relative_to(catalog)
            or catalog.is_relative_to(journal) or journal.is_relative_to(archive.directory)
            or archive.directory.is_relative_to(journal) or signature(journal)[0] != signature(catalog)[0]):
        raise ValueError('separate same-filesystem history rollover journal required')
    with _ledger_lock(catalog, exclusive=True, writable=False):
        with _ledger_lock(_directory(catalog / 'checkpoints'), exclusive=True, writable=False):
            guard()
            verify_owner()
            yield catalog, journal


def _identities(catalog):
    return [signature(_directory(catalog / role))[:2] for role in (ACTIVE, STANDBY)]


def _charged(archive, catalog, rows, *, guard, extra=0):
    charged = archive.storage_bytes(catalog / ACTIVE, guard=guard, charge_standby=False)
    if charged + sum(sum(bucket.values()) for bucket in rows) + extra > MAX_MEMBERSHIP_STORE_BYTES:
        raise ValueError('history membership rollover byte budget exhausted')
    if shutil.disk_usage(catalog).free < extra + HISTORY_DISK_RESERVE_BYTES:
        raise ValueError('history membership rollover disk reserve exhausted')


def prepare(catalog, journal, archive, *, verify_owner, guard):
    """Copy just the pages absent from the pack into a fresh standby directory."""
    with _exclusive(catalog, journal, archive, verify_owner=verify_owner, guard=guard) as (catalog, journal):
        if next(journal.iterdir(), None) is not None:
            raise ValueError('new history rollover journal required')
        before = _inventory(catalog / ACTIVE, guard=guard)
        tail = {}
        # Verify the return source already contains every archived original.
        archive.require_loose_membership(catalog / ACTIVE, guard=guard)
        for digest, size in sorted(before.items()):
            guard()
            try:
                raw = archive.read(catalog / ACTIVE, digest)
            except FileNotFoundError:
                tail[digest] = size
            else:
                if len(raw) != size:
                    raise ValueError('history pack and loose page size differ')
        standby = catalog / STANDBY
        standby.mkdir(mode=0o700, exist_ok=True)
        existing = _inventory(standby, guard=guard)
        if not existing.items() <= tail.items():
            raise ValueError('history rollover preparation has foreign standby pages')
        missing = tail.keys() - existing.keys()
        _charged(archive, catalog, (before, existing), guard=guard,
                 extra=sum(tail[key] for key in missing))
        for digest in sorted(missing):
            guard()
            path = catalog / ACTIVE / (digest + '.json')
            _write_new(standby / path.name, _read_member(path))
        _sync_directory(standby)
        _sync_directory(catalog)
        intent = dict(schema=SCHEMA, catalog=str(catalog), generation=_read_head(catalog),
                      identities=_identities(catalog), pack_sha256=archive.manifest_sha256,
                      before=before, tail=tail)
        if _inventory(catalog / ACTIVE, guard=guard) != before or _inventory(standby, guard=guard) != tail:
            raise ValueError('history rollover preimages changed during preparation')
        return _record(journal, 'intent.json', intent)


def _orientation(catalog, intent):
    positions = _identities(catalog)
    if positions == intent['identities']:
        return 'loose'
    if positions == intent['identities'][::-1]:
        return 'packed'
    raise ValueError('history rollover buckets differ from the original identities')


def _intent(catalog, journal, archive, pin):
    intent, actual = _read(journal, 'intent.json')
    if (actual != pin or intent['schema'] != SCHEMA or intent['catalog'] != str(catalog)
            or intent['generation'] != _read_head(catalog) or intent['pack_sha256'] != archive.manifest_sha256):
        raise ValueError('same pinned history rollover intent required')
    return intent


def _exchange(catalog):
    from household_cycle_deploy import _exchange_overrides

    fd = os.open(catalog, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        opened = os.fstat(fd)
        if (opened.st_dev, opened.st_ino) != tuple(signature(catalog)[:2]):
            raise ValueError('same history rollover owner directory required')
        _exchange_overrides(fd, ACTIVE, STANDBY)
        os.fsync(fd)
    finally:
        os.close(fd)


def activate(catalog, journal, archive, *, intent_sha256, verify_owner, guard, hook=lambda phase: None):
    """Swap once, or leave the exact preimages for explicit recovery."""
    with _exclusive(catalog, journal, archive, verify_owner=verify_owner, guard=guard) as (catalog, journal):
        intent = _intent(catalog, journal, archive, intent_sha256)
        marker, _ = _read(journal, 'packed.json', optional=True)
        position = _orientation(catalog, intent)
        if marker is not None and position == 'packed' and marker == {'intent': intent_sha256}:
            return 'packed'
        if marker is not None or position != 'loose':
            raise ValueError('history rollover requires recovery before activation')
        before = _inventory(catalog / ACTIVE, guard=guard)
        tail = _inventory(catalog / STANDBY, guard=guard)
        if before != intent['before'] or tail != intent['tail']:
            raise ValueError('history rollover preimages changed; restage before exchanging')
        archive.verify(guard=guard)
        _charged(archive, catalog, (before, tail), guard=guard)
        verify_owner()
        _exchange(catalog)
        hook('exchanged')
        _record(journal, 'packed.json', {'intent': intent_sha256})
        return 'packed'


def return_to_loose(catalog, journal, archive, *, intent_sha256, verify_owner, guard, hook=lambda phase: None):
    """Restore the original loose bucket and merge every valid post-rollover tail page."""
    with _exclusive(catalog, journal, archive, verify_owner=verify_owner, guard=guard) as (catalog, journal):
        intent = _intent(catalog, journal, archive, intent_sha256)
        marker, _ = _read(journal, 'return.json', optional=True)
        position = _orientation(catalog, intent)
        if position == 'loose':
            archive.require_loose_membership(catalog / ACTIVE, guard=guard)
            rows = _inventory(catalog / ACTIVE, guard=guard)
            if (not intent['before'].items() <= rows.items()
                    or (marker is not None and not marker['merged'].items() <= rows.items())):
                raise ValueError('loose membership return has missing or changed originals')
            if marker is not None and _read(journal, 'loose.json', optional=True)[0] is None:
                _record(journal, 'loose.json', {'intent': intent_sha256})
            return 'loose'
        current = _inventory(catalog / ACTIVE, guard=guard)
        standby = _inventory(catalog / STANDBY, guard=guard)
        if not intent['tail'].items() <= current.items() or not intent['before'].items() <= standby.items():
            raise ValueError('history rollover originals are missing')
        merged = {**current, **intent['before']}
        if any(merged.get(digest) != size for digest, size in standby.items()):
            raise ValueError('foreign history standby page')
        if len(merged) > MAX_MEMBERSHIP_STORE_PAGES:
            raise ValueError('loose membership return exceeds its original page bound')
        decision = {'intent': intent_sha256, 'merged': merged, 'active': current}
        if marker is not None and marker != decision:
            raise ValueError('history return inputs changed; preserve both buckets')
        missing = merged.keys() - standby.keys()
        _charged(archive, catalog, (current, standby), guard=guard, extra=sum(merged[key] for key in missing))
        if marker is None:
            _record(journal, 'return.json', decision)
        for digest in sorted(missing):
            guard()
            source = catalog / ACTIVE / (digest + '.json')
            _write_new(catalog / STANDBY / source.name, _read_member(source))
        _sync_directory(catalog / STANDBY)
        if _inventory(catalog / STANDBY, guard=guard) != merged:
            raise ValueError('complete original membership required before returning')
        verify_owner()
        _exchange(catalog)
        hook('returned')
        _record(journal, 'loose.json', {'intent': intent_sha256})
        return 'loose'
