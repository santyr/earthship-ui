"""Private, lossless custody copies of explicitly pinned multiday receipts."""
from hashlib import sha256
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from .codec import canonical, identity, loads
from .multiday_receipt import MAX_BYTES, retained_source_validations, validate_retention
from .multiday_replay import _replay_candidate_bytes, _replay_score_bytes
from .state_archive_multiday import _bind_multiday_score, bind_multiday_candidates
from .state_storage import _write_new, read_private_file, require_private_directory, signature
from .weather_blob_pack import WeatherBlobPack, write_pack
from .weather_blob_storage import _original_blob
from .weather_originals import encode_input_blob

SCHEMA = 'earthship-calibrated-multiday-receipt-pack/v2'
MANIFEST = 'RECEIPTS.json'
MAX_MANIFEST_BYTES = 256 * 1024
MAX_RECEIPTS = 32
MAX_ORIGINAL_BYTES = 32 * 1024**2
_RECEIPT_NAME = re.compile(r'([a-f0-9]{64})\.multiday-energy-v[12]\.json')
_VALIDATED_CANDIDATES = ContextVar('validated_packed_multiday_candidates', default=None)
_MAX_VALIDATED_CANDIDATES = 512


@contextmanager
def retained_candidate_validations():
    """Reuse pure validation only after reopening and verifying the originals."""
    token = _VALIDATED_CANDIDATES.set(set())
    try:
        with retained_source_validations():
            yield
    finally:
        _VALIDATED_CANDIDATES.reset(token)


def _digest(raw):
    return sha256(raw).hexdigest()


def _absolute(path):
    path = Path(path)
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError('literal calibrated archive path required')
    return path


def _receipt_pin(path, owner):
    match = _RECEIPT_NAME.fullmatch(path.name)
    if path.parent != owner / 'forecasts' or match is None:
        raise ValueError('literal original multiday receipt path required')
    return match[1]


def write_receipt_pack(*, owner_store, markers, directory, guard=lambda: None):
    """Seal a private copy. An incomplete destination has no custody manifest."""
    owner, directory = _absolute(owner_store), _absolute(directory)
    if directory == owner or owner in directory.parents:
        raise ValueError('private pack destination must be outside the live owner')
    require_private_directory(directory.parent)
    if not isinstance(markers, (list, tuple)) or not 1 <= len(markers) <= MAX_RECEIPTS:
        raise ValueError('bounded explicit original candidate marker population required')

    originals = {}
    total_bytes = 0
    for marker in markers:
        # Preserve the exact single-marker proof emitted by the historical
        # scorer. A batch proof would have a different binding identity.
        binding = bind_multiday_candidates(owner_store=owner, markers=[marker], guard=guard)
        receipt, = (node for node in binding['objects']
                    if 'original_multiday_candidate_receipt' in node['roles'])
        path = Path(receipt['path'])
        pin = _receipt_pin(path, owner)
        if pin != receipt['bytes_sha256'] or path.name in originals:
            raise ValueError('one original content-addressed receipt per pack required')
        total_bytes += receipt['bytes']
        if total_bytes > MAX_ORIGINAL_BYTES:
            raise ValueError('calibrated receipt pack byte budget exhausted')
        originals[path.name] = dict(original_binding=binding, bytes=receipt['bytes'], bytes_sha256=pin)

    directory.mkdir(mode=0o700)
    with TemporaryDirectory(prefix='.calibrated-encode-', dir=directory) as temporary:
        encoded = []
        for name, meta in originals.items():
            guard()
            path = owner / 'forecasts' / name
            raw, _ = read_private_file(path, MAX_BYTES)
            pin = meta['bytes_sha256']
            receipt = _bound_receipt(meta, owner, path)
            if signature(path) != receipt['signature'] or _digest(raw) != pin:
                raise ValueError('original calibrated receipt changed')
            wrapped = encode_input_blob(raw)
            blob = Path(temporary) / (pin + '.json')
            _write_new(blob, wrapped)
            encoded.append(dict(path=str(blob), bytes_sha256=_digest(wrapped)))
        packed = write_pack(encoded, directory=directory / 'data', guard=guard)

    archive = WeatherBlobPack(directory / 'data', manifest_sha256=packed['manifest_sha256'])
    archive.verify(guard=guard)
    for meta in originals.values():
        for row in meta['original_binding']['objects']:
            guard()
            if signature(Path(row['path'])) != row['signature']:
                raise ValueError('retained multiday original changed before pack commit')
    manifest = dict(schema=SCHEMA, owner_store=str(owner), pack_manifest_sha256=packed['manifest_sha256'],
                    objects=originals, original_bytes=total_bytes, collection_authorized=False)
    manifest['receipt_pack_id'] = identity(manifest)
    raw = canonical(manifest)
    if len(raw) > MAX_MANIFEST_BYTES:
        raise ValueError('bounded calibrated receipt pack manifest required')
    guard()
    _write_new(directory / MANIFEST, raw)
    return dict(manifest_sha256=_digest(raw), receipt_pack_id=manifest['receipt_pack_id'],
                receipts=len(originals), original_bytes=total_bytes, packed_bytes=packed['bytes'])


