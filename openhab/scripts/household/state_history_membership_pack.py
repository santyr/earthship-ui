"""Read exact history membership bytes from explicitly pinned private archive packs."""
from bisect import bisect_left
from collections import OrderedDict
from hashlib import sha256
from itertools import islice
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from . import state_history_catalog
from .codec import canonical, loads
from .state_fields import DIGEST
from .state_storage import (
    MAX_OBJECTS, _write_new, iter_entries, read_private_file, require_private_directory, signature,
)
from .weather_blob_pack import MANIFEST as PACK_MANIFEST, MAX_OBJECTS_PER_PACK, WeatherBlobPack, write_pack
from .weather_originals import encode_input_blob

SCHEMA = 'earthship-household-history-membership-pack/v1'
ROTATION_SCHEMA = 'earthship-household-history-membership-pack/v2'
RETURN_SCHEMA = 'earthship-household-history-membership-return/v1'
MANIFEST = 'MEMBERSHIP.json'
# The membership writer fills one pointer range per 512 pages. The
# weather custody list is a different manifest with a different limit.
MAX_MEMBERSHIP_PACKS = (
    state_history_catalog.MAX_MEMBERSHIP_STORE_PAGES + MAX_OBJECTS_PER_PACK - 1
) // MAX_OBJECTS_PER_PACK
MAX_RETAINED_ARCHIVES = 63
MAX_MANIFEST_BYTES = 128 * 1024
MAX_OPEN_PACKS = 2


def _digest(value):
    return isinstance(value, str) and DIGEST.fullmatch(value) is not None


def _private_path(value):
    path = Path(value)
    if not path.is_absolute() or path.resolve(strict=True) != path:
        raise ValueError('literal private membership archive path required')
    require_private_directory(path)
    return path


