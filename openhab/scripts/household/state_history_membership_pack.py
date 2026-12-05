"""Read exact history membership bytes from explicitly pinned private archive packs."""
from bisect import bisect_left
from collections import OrderedDict
from hashlib import sha256
from pathlib import Path

from .codec import canonical, loads
from .state_fields import DIGEST
from .state_storage import read_private_file, require_private_directory, signature
from .weather_blob_pack import MAX_CUSTODY_PACKS, MAX_OBJECTS_PER_PACK, WeatherBlobPack

SCHEMA = 'earthship-household-history-membership-pack/v1'
MANIFEST = 'MEMBERSHIP.json'
MAX_MANIFEST_BYTES = 32 * 1024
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

    def __init__(self, directory, *, catalog, manifest_sha256):
        from .state_history_catalog import MAX_MEMBERSHIP_STORE_PAGES

        self.directory = _private_path(directory)
        self.catalog = _private_path(catalog)
        if (self.directory == self.catalog or self.catalog in self.directory.parents
                or self.directory in self.catalog.parents):
            raise ValueError('membership archive must be outside the source catalog')
        self._manifest = self.directory / MANIFEST
        self._manifest_signature = signature(self._manifest)
        raw, _ = read_private_file(self._manifest, MAX_MANIFEST_BYTES)
        if sha256(raw).hexdigest() != manifest_sha256:
            raise ValueError('pinned history membership archive manifest required')
        value = loads(raw)
        if (not isinstance(value, dict) or canonical(value) != raw
                or set(value) != {'schema', 'catalog', 'packs', 'collection_authorized'}
                or value['schema'] != SCHEMA or value['catalog'] != str(self.catalog)
                or value['collection_authorized'] is not False
                or not isinstance(value['packs'], list)
                or not 1 <= len(value['packs']) <= MAX_CUSTODY_PACKS):
            raise ValueError('closed history membership archive manifest required')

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
        if count > MAX_MEMBERSHIP_STORE_PAGES:
            raise ValueError('bounded history membership archive required')
        self._opened = OrderedDict()
        self._require_manifest()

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

    def storage_bytes(self, directory, *, guard):
        """Charge the pinned pack payload and indexes to the writer's byte budget."""
        if Path(directory) != self.catalog / 'membership':
            raise ValueError('original history membership namespace required')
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

    def read(self, directory, digest):
        from .state_history_catalog import MAX_MEMBERSHIP_PAGE_BYTES

        if Path(directory) != self.catalog / 'membership' or not _digest(digest):
            raise ValueError('original history membership namespace and identity required')
        self._require_manifest()
        index = bisect_left(self._ranges, digest)
        if index == len(self._ranges) or digest < self._rows[index]['first']:
            raise FileNotFoundError('membership page absent from the pinned archive')
        raw = self._pack(index)._read_member(digest, decode=True)
        if not 0 < len(raw) <= MAX_MEMBERSHIP_PAGE_BYTES or sha256(raw).hexdigest() != digest:
            raise ValueError('packed history membership page differs from its identity')
        self._require_manifest()
        return raw
