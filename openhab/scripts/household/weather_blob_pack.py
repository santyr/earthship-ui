"""Bounded private packing of already retained weather-blob originals."""

from collections import OrderedDict
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import os
import stat

from .codec import canonical, identity, loads
from .state_fields import DIGEST
from .state_storage import entries, read_private_file, require_private_directory, signature, _write_new, _discard_private_cache
from .weather_blob_storage import MAX_BYTES as MAX_FILE, _original_blob


SCHEMA = 'earthship-private-weather-blob-pack/v1'
MAX_OBJECTS_PER_PACK = 512
MAX_PACK_BYTES = 64 * 1024**2
MANIFEST = 'PACK.json'
DATA = 'originals.pack'
CUSTODY_SCHEMA = 'earthship-private-packed-blob-custody/v1'
MAX_CUSTODY_PACKS = 64
CUSTODY_INDEX_SCHEMA = 'earthship-private-packed-blob-index/v1'
MAX_CUSTODY_PARTITIONS = 128
# Keep the index cap independent of the immutable weather wrapper/proof limit.
MAX_ROUTED_BLOBS = 245760
MAX_CUSTODY_INDEX_BYTES = 18 * 1024**2
MAX_OPEN_PARTITIONS = 2


def _pin(value):
    return isinstance(value, str) and DIGEST.fullmatch(value) is not None


def _literal(value):
    path = Path(value)
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError('literal private pack path required')
    return path


def _digest(raw):
    return sha256(raw).hexdigest()


def _descriptor_signature(value):
    return tuple(value[index] for index in (0, 1, 2, 5, 6, 7))


def _descriptor_info(info):
    return [info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns]