class HistoryMembershipPack:
    """Find a digest without scanning packs or consulting mutable loose originals."""

    def __init__(self, directory, *, catalog, manifest_sha256, _allow_return=True):
        self.directory = _private_path(directory)
        self.catalog = _private_path(catalog)
        if (self.directory == self.catalog or self.catalog in self.directory.parents
                or self.directory in self.catalog.parents):
            raise ValueError('membership archive must be outside the source catalog')
        self._manifest = self.directory / MANIFEST
        self._manifest_signature = signature(self._manifest)
        raw, _ = read_private_file(self._manifest, MAX_MANIFEST_BYTES)
        self.manifest_sha256 = manifest_sha256
        if sha256(raw).hexdigest() != manifest_sha256:
            raise ValueError('pinned history membership archive manifest required')
        value = loads(raw)
        self._return_head = None
        self._return_reader = None
        if isinstance(value, dict) and value.get('schema') == RETURN_SCHEMA:
            if not _allow_return or canonical(value) != raw:
                raise ValueError('standalone canonical membership return required')
            self._load_return(value)
            self._require_manifest()
            return
        rotated = isinstance(value, dict) and value.get('schema') == ROTATION_SCHEMA
        fields = {'schema', 'catalog', 'packs', 'collection_authorized'}
        if rotated:
            fields.add('retained')
        if (not isinstance(value, dict) or canonical(value) != raw
                or set(value) != fields or value['schema'] not in (SCHEMA, ROTATION_SCHEMA)
                or value['catalog'] != str(self.catalog)
                or value['collection_authorized'] is not False
                or not isinstance(value['packs'], list)
                or not 1 <= len(value['packs']) <= MAX_MEMBERSHIP_PACKS):
            raise ValueError('closed history membership archive manifest required')

        self.retained = ()
        if rotated:
            rows = value['retained']
            if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_RETAINED_ARCHIVES:
                raise ValueError('bounded retained membership archives required')
            paths = {self.directory}
            retained = []
            for row in rows:
                if (not isinstance(row, dict) or set(row) != {'directory', 'sha256'}
                        or not isinstance(row['directory'], str) or not _digest(row['sha256'])):
                    raise ValueError('pinned retained membership archive required')
                path = _private_path(row['directory'])
                if any(path.is_relative_to(other) or other.is_relative_to(path) for other in paths):
                    raise ValueError('distinct retained membership archive directories required')
                paths.add(path)
                retained.append((path, row['sha256']))
            self.retained = tuple(retained)

        count = 0
        previous = ''
        self._ranges = []
        self._rows = []
        for ordinal, row in enumerate(value['packs']):
            if (not isinstance(row, dict)
                    or set(row) != {'directory', 'manifest_sha256', 'first', 'last', 'objects'}
                    or row['directory'] != f'pack-{ordinal:03d}'
                    or not all(_digest(row[name]) for name in ('manifest_sha256', 'first', 'last'))
                    or not previous < row['first'] <= row['last']
                    or type(row['objects']) is not int or not 1 <= row['objects'] <= MAX_OBJECTS_PER_PACK):
                raise ValueError('ordered disjoint history membership pack ranges required')
            self._ranges.append(row['last'])
            self._rows.append(row)
            previous = row['last']
            count += row['objects']
        if count > state_history_catalog.MAX_MEMBERSHIP_STORE_PAGES:
            raise ValueError('bounded history membership archive required')
        self._opened = OrderedDict()
        self._require_manifest()

    @property
    def custody_head(self):
        """Identify the physical archive lineage charged by this selection."""
        return self if self._return_head is None else self._return_head

    def _load_return(self, value):
        if (set(value) != {'schema', 'catalog', 'head', 'reader', 'collection_authorized'}
                or value['catalog'] != str(self.catalog) or value['collection_authorized'] is not False):
            raise ValueError('closed membership return manifest required')
        refs = []
        for role in ('head', 'reader'):
            ref = value[role]
            if (not isinstance(ref, dict) or set(ref) != {'directory', 'sha256'}
                    or not isinstance(ref['directory'], str) or not _digest(ref['sha256'])):
                raise ValueError('pinned membership return archive required')
            path = _private_path(ref['directory'])
            if path.is_relative_to(self.directory) or self.directory.is_relative_to(path):
                raise ValueError('separate membership return manifest directory required')
            refs.append((path, ref['sha256']))
        head = HistoryMembershipPack(refs[0][0], catalog=self.catalog, manifest_sha256=refs[0][1], _allow_return=False)
        if not head.retained or refs[1] != head.retained[-1] or any(
                path.is_relative_to(self.directory) or self.directory.is_relative_to(path) for path, _ in head.retained):
            raise ValueError('membership return requires the exact immediate predecessor')
        reader = HistoryMembershipPack(refs[1][0], catalog=self.catalog, manifest_sha256=refs[1][1], _allow_return=False)
        if reader.retained != head.retained[:-1]:
            raise ValueError('membership return predecessor ancestry differs')
        self.retained = head.retained
        self._return_head = head
        self._return_reader = reader

    def _require_manifest(self):
        if signature(self._manifest) != self._manifest_signature:
            raise ValueError('history membership archive manifest changed')

    def _pack(self, index):
        pack = self._opened.pop(index, None)
        if pack is None:
            row = self._rows[index]
            pack = WeatherBlobPack(
                self.directory / row['directory'], manifest_sha256=row['manifest_sha256'],
            )
            objects = pack._manifest['objects']
            if len(objects) != row['objects'] or min(objects) != row['first'] or max(objects) != row['last']:
                raise ValueError('history membership pack range differs from its payload')
        self._opened[index] = pack
        if len(self._opened) > MAX_OPEN_PACKS:
            self._opened.popitem(last=False)
        return pack

    def require_loose_membership(self, directory, *, guard):
        """Refuse a loose-only return until every packed original is present there."""
        from .state_history_catalog import MAX_MEMBERSHIP_PAGE_BYTES

        if Path(directory) != self.catalog / 'membership':
            raise ValueError('original history membership namespace required')
        self._require_manifest()
        if self._return_reader is not None:
            self._return_reader.require_loose_membership(directory, guard=guard)
            self._require_manifest()
            return
        for index in range(len(self._rows)):
            guard()
            for ordinal, digest in enumerate(self._pack(index)._manifest['objects']):
                if ordinal % 32 == 0:
                    guard()
                raw, _ = read_private_file(Path(directory)/(digest+'.json'), MAX_MEMBERSHIP_PAGE_BYTES)
                if sha256(raw).hexdigest() != digest:
                    raise ValueError('loose membership return differs from its original identity')
        self._require_manifest()

    def verify(self, *, guard):
        self._require_manifest()
        if self._return_reader is not None:
            self._return_head.require_successor_of(self._return_reader, guard=guard)
            self._return_head.verify(guard=guard)
            self._return_reader.verify(guard=guard)
            self._require_manifest()
            return
        for index in range(len(self._rows)):
            guard()
            self._pack(index).verify(guard=guard)
        self._require_manifest()

    def _own_bytes(self, *, guard):
        self._require_manifest()
        if self.directory.stat().st_dev != self.catalog.stat().st_dev:
            raise ValueError('membership archive must share the catalog filesystem')
        total = self._manifest_signature[5]
        for index in range(len(self._rows)):
            guard()
            pack = self._pack(index)
            pack._with_data(lambda _fd: None)
            total += pack._manifest_signature[5] + pack._data_signature[5]
        self._require_manifest()
        return total

    def storage_bytes(self, directory, *, guard, charge_standby=True):
        """Charge the current and retained pack payloads and indexes exactly once."""
        if Path(directory) != self.catalog / 'membership':
            raise ValueError('original history membership namespace required')
        if self._return_head is not None:
            self._require_manifest()
            if self.directory.stat().st_dev != self.catalog.stat().st_dev:
                raise ValueError('membership return must share the catalog filesystem')
            total = self._return_head.storage_bytes(directory, guard=guard, charge_standby=charge_standby)
            self._require_manifest()
            return total + self._manifest_signature[5]
        total = self._own_bytes(guard=guard)
        for ordinal, (path, pin) in enumerate(self.retained):
            guard()
            retained = HistoryMembershipPack(path, catalog=self.catalog, manifest_sha256=pin, _allow_return=False)
            if retained.retained != self.retained[:ordinal]:
                raise ValueError('retained membership archive ancestry differs')
            total += retained._own_bytes(guard=guard)
        if charge_standby:
            from .state_history_membership_rollover import standby_bytes
            total += standby_bytes(self.catalog, guard=guard)
        return total

    def read(self, directory, digest):
        from .state_history_catalog import MAX_MEMBERSHIP_PAGE_BYTES

        if Path(directory) != self.catalog / 'membership' or not _digest(digest):
            raise ValueError('original history membership namespace and identity required')
        self._require_manifest()
        if self._return_reader is not None:
            value = self._return_reader.read(directory, digest)
            self._require_manifest()
            return value
        index = bisect_left(self._ranges, digest)
        if index == len(self._ranges) or digest < self._rows[index]['first']:
            raise FileNotFoundError('membership page absent from the pinned archive')
        raw = self._pack(index)._read_member(digest, decode=True)
        if not 0 < len(raw) <= MAX_MEMBERSHIP_PAGE_BYTES or sha256(raw).hexdigest() != digest:
            raise ValueError('packed history membership page differs from its identity')
        self._require_manifest()
        return raw

    def membership_identities(self, *, guard):
        self._require_manifest()
        if self._return_reader is not None:
            identities = self._return_reader.membership_identities(guard=guard)
            self._require_manifest()
            return identities
        identities = set()
        for index in range(len(self._rows)):
            guard()
            identities.update(self._pack(index)._manifest['objects'])
        self._require_manifest()
        return identities

    def require_successor_of(self, previous, *, guard):
        """Prove that a prepared archive covers and retains its exact predecessor."""
        if (self._return_head is not None or previous._return_head is not None or previous.catalog != self.catalog
                or self.retained != (*previous.retained, (previous.directory, previous.manifest_sha256))):
            raise ValueError('membership rotation must retain the exact predecessor lineage')
        if not previous.membership_identities(guard=guard) <= self.membership_identities(guard=guard):
            raise ValueError('membership rotation omits predecessor pages')

    def require_handoff_from(self, previous, *, guard):
        """Bind a return to the actual successor, or continue its retained lineage."""
        if self.catalog != previous.catalog:
            raise ValueError('membership handoff must preserve the catalog')
        head = previous.custody_head
        head_pin = (head.directory, head.manifest_sha256)
        if self._return_head is not None:
            if head is not previous or (self._return_head.directory, self._return_head.manifest_sha256) != head_pin:
                raise ValueError('membership return must start from its exact successor')
            head.require_successor_of(self._return_reader, guard=guard)
        elif previous is head or (self.directory, self.manifest_sha256) != head_pin:
            self.require_successor_of(head, guard=guard)


