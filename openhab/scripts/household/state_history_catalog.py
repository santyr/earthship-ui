"""Durable selection of an active household history ledger and its retained ancestors."""

from contextlib import ExitStack, contextmanager
from hashlib import sha256
from itertools import groupby
from pathlib import Path
from tempfile import NamedTemporaryFile
import os
import shutil

from .codec import canonical, loads
from .state_history import (
    HISTORY_DISK_RESERVE_BYTES, MAX_HISTORY_PROFILE_OBJECTS, HistoryStore, _digest, _ledger_lock,
    _sync_directory, append_segmented_action_event, append_segmented_facts, read_segmented_as_known,
)
from .state_storage import entries, iter_entries, read_private_file, require_private_directory


SCHEMA = 'earthship-household-history-catalog/v1'
MAX_CATALOG_BYTES = 128 * 1024
LEGACY_CHECKPOINT_SCHEMA = 'earthship-household-history-checkpoint/v1'
CHECKPOINT_SCHEMA = 'earthship-household-history-checkpoint/v2'
MAX_CHECKPOINT_BYTES = 24 * 1024
MAX_MEMBERSHIP_PAGE_BYTES = MAX_HISTORY_PROFILE_OBJECTS * 67 + 16
# HOME's three-segment catalog starts with an unsegmented ledger. Each
# successor adds immutable prefix versions to the same membership directory.
# One new fact can introduce one new prefix page. Keep the per-checkpoint
# member count and individual ledger limits unchanged across rollover.
MEMBERSHIP_SEGMENT_BUDGET = 2
MAX_MEMBERSHIP_STORE_BYTES = MEMBERSHIP_SEGMENT_BUDGET * 256 * 1024**2
MAX_MEMBERSHIP_STORE_PAGES = MEMBERSHIP_SEGMENT_BUDGET * MAX_HISTORY_PROFILE_OBJECTS
MEMBERSHIP_PREFIXES = frozenset(format(i, '02x') for i in range(256))


def _read(path, maximum):
    raw, _ = read_private_file(path, maximum)
    value = loads(raw)
    if canonical(value) != raw:
        raise ValueError('canonical history catalog metadata required')
    return value, raw


def _directory(path):
    path = Path(path)
    if not path.is_absolute():
        raise ValueError('absolute history ledger or catalog directory required')
    require_private_directory(path)
    return path


def _history(value):
    if (not isinstance(value, dict)
            or set(value) != {'event_count', 'event_watermark', 'outcome_count', 'outcome_watermark'}
            or type(value['event_count']) is not int or value['event_count'] < 0
            or not _digest(value['event_watermark'])
            or type(value['outcome_count']) is not int or value['outcome_count'] != 0
            or value['outcome_watermark'] is not None):
        raise ValueError('exact history ledger references required')
    return value


def _read_head(root):
    try:
        head, _ = _read(root / 'current.json', 4096)
    except FileNotFoundError:
        return None
    if not isinstance(head, dict) or set(head) != {'catalog_sha256'} or not _digest(head['catalog_sha256']):
        raise ValueError('invalid history catalog selection')
    return head['catalog_sha256']


def _validate_selection(value, max_segments):
    if (type(max_segments) is not int or max_segments < 1 or not isinstance(value, dict)
            or set(value) != {'schema', 'previous', 'active', 'retained'} or value['schema'] != SCHEMA
            or (value['previous'] is not None and not _digest(value['previous']))
            or not isinstance(value['retained'], list) or len(value['retained']) >= max_segments):
        raise ValueError('bounded history catalog selection required')
    directories = {_directory(value['active'])}
    for row in value['retained']:
        if not isinstance(row, dict) or set(row) != {'directory', 'history'}:
            raise ValueError('exact retained ledger reference required')
        directory = _directory(row['directory'])
        if directory in directories:
            raise ValueError('duplicate history ledger in selection')
        directories.add(directory)
        _history(row['history'])
    return value