def write_pack(originals, *, directory, guard=lambda: None):
    """Seal a private pack from explicit preserved source paths and byte pins."""
    if not isinstance(originals, (list, tuple)) or not 1 <= len(originals) <= MAX_OBJECTS_PER_PACK:
        raise ValueError('bounded explicit weather originals required')
    directory = _literal(directory)
    sources = {}
    for item in originals:
        if not isinstance(item, dict) or set(item) != {'path', 'bytes_sha256'}:
            raise ValueError('closed weather source reference required')
        original = _literal(item['path'])
        blob_id = original.stem
        if (original.suffix != '.json' or not _pin(blob_id) or
                not _pin(item['bytes_sha256']) or blob_id in sources or
                directory in original.parents):
            raise ValueError('unique literal source weather blob required')
        require_private_directory(original.parent)
        sources[blob_id] = (original, item['bytes_sha256'], signature(original))
    expected_total = sum(row[2][5] for row in sources.values())
    if not 1 <= expected_total <= MAX_PACK_BYTES or any(
            not 1 <= row[2][5] <= MAX_FILE for row in sources.values()):
        raise ValueError('bounded original weather pack bytes required')
    guard()
    directory.mkdir(mode=0o700)
    rows = {}
    digest = sha256()
    offset = 0
    fd = os.open(directory/DATA, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        for blob_id, (path, expected_pin, original_signature) in sorted(sources.items()):
            guard()
            raw, descriptor = read_private_file(path, MAX_FILE)
            if (_descriptor_signature(original_signature) != tuple(descriptor) or
                    signature(path) != original_signature or len(raw) != original_signature[5] or
                    _digest(raw) != expected_pin):
                raise ValueError('same retained weather blob bytes required')
            _original_blob(raw, blob_id)
            stream.write(raw)
            digest.update(raw)
            rows[blob_id] = dict(start=offset, bytes=len(raw), bytes_sha256=expected_pin)
            offset += len(raw)
        stream.flush()
        os.fdatasync(stream.fileno())
        packed_signature = _descriptor_info(os.fstat(stream.fileno()))
        _discard_private_cache(stream.fileno())
    if offset != expected_total:
        raise ValueError('same complete private weather pack bytes required')
    result = dict(schema=SCHEMA, bytes=offset, bytes_sha256=digest.hexdigest(),
                  objects=rows, collection_authorized=False)
    result['pack_id'] = identity(result)
    guard()
    if signature(directory/DATA) != packed_signature:
        raise ValueError('private pack changed before sealing')
    for path, _, expected in sources.values():
        if signature(path) != expected:
            raise ValueError('weather source changed at private pack boundary')
    raw = canonical(result)
    _write_new(directory/MANIFEST, raw)
    return dict(pack_id=result['pack_id'], manifest_sha256=_digest(raw),
                objects=len(rows), bytes=offset)


class WeatherBlobPack:
    """Read one explicitly pinned pack without opening any loose original."""

    def __init__(self, directory, *, manifest_sha256):
        self.directory = _literal(directory)
        require_private_directory(self.directory)
        if {item.name for item in entries(self.directory, maximum=2)} != {MANIFEST, DATA}:
            raise ValueError('complete private weather pack required')
        manifest_path = self.directory/MANIFEST
        before = signature(manifest_path)
        raw, descriptor = read_private_file(manifest_path, MAX_FILE)
        if (signature(manifest_path) != before or _descriptor_signature(before) != tuple(descriptor) or
                _digest(raw) != manifest_sha256):
            raise ValueError('same pinned private weather pack manifest required')
        value = loads(raw)
        if (not isinstance(value, dict) or
                set(value) != {'schema', 'bytes', 'bytes_sha256', 'objects', 'collection_authorized', 'pack_id'} or
                value['schema'] != SCHEMA or value['collection_authorized'] is not False or
                value['pack_id'] != identity({key: item for key, item in value.items() if key != 'pack_id'}) or
                canonical(value) != raw or type(value['bytes']) is not int or
                not 1 <= value['bytes'] <= MAX_PACK_BYTES or not _pin(value['bytes_sha256'])):
            raise ValueError('closed private weather pack manifest required')
        rows = value['objects']
        if not isinstance(rows, dict) or not 1 <= len(rows) <= MAX_OBJECTS_PER_PACK:
            raise ValueError('bounded complete weather pack index required')
        offset = 0
        for blob_id, row in sorted(rows.items()):
            if (not _pin(blob_id) or not isinstance(row, dict) or set(row) != {'start', 'bytes', 'bytes_sha256'} or
                    type(row['start']) is not int or row['start'] != offset or type(row['bytes']) is not int or
                    not 1 <= row['bytes'] <= MAX_FILE or not _pin(row['bytes_sha256'])):
                raise ValueError('contiguous bounded weather pack index required')
            offset += row['bytes']
        self._data_path = self.directory/DATA
        self._data_signature = signature(self._data_path)
        if offset != value['bytes'] or self._data_signature[5] != offset:
            raise ValueError('complete private weather pack byte count required')
        self._manifest = value
        self._manifest_signature = before

    def _read(self, fd, start, size):
        view = bytearray(size)
        offset = 0
        while offset < size:
            read = os.preadv(fd, [memoryview(view)[offset:]], start + offset)
            if not read:
                raise ValueError('incomplete private weather pack bytes')
            offset += read
        return bytes(view)

    def _with_data(self, reader):
        fd = os.open(self._data_path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            before = os.fstat(fd)
            actual = _descriptor_info(before)
            if (actual != self._data_signature or not stat.S_ISREG(before.st_mode) or
                    before.st_uid != os.getuid() or before.st_nlink != 1 or stat.S_IMODE(before.st_mode) != 0o600):
                raise ValueError('same private weather pack descriptor required')
            value = reader(fd)
            if (_descriptor_info(os.fstat(fd)) != actual or signature(self._data_path) != self._data_signature or
                    signature(self.directory/MANIFEST) != self._manifest_signature):
                raise ValueError('private weather pack changed during read')
            return value
        finally:
            os.close(fd)

    def read(self, blob_id):
        return self._read_member(blob_id, decode=False)

    def _read_member(self, blob_id, *, decode):
        if not _pin(blob_id) or blob_id not in self._manifest['objects']:
            raise FileNotFoundError('weather blob absent from private pack')
        row = self._manifest['objects'][blob_id]

        def read_original(fd):
            raw = self._read(fd, row['start'], row['bytes'])
            if _digest(raw) != row['bytes_sha256']:
                raise ValueError('private weather pack member bytes differ')
            original = _original_blob(raw, blob_id)
            return original if decode else raw

        return self._with_data(read_original)

    def verify(self, *, guard=lambda: None):
        def read_all(fd):
            digest = sha256()
            for blob_id, row in self._manifest['objects'].items():
                guard()
                raw = self._read(fd, row['start'], row['bytes'])
                if _digest(raw) != row['bytes_sha256']:
                    raise ValueError('private weather pack member bytes differ')
                _original_blob(raw, blob_id)
                digest.update(raw)
            if digest.hexdigest() != self._manifest['bytes_sha256']:
                raise ValueError('private weather pack bytes differ')
            _discard_private_cache(fd)
            return True

        return self._with_data(read_all)


class PackedWeatherBlobCustody:
    """Read a historical reference from an explicitly pinned private custody proof."""

    def __init__(self, path, *, custody_sha256):
        self._path = _literal(path)
        require_private_directory(self._path.parent)
        self._signature = signature(self._path)
        raw, descriptor = read_private_file(self._path, MAX_FILE)
        if (_digest(raw) != custody_sha256 or signature(self._path) != self._signature or
                _descriptor_signature(self._signature) != tuple(descriptor)):
            raise ValueError('same pinned private pack custody proof required')
        value = loads(raw)
        if (canonical(value) != raw or not isinstance(value, dict) or
                set(value) != {'schema', 'inventory', 'inventory_manifest_sha256', 'original_store',
                               'packs', 'bindings', 'collection_authorized', 'custody_id'} or
                value['schema'] != CUSTODY_SCHEMA or value['collection_authorized'] is not False or
                not _pin(value['inventory']) or not _pin(value['inventory_manifest_sha256']) or
                value['custody_id'] != identity({key: item for key, item in value.items() if key != 'custody_id'}) or
                not isinstance(value['packs'], list) or not 1 <= len(value['packs']) <= MAX_CUSTODY_PACKS or
                not isinstance(value['bindings'], dict)):
            raise ValueError('closed bounded private pack custody required')
        self._original_store = _literal(value['original_store'])
        self._packs = {}
        self._bindings = {}
        for item in value['packs']:
            if (not isinstance(item, dict) or
                    set(item) != {'directory', 'pack_id', 'manifest_sha256', 'objects', 'bytes', 'manifest_bytes'} or
                    not _pin(item['pack_id']) or item['pack_id'] in self._packs or not _pin(item['manifest_sha256'])):
                raise ValueError('unique explicit custody pack required')
            pack = WeatherBlobPack(item['directory'], manifest_sha256=item['manifest_sha256'])
            objects = pack._manifest['objects']
            if (item['pack_id'] != pack._manifest['pack_id'] or type(item['objects']) is not int or
                    len(objects) != item['objects'] or type(item['bytes']) is not int or
                    pack._manifest['bytes'] != item['bytes'] or type(item['manifest_bytes']) is not int or
                    pack._manifest_signature[5] != item['manifest_bytes']):
                raise ValueError('same pinned and complete custody pack required')
            for blob_id, row in objects.items():
                binding = value['bindings'].get(blob_id)
                if (blob_id in self._bindings or not isinstance(binding, dict) or
                        set(binding) != {'path', 'original_signature', 'bytes_sha256', 'pack_id', 'pack_manifest_sha256'} or
                        binding['path'] != 'weather-blobs/' + blob_id + '.json' or
                        binding['pack_id'] != item['pack_id'] or
                        binding['pack_manifest_sha256'] != item['manifest_sha256'] or
                        binding['bytes_sha256'] != row['bytes_sha256'] or
                        not isinstance(binding['original_signature'], list) or
                        len(binding['original_signature']) != 8 or
                        any(type(n) is not int or n < 0 for n in binding['original_signature']) or
                        binding['original_signature'][5] != row['bytes']):
                    raise ValueError('complete unique historical blob custody binding required')
                original = binding['original_signature']
                self._bindings[blob_id] = (item['pack_id'], original)
            self._packs[item['pack_id']] = pack
        if len(self._bindings) != len(value['bindings']) or signature(self._path) != self._signature:
            raise ValueError('same exact private custody coverage required')

    def covers(self, store, blob_id):
        """Check membership without treating a changed archive as a miss."""
        if _literal(store) != self._original_store:
            raise ValueError('same historical weather namespace required')
        if signature(self._path) != self._signature:
            raise ValueError('private pack custody proof changed during read')
        return blob_id in self._bindings

    def read_wrapper(self, store, blob_id):
        """Read the original wrapper for a content-addressed capsule member."""
        if not self.covers(store, blob_id):
            raise FileNotFoundError('weather blob absent from private custody')
        pack_id, _ = self._bindings[blob_id]
        raw = self._packs[pack_id].read(blob_id)
        if signature(self._path) != self._signature:
            raise ValueError('private pack custody proof changed during read')
        return raw

    def input_signature(self, store, blob_id):
        """Return the attested loose-file signature for a covered original."""
        if not self.covers(store, blob_id):
            raise FileNotFoundError('weather blob absent from private custody')
        pack_id, original_signature = self._bindings[blob_id]
        self._packs[pack_id]._with_data(lambda _fd: None)
        if signature(self._path) != self._signature:
            raise ValueError('private pack custody proof changed during read')
        return [original_signature[i] for i in (0, 1, 5, 6, 7)]

    def original_metadata(self, store, blob_id):
        if not self.covers(store, blob_id):
            raise FileNotFoundError('weather blob absent from private custody')
        pack_id, original_signature = self._bindings[blob_id]
        pack = self._packs[pack_id]
        pack._with_data(lambda _fd: None)
        if signature(self._path) != self._signature:
            raise ValueError('private pack custody proof changed during read')
        row = pack._manifest['objects'][blob_id]
        return dict(signature=original_signature.copy(),bytes_sha256=row['bytes_sha256'],pack_id=pack_id,
                    carrier=(pack._manifest_signature.copy(),pack._data_signature.copy()))

    def read_input(self, store, reference):
        """Return original decoded bytes for the exact unchanged inode-bound receipt."""
        if not isinstance(reference, dict) or not _pin(reference.get('blob_sha256')):
            raise ValueError('original retained blob identity required')
        blob_id = reference['blob_sha256']
        if not self.covers(store, blob_id):
            raise FileNotFoundError('weather blob absent from private custody')
        pack_id, original_signature = self._bindings[blob_id]
        expected_signature = [original_signature[i] for i in (0, 1, 5, 6, 7)]
        supplied_signature = reference.get('blob_signature')
        if (not isinstance(supplied_signature, list) or any(type(n) is not int for n in supplied_signature) or
                supplied_signature != expected_signature):
            raise ValueError('same historical weather input signature required')
        result = self._packs[pack_id]._read_member(blob_id, decode=True)
        if signature(self._path) != self._signature:
            raise ValueError('private pack custody proof changed during read')
        return result


def write_custody_index(partitions, *, original_store, output, guard=lambda: None):
    """Seal one closed routing table from independently pinned custody proofs."""
    if (not isinstance(partitions, (list, tuple))
            or not 1 <= len(partitions) <= MAX_CUSTODY_PARTITIONS):
        raise ValueError('bounded explicit custody partitions required')
    original_store = _literal(original_store)
    output = _literal(output)
    require_private_directory(output.parent)
    selected = tuple(_partition_reference(row) for row in partitions)
    routes, bindings = {}, {}
    for ordinal, (path, pin) in enumerate(selected):
        guard()
        if path in bindings:
            raise ValueError('unique custody partition path required')
        reader = PackedWeatherBlobCustody(path, custody_sha256=pin)
        if reader._original_store != original_store:
            raise ValueError('same historical weather namespace required')
        if len(reader._bindings) + len(routes) > MAX_ROUTED_BLOBS:
            raise ValueError('bounded packed weather routing table required')
        for blob_id in reader._bindings:
            if blob_id in routes:
                raise ValueError('weather original occurs in multiple custody partitions')
            routes[blob_id] = ordinal
        bindings[path] = reader._signature
    body = dict(schema=CUSTODY_INDEX_SCHEMA, original_store=str(original_store),
                partitions=[dict(path=str(path),sha256=pin) for path,pin in selected],
                routes=routes, collection_authorized=False)
    body['index_id'] = identity(body)
    raw = canonical(body)
    guard()
    if len(raw) > MAX_CUSTODY_INDEX_BYTES:
        raise ValueError('bounded packed weather routing table bytes required')
    if any(signature(path) != before for path, before in bindings.items()):
        raise ValueError('custody partition changed during routing table seal')
    _write_new(output, raw)
    return dict(index_id=body['index_id'], index_sha256=_digest(raw),
                partitions=len(selected), originals=len(routes))


def _partition_reference(reference):
    if (not isinstance(reference, dict) or set(reference) != {'path', 'sha256'}
            or not isinstance(reference['path'], str) or not _pin(reference['sha256'])):
        raise ValueError('closed pinned custody partition required')
    return _literal(reference['path']), reference['sha256']


class PackedWeatherBlobIndex:
    """Read explicitly routed originals while keeping at most two proofs loaded."""

    def __init__(self, path, *, index_sha256):
        self._path = _literal(path)
        require_private_directory(self._path.parent)
        self._signature = signature(self._path)
        raw, descriptor = read_private_file(self._path, MAX_CUSTODY_INDEX_BYTES)
        if (_digest(raw) != index_sha256 or
                _descriptor_signature(self._signature) != tuple(descriptor)):
            raise ValueError('same pinned private weather routing table required')
        body = loads(raw)
        if (not isinstance(body, dict) or canonical(body) != raw
                or set(body) != {'schema', 'original_store', 'partitions', 'routes',
                                 'collection_authorized', 'index_id'}
                or body['schema'] != CUSTODY_INDEX_SCHEMA
                or body['collection_authorized'] is not False
                or body['index_id'] != identity({key: value for key, value in body.items() if key != 'index_id'})
                or not isinstance(body['partitions'], list)
                or not 1 <= len(body['partitions']) <= MAX_CUSTODY_PARTITIONS
                or not isinstance(body['routes'], dict)
                or not 1 <= len(body['routes']) <= MAX_ROUTED_BLOBS):
            raise ValueError('closed bounded private weather routing table required')
        self._store = _literal(body['original_store'])
        self._partitions = tuple(_partition_reference(row) for row in body['partitions'])
        if len({path for path, _ in self._partitions}) != len(self._partitions):
            raise ValueError('unique custody partition path required')
        self._routes = body['routes']
        counts = dict.fromkeys(range(len(self._partitions)), 0)
        for blob_id, ordinal in self._routes.items():
            if not _pin(blob_id) or type(ordinal) is not int or ordinal not in counts:
                raise ValueError('valid weather original partition required')
            counts[ordinal] += 1
        if not all(counts.values()):
            raise ValueError('every custody partition must route originals')
        self._counts = counts
        self._opened = OrderedDict()
        self._partition_signatures = {}
        self._storage_files = None
        self._check_index()

    def _check_index(self):
        if signature(self._path) != self._signature:
            raise ValueError('private weather routing table changed during read')

    def covers(self, store, blob_id):
        if _literal(store) != self._store:
            raise ValueError('same historical weather namespace required')
        self._check_index()
        return blob_id in self._routes

    @contextmanager
    def _select(self, store, blob_id):
        if not self.covers(store, blob_id):
            raise FileNotFoundError('weather blob absent from private routing table')
        ordinal = self._routes[blob_id]
        reader = self._opened.get(ordinal)
        if reader is None:
            if len(self._opened) >= MAX_OPEN_PARTITIONS:
                self._opened.popitem(last=False)
            path, pin = self._partitions[ordinal]
            reader = PackedWeatherBlobCustody(path, custody_sha256=pin)
            if self._partition_signatures.setdefault(ordinal, reader._signature) != reader._signature:
                raise ValueError('private custody partition changed after eviction')
            if (reader._original_store != self._store
                    or len(reader._bindings) != self._counts[ordinal]
                    or any(self._routes.get(key) != ordinal for key in reader._bindings)):
                raise ValueError('complete weather original routes must match custody partition')
            self._opened[ordinal] = reader
        self._opened.move_to_end(ordinal)
        yield reader
        self._check_index()

    def read_wrapper(self, store, blob_id):
        with self._select(store, blob_id) as reader:
            return reader.read_wrapper(store, blob_id)

    def input_signature(self, store, blob_id):
        with self._select(store, blob_id) as reader:
            return reader.input_signature(store, blob_id)

    def read_input(self, store, reference):
        if not isinstance(reference, dict) or not _pin(reference.get('blob_sha256')):
            raise ValueError('original retained blob identity required')
        with self._select(store, reference['blob_sha256']) as reader:
            return reader.read_input(store, reference)

    def original_metadata(self, store, blob_id):
        with self._select(store, blob_id) as reader:
            return reader.original_metadata(store, blob_id)

    def member_inventory(self, store, *, guard=lambda: None):
        """Iterate pinned member metadata by partition without opening payload bytes."""
        representatives = {ordinal: pin for pin, ordinal in self._routes.items()}
        for ordinal in range(len(self._partitions)):
            guard()
            with self._select(store, representatives[ordinal]) as proof:
                for blob_id, (pack_id, original) in sorted(proof._bindings.items()):
                    guard()
                    row = proof._packs[pack_id]._manifest['objects'][blob_id]
                    yield ordinal, blob_id, original.copy(), row['bytes_sha256'], pack_id
                if signature(proof._path)!=proof._signature:
                    raise ValueError('private pack custody proof changed during inventory')

    def storage_inventory(self, store, *, guard=lambda: None):
        """List exact indexed files for logical object and byte accounting."""
        if self._storage_files is not None:
            if _literal(store) != self._store:
                raise ValueError('same historical weather namespace required')
            files, parents = self._storage_files
            for path, expected in parents:
                guard()
                if require_private_directory(path) != expected:
                    raise ValueError('indexed weather archive directory changed during accounting')
            for path, expected in files:
                guard()
                if path.name == DATA:
                    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
                    try:
                        if _descriptor_info(os.fstat(fd)) != expected:
                            raise ValueError('same private weather pack descriptor required')
                    finally:
                        os.close(fd)
                if signature(path) != expected:
                    raise ValueError('indexed weather archive changed during accounting')
            for path, expected in parents:
                guard()
                if require_private_directory(path) != expected:
                    raise ValueError('indexed weather archive directory changed during accounting')
            self._check_index()
            return tuple((path, expected[5]) for path, expected in files)

        originals, inodes = {}, set()
        directories = {}

        def account(path, expected):
            guard()
            current = signature(path)
            if current != expected:
                raise ValueError('indexed weather archive changed during accounting')
            inode = tuple(current[:2])
            if path in originals or inode in inodes:
                raise ValueError('indexed weather archive file counted more than once')
            parent = path.parent
            if parent not in directories:
                directories[parent] = require_private_directory(parent)
            originals[path] = current
            inodes.add(inode)

        representatives = {ordinal: pin for pin, ordinal in self._routes.items()}
        account(self._path, self._signature)
        for ordinal in range(len(self._partitions)):
            with self._select(store, representatives[ordinal]) as proof:
                account(proof._path, proof._signature)
                for pack in proof._packs.values():
                    guard()
                    pack._with_data(lambda _fd: None)
                    account(pack.directory/DATA, pack._data_signature)
                    account(pack.directory/MANIFEST, pack._manifest_signature)
        for path, expected in originals.items():
            guard()
            if signature(path) != expected:
                raise ValueError('indexed weather archive changed during accounting')
        for path, expected in directories.items():
            guard()
            if require_private_directory(path) != expected:
                raise ValueError('indexed weather archive directory changed during accounting')
        # The next quota check can reopen the same file identities without
        # re-decoding all partition manifests. Member reads still revalidate
        # their routed proof and bytes through the bounded partition cache.
        self._storage_files = tuple(originals.items()), tuple(directories.items())
        return tuple((path, expected[5]) for path, expected in originals.items())