def write_membership_return(successor, *, output, guard):
    """Seal a predecessor reader while continuing to charge the selected successor."""
    from .state_history_catalog import MAX_MEMBERSHIP_STORE_BYTES
    from .state_history_membership_rollover import membership_directory_bytes

    if successor is not successor.custody_head or not successor.retained:
        raise ValueError('a selected rotated membership archive is required')
    output = Path(output)
    if output.parent != _private_path(output.parent) or any(
            output.is_relative_to(path) or path.is_relative_to(output)
            for path in (successor.catalog, successor.directory, *(path for path, _ in successor.retained))):
        raise ValueError('separate membership return destination required')
    path, pin = successor.retained[-1]
    previous = HistoryMembershipPack(path, catalog=successor.catalog, manifest_sha256=pin, _allow_return=False)
    successor.require_successor_of(previous, guard=guard)
    directory = successor.catalog / 'membership'
    successor.require_loose_membership(directory, guard=guard)
    raw = canonical(dict(schema=RETURN_SCHEMA, catalog=str(successor.catalog), collection_authorized=False,
                         head=dict(directory=str(successor.directory), sha256=successor.manifest_sha256),
                         reader=dict(directory=str(path), sha256=pin)))
    charged = successor.storage_bytes(directory, guard=guard) + membership_directory_bytes(directory, guard=guard)
    if charged + len(raw) > MAX_MEMBERSHIP_STORE_BYTES:
        raise ValueError('membership return exceeds the retained archive budget')
    output.mkdir(mode=0o700)
    _write_new(output / MANIFEST, raw)
    return dict(manifest_sha256=sha256(raw).hexdigest(), charged_bytes=charged+len(raw))