def _read_selection(root, digest, max_segments):
    if not _digest(digest):
        raise ValueError('history catalog identity required')
    value, raw = _read(root / 'generations' / (digest + '.json'), MAX_CATALOG_BYTES)
    if sha256(raw).hexdigest() != digest:
        raise ValueError('history catalog receipt differs from its identity')
    return _validate_selection(value, max_segments)


def _replace(path, raw, guard, *, sync_directory=True):
    """Publish complete bytes and synchronize the owning directory."""
    with NamedTemporaryFile(dir=path.parent, prefix='.catalog-', delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()
            guard()
            os.replace(temporary, path)
            if sync_directory:
                _sync_directory(path.parent)
        finally:
            temporary.unlink(missing_ok=True)


def _select(root, digest, expected, guard):
    def before_publish():
        guard()
        if _read_head(root) != expected:
            raise ValueError('history catalog selection changed before publication')

    entries(root, reserve=1)
    _replace(root / 'current.json', canonical({'catalog_sha256': digest}), before_publish)


def _lease_ledger(stack, directory, expected, guard, *, empty=False):
    guard()
    reader = HistoryStore(directory, read_only=True)
    stack.enter_context(reader._lock(exclusive=False))
    db = stack.enter_context(reader._connection())
    db.execute('BEGIN')
    history = reader._references(db)
    if expected is not None and history != expected:
        raise ValueError('history ledger differs from catalog reference')
    if empty and (history['event_count'] or next(reader.originals.iterdir(), None) is not None):
        raise ValueError('active history ledger is not empty')
    guard()
    return history


@contextmanager
def open_history_catalog(root, *, max_segments, guard, for_write=False):
    """Hold selection stable through one complete owner operation."""
    root = _directory(root)
    _directory(root / 'generations')
    with _ledger_lock(root, exclusive=False, writable=False):
        guard()
        digest = _read_head(root)
        selection = _read_selection(root, digest, max_segments)
        if for_write:
            # A stopped publisher may have replaced the head before its directory sync.
            _sync_directory(root)
        guard()
        yield digest, selection


def publish_history_catalog(root, *, active, expected, previous_history, max_segments, guard):
    """Initialize a catalog or move the writer to a prepared, empty ledger."""
    root = _directory(root)
    active = _directory(active)
    if root == active:
        raise ValueError('history catalog and active ledger require distinct directories')

    with _ledger_lock(root, exclusive=True, writable=True), ExitStack() as leases:
        guard()
        current = _read_head(root)
        if expected is None:
            if previous_history is not None:
                raise ValueError('initial selection cannot have retained history')
            selection = dict(schema=SCHEMA, previous=None, active=str(active), retained=[])
        else:
            earlier = _read_selection(root, expected, max_segments)
            selection = dict(schema=SCHEMA, previous=expected, active=str(active),
                             retained=[*earlier['retained'], dict(directory=earlier['active'],
                                                                   history=_history(previous_history))])
        _validate_selection(selection, max_segments)
        raw = canonical(selection)
        digest = sha256(raw).hexdigest()
        if len(raw) > MAX_CATALOG_BYTES or current not in (expected, digest):
            raise ValueError('history catalog selection changed or exceeds its bound')
        for row in selection['retained']:
            if Path(row['directory']) == root:
                raise ValueError('history catalog cannot also be a retained ledger')
            _lease_ledger(leases, row['directory'], row['history'], guard)
        _lease_ledger(leases, active, None, guard, empty=expected is not None and current != digest)
        if current == digest:
            _read_selection(root, digest, max_segments)
            # A crash after replacing current.json may precede its directory sync.
            _sync_directory(root)
            return digest

        generations = root / 'generations'
        if expected is None:
            generations.mkdir(mode=0o700, exist_ok=True)
            _sync_directory(root)
        _directory(generations)
        generation = generations / (digest + '.json')
        try:
            _read_selection(root, digest, max_segments)
        except FileNotFoundError:
            entries(generations, reserve=1)
            _replace(generation, raw, guard)
        _sync_directory(generations)
        _select(root, digest, expected, guard)
        return digest


def reverse_empty_history_catalog(root, *, expected, max_segments, guard):
    """Restore the exact previous writer selection before the new ledger has any originals."""
    root = _directory(root)
    with _ledger_lock(root, exclusive=True, writable=False), ExitStack() as leases:
        guard()
        _directory(root / 'generations')
        selected = _read_selection(root, expected, max_segments)
        previous_digest = selected['previous']
        previous = _read_selection(root, previous_digest, max_segments)
        current = _read_head(root)
        if current not in (expected, previous_digest):
            raise ValueError('history catalog selection changed before reversal')
        ancestors = selected['retained']
        if (not ancestors or ancestors[:-1] != previous['retained']
                or ancestors[-1]['directory'] != previous['active']):
            raise ValueError('history reversal differs from the exact previous selection')
        _lease_ledger(leases, selected['active'], None, guard, empty=True)
        if _has_checkpoint_evidence(root, expected, guard):
            raise ValueError('history catalog generation has retained checkpoint evidence')
        if current == previous_digest:
            for row in previous['retained']:
                _lease_ledger(leases, row['directory'], row['history'], guard)
            _sync_directory(root)
            return previous_digest

        for row in ancestors:
            _lease_ledger(leases, row['directory'], row['history'], guard)
        _select(root, previous_digest, expected, guard)
        return previous_digest


def _checkpoint_generation(root, digest):
    directory = root / 'checkpoint-generations'
    try:
        _directory(directory)
        value, _ = _read(directory / (digest + '.json'), 4096)
    except FileNotFoundError:
        return False
    if value != {'catalog_sha256': digest}:
        raise ValueError('history checkpoint generation fence differs')
    return True


def _protect_checkpoint_generation(root, digest, guard):
    directory = root / 'checkpoint-generations'
    directory.mkdir(mode=0o700, exist_ok=True)
    _directory(directory)
    _sync_directory(root)
    if not _checkpoint_generation(root, digest):
        entries(directory, reserve=1)
        _replace(directory / (digest + '.json'), canonical({'catalog_sha256': digest}), guard)
    _sync_directory(directory)


def _has_checkpoint_evidence(root, digest, guard):
    if _checkpoint_generation(root, digest):
        return True
    try:
        directory = _directory(root / 'checkpoints')
    except FileNotFoundError:
        return False
    # Older receipts have no fence. Fall back to the bounded immutable inventory
    # during reversal, so losing a fence cannot hide an existing checkpoint.
    for path in iter_entries(directory):
        guard()
        if path.name == 'ledger.lock' or path.name.startswith('.catalog-'):
            continue
        if path.suffix != '.json' or not _digest(path.stem):
            raise ValueError('unclassified history checkpoint evidence')
        if _checkpoint(root, path.stem)['catalog_sha256'] == digest:
            return True
    return False


def _checkpoint(root, watermark):
    if not _digest(watermark):
        raise ValueError('history checkpoint identity required')
    directory = _directory(root / 'checkpoints')
    value, raw = _read(directory / (watermark + '.json'), MAX_CHECKPOINT_BYTES)
    base = {'schema', 'catalog_sha256', 'active_history'}
    if (sha256(raw).hexdigest() != watermark or not isinstance(value, dict)
            or not _digest(value.get('catalog_sha256'))):
        raise ValueError('history checkpoint differs from its identity')
    schema = value.get('schema')
    if schema == CHECKPOINT_SCHEMA:
        pages = value.get('pages')
        if (set(value) != base | {'pages'} or not isinstance(pages, dict) or set(pages) - MEMBERSHIP_PREFIXES
                or any(not _digest(digest) for digest in pages.values())
                or len(set(pages.values())) != len(pages)):
            raise ValueError('bounded history checkpoint membership required')
    elif schema != LEGACY_CHECKPOINT_SCHEMA or set(value) != base:
        raise ValueError('unsupported history checkpoint schema')
    _history(value['active_history'])
    return value


def _checkpoint_segments(root, watermark, max_segments, guard):
    _directory(root / 'generations')
    guard()
    value = _checkpoint(root, watermark)
    selected = _read_selection(root, value['catalog_sha256'], max_segments)
    if not selected['retained']:
        raise ValueError('segmented history checkpoint requires retained ancestors')
    guard()
    return value, [*selected['retained'], dict(directory=selected['active'], history=value['active_history'])]


def read_history_checkpoint(root, watermark, *, max_segments, guard):
    """Resolve published history identity to its original segment watermarks."""
    return _checkpoint_segments(_directory(root), watermark, max_segments, guard)[1]


def history_membership_capacity(root, *, max_segments, guard, membership_pack=None):
    """Report current loose and retained storage charges under the writer's leases."""
    from .state_history_membership_rollover import _entry_size, standby_bytes

    root = _directory(root)
    with open_history_catalog(root, max_segments=max_segments, guard=guard) as (generation, _):
        checkpoints = _directory(root / 'checkpoints')
        with _ledger_lock(checkpoints, exclusive=False, writable=False):
            directory = _directory(root / 'membership')
            count = loose = 0
            for path in iter_entries(directory, maximum=MAX_MEMBERSHIP_STORE_PAGES):
                if count % 128 == 0:
                    guard()
                count += 1
                loose += _entry_size(path)
            standby = standby_bytes(root, guard=guard)
            if standby and membership_pack is None:
                raise ValueError('history standby accounting requires the pinned membership archive')
            packed = 0 if membership_pack is None else membership_pack.storage_bytes(
                directory, guard=guard, charge_standby=False,
            )
            free = shutil.disk_usage(directory).free
            guard()
    charged = loose + packed + standby
    return dict(
        schema='earthship-household-history-membership-capacity/v2',
        catalog_sha256=generation,
        membership=dict(pages=count, maximum_pages=MAX_MEMBERSHIP_STORE_PAGES,
                        remaining_pages=MAX_MEMBERSHIP_STORE_PAGES-count, loose_bytes=loose,
                        standby_bytes=standby, packed_bytes=packed, charged_bytes=charged,
                        maximum_bytes=MAX_MEMBERSHIP_STORE_BYTES,
                        remaining_bytes=max(0, MAX_MEMBERSHIP_STORE_BYTES-charged)),
        filesystem=dict(free_bytes=free, reserve_bytes=HISTORY_DISK_RESERVE_BYTES),
    )


def _membership_page(directory, prefix, digest, *, membership_pack=None):
    try:
        page, raw = _read(directory / (digest + '.json'), MAX_MEMBERSHIP_PAGE_BYTES)
    except FileNotFoundError:
        if membership_pack is None:
            raise
        raw = membership_pack.read(directory, digest)
        page = loads(raw)
        if canonical(page) != raw:
            raise ValueError('canonical history catalog metadata required')
    value = page.get('ids') if isinstance(page, dict) else None
    if (not isinstance(page, dict) or sha256(raw).hexdigest() != digest or set(page) != {'ids'} or not isinstance(value, list)
            or not 1 <= len(value) <= MAX_HISTORY_PROFILE_OBJECTS
            or any(not _digest(identifier) or not identifier.startswith(prefix) for identifier in value)
            or any(left >= right for left, right in zip(value, value[1:]))):
        raise ValueError('history membership page differs from its identity')
    return value


def _membership_documents(identifiers):
    documents = {}
    for prefix, members in groupby(identifiers, key=lambda identifier: identifier[:2]):
        raw = canonical({'ids': list(members)})
        documents[prefix] = (sha256(raw).hexdigest(), raw)
    return documents


def _publish_membership(root, documents, guard, *, membership_pack=None):
    directory = root / 'membership'
    directory.mkdir(mode=0o700, exist_ok=True)
    _directory(directory)
    _sync_directory(root)
    candidates = documents.items()
    if membership_pack is not None:
        # Archive ranges are by digest. Visit each range once with bounded open packs.
        candidates = sorted(candidates, key=lambda item: item[1][0])
    new_pages = {}
    for index, (prefix, (digest, raw)) in enumerate(candidates):
        if index % 32 == 0:
            guard()
        try:
            _membership_page(directory, prefix, digest, membership_pack=membership_pack)
        except FileNotFoundError:
            new_pages[digest] = raw
    if new_pages:
        pending_bytes = sum(map(len, new_pages.values()))
        used_bytes = (
            0 if membership_pack is None else membership_pack.storage_bytes(directory, guard=guard)
        )
        for index, path in enumerate(iter_entries(directory, reserve=len(new_pages),
                                                  maximum=MAX_MEMBERSHIP_STORE_PAGES)):
            if index % 256 == 0:
                guard()
            used_bytes += path.stat(follow_symlinks=False).st_size
        if used_bytes + pending_bytes > MAX_MEMBERSHIP_STORE_BYTES:
            raise ValueError('history checkpoint membership budget exhausted')
        if shutil.disk_usage(directory).free < pending_bytes + HISTORY_DISK_RESERVE_BYTES:
            raise ValueError('history checkpoint membership disk reserve exhausted')
        for digest, raw in new_pages.items():
            _replace(directory / (digest + '.json'), raw, guard, sync_directory=False)
    _sync_directory(directory)


def read_history_checkpoint_as_known(root, watermark, *, max_segments, keys, as_of, known_at,
                                     policy=None, guard, membership_pack=None):
    """Replay exact checkpoint membership, with an explicitly pinned archive if supplied."""
    root = _directory(root)
    value, segments = _checkpoint_segments(root, watermark, max_segments, guard)
    membership = None
    if value['schema'] == CHECKPOINT_SCHEMA:
        directory = _directory(root / 'membership')
        count = value['active_history']['event_count']
        if count > MAX_HISTORY_PROFILE_OBJECTS:
            raise ValueError('bounded history membership count required')
        identifiers = set()
        pages = value['pages'].items()
        if membership_pack is not None:
            pages = sorted(pages, key=lambda item: item[1])
        for prefix, digest in pages:
            guard()
            identifiers.update(_membership_page(directory, prefix, digest, membership_pack=membership_pack))
            if len(identifiers) > count:
                raise ValueError('history membership differs from its bound count')
        if len(identifiers) != count:
            raise ValueError('history membership differs from its bound count')
        membership = frozenset(identifiers)
    return read_segmented_as_known(segments, max_segments=max_segments, keys=keys, as_of=as_of,
                                   known_at=known_at, policy=policy, guard=guard, last_membership=membership)


class CatalogHistoryWriter:
    """Snapshot history writer scoped to one catalog lease and owner operation."""

    def __init__(self, root, digest, selection, max_segments, guard, membership_pack=None):
        self._root = root
        self._digest = digest
        self._selection = selection
        self._max_segments = max_segments
        self._membership_pack = membership_pack
        self._guard = guard
        self._active = None
        self._closed = False
        self._append_guard = None
        self._retained_verified = False

    @property
    def emits_checkpoints(self):
        return bool(self._selection['retained'])

    def _check(self):
        if self._closed:
            raise ValueError('history catalog writer lease expired')
        self._guard()
        if self._append_guard is not None:
            self._append_guard()

    def _store(self):
        self._check()
        if self._active is None:
            self._active = HistoryStore(self._selection['active'])
        return self._active

    def append_facts(self, facts, *, guard):
        self._append_guard = guard
        self._retained_verified = False
        active = self._store()
        retained = self._selection['retained']
        if not retained:
            return active.append_facts(facts, guard=self._check)
        if facts == []:
            self._verify_retained()
        ids = append_segmented_facts(facts, active=active, retained=retained,
                                     max_segments=self._max_segments, guard=self._check)
        self._retained_verified = True
        return ids

    def append_action_event(self, event, *, guard, source_original=None):
        self._append_guard = guard
        self._retained_verified = False
        active = self._store()
        retained = self._selection['retained']
        if not retained:
            return active.append_action_event(event, guard=self._check, source_original=source_original)
        identifier = append_segmented_action_event(event, active=active, retained=retained,
                                                   max_segments=self._max_segments, guard=self._check,
                                                   source_original=source_original)
        self._retained_verified = True
        return identifier

    def append_action_originals(self, actions, *, guard):
        """Validate a closed batch before writing. A retry reuses any linked originals."""
        from .state_history import _action_record

        if not isinstance(actions, (tuple, list)) or not 1 <= len(actions) <= 32:
            raise ValueError('bounded action original batch required')
        self._append_guard = guard
        validated = []
        total = 0
        ids = set()
        for pair in actions:
            self._check()
            if not isinstance(pair, (tuple, list)) or len(pair) != 2:
                raise ValueError('action event and exact source pair required')
            event, source = pair
            (value, identifier, _, _), raw = _action_record(event, source)
            if raw is None or identifier in ids:
                raise ValueError('unique action event and private original required')
            total += len(raw)
            if total > 2 * 1024**2:
                raise ValueError('action original batch byte limit exceeded')
            ids.add(identifier)
            validated.append((value, identifier, loads(raw)))

        remaining = set(ids)
        for event, identifier, source in validated:
            if event['supersedes_event_id'] in remaining:
                raise ValueError('action correction precedes its original in the batch')
            remaining.remove(identifier)

        return tuple(self.append_action_event(event, guard=guard, source_original=source)
                     for event, _, source in validated)

    def _verify_retained(self):
        with ExitStack() as leases:
            for row in self._selection['retained']:
                _lease_ledger(leases, row['directory'], row['history'], self._check)

    def references(self):
        store = self._store()
        retained = self._selection['retained']
        if not retained:
            active = store.references()
            self._check()
            return active
        if not self._retained_verified:
            self._verify_retained()
        active, identifiers = store.checkpoint_membership(guard=self._check)

        directory = self._root / 'checkpoints'
        directory.mkdir(mode=0o700, exist_ok=True)
        _directory(directory)
        _sync_directory(self._root)
        documents = _membership_documents(identifiers)
        value = dict(schema=CHECKPOINT_SCHEMA, catalog_sha256=self._digest, active_history=active,
                     pages={prefix: digest for prefix, (digest, _) in documents.items()})
        raw = canonical(value)
        watermark = sha256(raw).hexdigest()
        with _ledger_lock(directory, exclusive=True, writable=True):
            self._check()
            try:
                _checkpoint(self._root, watermark)
            except FileNotFoundError:
                entries(directory, reserve=1)
                new_checkpoint = True
            else:
                new_checkpoint = False
            _publish_membership(self._root, documents, self._check, membership_pack=self._membership_pack)
            _protect_checkpoint_generation(self._root, self._digest, self._check)
            if new_checkpoint:
                _replace(directory / (watermark + '.json'), raw, self._check)
            _sync_directory(directory)
        self._check()
        return dict(active, event_count=active['event_count'] + sum(row['history']['event_count']
                    for row in retained), event_watermark=watermark)


@contextmanager
def catalog_history_writer(root, *, max_segments, guard, membership_pack=None):
    """Bind history through state and OpenHAB publication by the existing owner."""
    root = _directory(root)
    if membership_pack is not None and membership_pack.catalog != root:
        raise ValueError('history membership archive belongs to a different catalog')
    with open_history_catalog(root, max_segments=max_segments, guard=guard, for_write=True) as (digest, value):
        writer = CatalogHistoryWriter(root, digest, value, max_segments, guard, membership_pack)
        try:
            yield writer
        finally:
            writer._closed = True


def history_writer(selection):
    """Adapt an explicit catalog lease or the existing flat-ledger directory."""
    return selection if isinstance(selection, CatalogHistoryWriter) else HistoryStore(selection)