def _bound_receipt(row, owner, path):
    pin = _receipt_pin(path, owner)
    if (not isinstance(row, dict) or set(row) != {'original_binding', 'bytes', 'bytes_sha256'}
            or row['bytes_sha256'] != pin or type(row['bytes']) is not int or not 1 <= row['bytes'] <= MAX_BYTES):
        raise ValueError('original packed receipt identity differs')
    binding = row['original_binding']
    if (not isinstance(binding, dict) or binding.get('owner_store') != str(owner)
            or binding.get('binding_id') != identity({key: value for key, value in binding.items()
                                                     if key != 'binding_id'})
            or len(binding.get('markers', ())) != 1):
        raise ValueError('pinned original single-marker custody required')
    matching = [node for node in binding['objects'] if node['path'] == str(path)
                and 'original_multiday_candidate_receipt' in node['roles']]
    if len(matching) != 1 or matching[0]['bytes_sha256'] != pin or matching[0]['bytes'] != row['bytes']:
        raise ValueError('pinned packed receipt differs from original custody')
    return matching[0]


def _receipt_manifest(directory, manifest_sha256):
    directory = _absolute(directory)
    require_private_directory(directory)
    raw, _ = read_private_file(directory / MANIFEST, MAX_MANIFEST_BYTES)
    if _digest(raw) != manifest_sha256:
        raise ValueError('pinned calibrated receipt pack manifest required')
    manifest = loads(raw)
    if (not isinstance(manifest, dict) or set(manifest) != {'schema', 'owner_store', 'pack_manifest_sha256', 'objects', 'original_bytes',
                          'collection_authorized', 'receipt_pack_id'}
            or manifest['schema'] != SCHEMA or manifest['collection_authorized'] is not False
            or not isinstance(manifest['objects'], dict) or not 1 <= len(manifest['objects']) <= MAX_RECEIPTS
            or type(manifest['original_bytes']) is not int or not 1 <= manifest['original_bytes'] <= MAX_ORIGINAL_BYTES
            or manifest['receipt_pack_id'] != identity({key:value for key,value in manifest.items()
                                                       if key != 'receipt_pack_id'})):
        raise ValueError('identified calibrated receipt pack required')
    return manifest, raw


def _read_packed_receipt(*, directory, manifest_sha256, original_path):
    directory, path = _absolute(directory), _absolute(original_path)
    manifest, raw = _receipt_manifest(directory, manifest_sha256)
    owner = _absolute(manifest['owner_store'])
    pin = _receipt_pin(path, owner)
    row = manifest['objects'].get(path.name)
    if row is None:
        raise FileNotFoundError('original receipt absent from the selected pack')
    _bound_receipt(row, owner, path)
    pack = WeatherBlobPack(directory / 'data', manifest_sha256=manifest['pack_manifest_sha256'])
    content = _original_blob(pack.read(pin), pin)
    if len(content) != row['bytes'] or read_private_file(directory / MANIFEST, MAX_MANIFEST_BYTES)[0] != raw:
        raise ValueError('original packed receipt custody changed')
    return content, row['original_binding']