def write_membership_archive(catalog, *, output, guard, previous=None):
    """Seal a private archive of the pages required by a stable checkpoint inventory."""
    from .state_history_catalog import (
        CHECKPOINT_SCHEMA, MAX_CHECKPOINT_BYTES, MAX_MEMBERSHIP_PAGE_BYTES,
        MAX_MEMBERSHIP_STORE_BYTES,
        _checkpoint, _membership_page, _read_head,
    )

    catalog = _private_path(catalog)
    output = Path(output)
    parent = _private_path(output.parent)
    if (output.parent != parent or output == catalog
            or catalog in output.parents or output in catalog.parents):
        raise ValueError('private archive destination must be outside the source catalog')
    checkpoints = _private_path(catalog / 'checkpoints')
    membership = _private_path(catalog / 'membership')
    retained = ()
    previous_bytes = 0
    if previous is not None:
        from .state_history_membership_rollover import membership_directory_bytes, standby_bytes

        previous = previous.custody_head
        if previous.catalog != catalog:
            raise ValueError('membership rotation must use the same catalog')
        retained = (*previous.retained, (previous.directory, previous.manifest_sha256))
        if len(retained) > MAX_RETAINED_ARCHIVES or any(
                output.is_relative_to(path) or path.is_relative_to(output) for path, _ in retained):
            raise ValueError('bounded distinct membership archive rotation destination required')
        previous_bytes = previous.storage_bytes(membership, guard=guard, charge_standby=False)
        previous_bytes += membership_directory_bytes(membership, guard=guard) + standby_bytes(catalog, guard=guard)
    selected = _read_head(catalog)
    checkpoint_signature = signature(checkpoints)
    output.mkdir(mode=0o700)
    preserved = output / 'checkpoints'
    preserved.mkdir(mode=0o700)
    pages = {}
    checkpoint_count = 0

    for path in iter_entries(checkpoints, maximum=MAX_OBJECTS):
        guard()
        if path.name == 'ledger.lock':
            continue
        if path.suffix != '.json' or not _digest(path.stem):
            raise ValueError('unclassified retained history checkpoint')
        checkpoint = _checkpoint(catalog, path.stem)
        raw, _ = read_private_file(path, MAX_CHECKPOINT_BYTES)
        if sha256(raw).hexdigest() != path.stem or loads(raw) != checkpoint:
            raise ValueError('retained history checkpoint changed during capture')
        _write_new(preserved / path.name, raw)
        checkpoint_count += 1
        if checkpoint['schema'] == CHECKPOINT_SCHEMA:
            for prefix, digest in checkpoint['pages'].items():
                existing = pages.setdefault(digest, prefix)
                if existing != prefix or len(pages) > state_history_catalog.MAX_MEMBERSHIP_STORE_PAGES:
                    raise ValueError('bounded and consistently routed membership pages required')
    if not pages or signature(checkpoints) != checkpoint_signature or _read_head(catalog) != selected:
        raise ValueError('stable nonempty history membership capture required')
    if previous is not None and not previous.membership_identities(guard=guard) <= pages.keys():
        raise ValueError('membership rotation omits predecessor pages')

    if len(pages) > MAX_MEMBERSHIP_PACKS * MAX_OBJECTS_PER_PACK:
        raise ValueError('membership pack count exceeds archive reader capacity')
    manifests = []
    ordered = iter(sorted(pages))
    original_bytes = packed_bytes = index_bytes = 0
    while batch := tuple(islice(ordered, MAX_OBJECTS_PER_PACK)):
        guard()
        destination = output / f'pack-{len(manifests):03d}'
        with TemporaryDirectory(prefix='.encoding-', dir=output) as encoded:
            originals = []
            encoded_bytes = 0
            for digest in batch:
                guard()
                loose = membership / (digest + '.json')
                _membership_page(membership, pages[digest], digest)
                raw, _ = read_private_file(loose, MAX_MEMBERSHIP_PAGE_BYTES)
                if sha256(raw).hexdigest() != digest:
                    raise ValueError('history membership original changed during capture')
                original_bytes += len(raw)
                stored = encode_input_blob(raw)
                encoded_bytes += len(stored)
                if (original_bytes > MAX_MEMBERSHIP_STORE_BYTES
                        or previous_bytes + packed_bytes + index_bytes + encoded_bytes > MAX_MEMBERSHIP_STORE_BYTES):
                    raise ValueError('history membership archive byte budget exhausted')
                path = Path(encoded) / loose.name
                # This is a scratch encoding, never a recovery input. Close it
                # before write_pack reopens and verifies every pinned byte.
                # Only checkpoint copies and sealed outputs require fdatasync.
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
                with os.fdopen(fd, 'wb') as stream:
                    if stream.write(stored) != len(stored):
                        raise OSError('incomplete temporary history encoding')
                originals.append(dict(path=str(path), bytes_sha256=sha256(stored).hexdigest()))
            packed = write_pack(originals, directory=destination, guard=guard)
        WeatherBlobPack(destination, manifest_sha256=packed['manifest_sha256']).verify(guard=guard)
        manifests.append(dict(directory=destination.name, manifest_sha256=packed['manifest_sha256'],
                              first=batch[0], last=batch[-1], objects=len(batch)))
        packed_bytes += packed['bytes']
        index_bytes += signature(destination / PACK_MANIFEST)[5]
    if _read_head(catalog) != selected or signature(checkpoints) != checkpoint_signature:
        raise ValueError('history catalog rotated during archive preparation')
    guard()
    manifest = dict(schema=SCHEMA, catalog=str(catalog), packs=manifests, collection_authorized=False)
    if retained:
        manifest.update(schema=ROTATION_SCHEMA,
                        retained=[dict(directory=str(path), sha256=pin) for path, pin in retained])
    raw = canonical(manifest)
    if len(raw) > MAX_MANIFEST_BYTES:
        raise ValueError('bounded history membership archive manifest required')
    if packed_bytes + index_bytes + len(raw) + previous_bytes > MAX_MEMBERSHIP_STORE_BYTES:
        raise ValueError('history membership archive byte budget exhausted')
    _write_new(output / MANIFEST, raw)
    return dict(catalog_sha256=selected, manifest_sha256=sha256(raw).hexdigest(),
                checkpoints=checkpoint_count, pages=len(pages), packs=len(manifests),
                original_bytes=original_bytes, packed_bytes=packed_bytes, collection_authorized=False)
