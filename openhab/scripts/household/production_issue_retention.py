"""Bind retained production issues, including unregistered issues, to shared archive rows."""
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

from .codec import identity, loads
from .state_archive_catalog import MAX_FILE, MAX_TOTAL, NAME, signature
from .state_storage import entries, read_private_file, require_private_directory
from .weather_blob_storage import PRODUCTION_SCHEMA, decode_production_issue


def capture(owner, *, store, by_path, guard):
    """Return dated roots and a final check for changes to the external issue namespace."""
    from weather_learning.production_emissions import read_issue
    owner = Path(owner)
    if not owner.is_absolute():
        raise ValueError('absolute production issue owner required')
    directory = owner / 'production-issues'
    require_private_directory(directory)
    initial = signature(directory)
    paths = sorted(entries(directory))
    files = {}
    roots = set()
    compact = 0
    bytes_read = 0

    def read(path):
        nonlocal bytes_read
        guard()
        before = signature(path)
        bytes_read += before[5]
        if bytes_read > MAX_TOTAL:
            raise ValueError('production issue retention read budget exhausted')
        raw, opened = read_private_file(path, MAX_FILE)
        if opened != tuple(before[i] for i in (0, 1, 2, 5, 6, 7)) or signature(path) != before:
            raise ValueError('production issue retention original changed')
        return raw, before

    def blob(pin):
        name = 'weather-blobs/' + pin + '.json'
        row = by_path.get(name)
        if row is None or row['schema'] != 'earthship-weather-original-blob/v1':
            raise ValueError('production issue requires a cataloged weather blob')
        raw, _ = read(Path(store) / name)
        if sha256(raw).hexdigest() != row['bytes_sha256']:
            raise ValueError('production issue weather blob differs from catalog')
        roots.add(row['id'])
        return raw

    for path in paths:
        if not NAME.fullmatch(path.name):
            raise ValueError('unrecognized production issue entry')
        raw, files[path] = read(path)
        capsule = loads(raw)
        if not isinstance(capsule, dict):
            raise ValueError('original production issue required')
        if capsule.get('schema') == PRODUCTION_SCHEMA:
            decode_production_issue(capsule, blob, path.stem)
            compact += 1
        else:
            # Validate older inline formats with their actual reader. A damaged
            # descriptor cannot discard its dependencies by changing its schema.
            bytes_read += len(raw)
            if bytes_read > MAX_TOTAL:
                raise ValueError('production issue retention read budget exhausted')
            read_issue(SimpleNamespace(root=owner), path.stem)

    def recheck():
        for path, stamp in files.items():
            guard()
            if signature(path) != stamp:
                raise ValueError('production issue changed during retention assessment')
        guard()
        if signature(directory) != initial:
            raise ValueError('production issue namespace changed during retention assessment')

    recheck()
    proof = dict(owner=str(owner), store=str(store), directory_signature=initial,
                 issues_id=identity([[p.name, stamp] for p, stamp in files.items()]),
                 issues=len(files), compact=compact, roots=sorted(roots))
    proof['proof_id'] = identity(proof)
    return proof, recheck