def read_receipt_pack(*, directory, manifest_sha256, original_path):
    """Open an exact original receipt copy by its preserved logical path."""
    return _read_packed_receipt(directory=directory, manifest_sha256=manifest_sha256,
                                original_path=original_path)[0]


def _open_packed_candidate(*, directory, manifest_sha256, original_path, guard):
    guard()
    options = dict(directory=directory, manifest_sha256=manifest_sha256, original_path=original_path)
    receipt_raw, binding = _read_packed_receipt(**options)
    owner = Path(binding['owner_store'])
    marker_ref, = binding['markers']
    marker_path = Path(marker_ref['path'])
    companions = {row['path']:row for row in binding['objects'] if row['path'] != str(original_path)}

    def original(path, limit):
        row = companions[str(path)]
        guard()
        raw, _ = read_private_file(path, limit)
        if signature(path) != row['signature'] or _digest(raw) != row['bytes_sha256']:
            raise ValueError('retained replay companion changed')
        return raw

    marker_raw = original(marker_path, 32768)
    marker = loads(marker_raw)
    if str(original_path) != marker['receipt_path'] or _digest(marker_raw) != marker_ref['bytes_sha256']:
        raise ValueError('retained candidate marker differs')
    package_path = Path(marker['runtime_source_path'])
    package_raw = original(package_path, 16 * 1024**2)
    key = (owner, marker_ref['bytes_sha256'], _receipt_pin(Path(original_path), owner),
           companions[str(package_path)]['bytes_sha256'])
    validated = _VALIDATED_CANDIDATES.get()
    if validated is None or key not in validated:
        validate_retention(marker, receipt=loads(receipt_raw), package=package_raw, store=owner)
        if validated is not None and len(validated) < _MAX_VALIDATED_CANDIDATES:
            validated.add(key)

    def verify_custody():
        if (_read_packed_receipt(**options) != (receipt_raw, binding)
                or original(marker_path, 32768) != marker_raw
                or original(package_path, 16 * 1024**2) != package_raw):
            raise ValueError('retained packed candidate custody changed')

    return receipt_raw, binding, marker, package_raw, verify_custody


def replay_packed_candidate(*, directory, manifest_sha256, original_path, interpreter,
                            scratch, timeout_seconds=15, guard=lambda: None):
    """Replay through the archived runtime while the receipt comes from the pack."""
    if type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 20:
        raise ValueError('bounded retained replay deadline required')
    workspace = _absolute(scratch)
    require_private_directory(workspace)
    receipt_raw, binding, marker, package_raw, verify_custody = _open_packed_candidate(
        directory=directory, manifest_sha256=manifest_sha256, original_path=original_path, guard=guard)
    return _replay_candidate_bytes(receipt_raw=receipt_raw, package=loads(package_raw), marker=marker,
        binding=binding, interpreter=interpreter, workspace=workspace, timeout_seconds=timeout_seconds,
        guard=guard, verify_custody=verify_custody)


def replay_packed_score(*, directory, manifest_sha256, original_path, report_path, report_sha256,
                        interpreter, scratch, timeout_seconds=20, guard=lambda: None):
    """Reproduce an archived score with its candidate supplied from the pack."""
    receipt_raw, candidate, _, _, verify_custody = _open_packed_candidate(
        directory=directory, manifest_sha256=manifest_sha256, original_path=original_path, guard=guard)

    def bind_candidate(*, owner_store, markers, guard):
        if str(owner_store) != candidate['owner_store'] or markers != candidate['markers']:
            raise ValueError('archived score requires its exact packed candidate')
        verify_custody()
        return candidate

    def bind_score(**kwargs):
        return _bind_multiday_score(**kwargs, bind_candidates=bind_candidate)

    return _replay_score_bytes(owner_store=Path(candidate['owner_store']), report_path=report_path,
        report_sha256=report_sha256, interpreter=interpreter, scratch=scratch,
        timeout_seconds=timeout_seconds, guard=guard, bind_score=bind_score,
        packed_candidate=(receipt_raw, candidate))
