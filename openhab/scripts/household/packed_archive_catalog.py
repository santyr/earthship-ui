"""Read-only physical accounting and logical closure in a selected packed archive."""
from hashlib import sha256
from pathlib import Path
from time import monotonic

from . import state_archive_catalog as catalog
from .codec import canonical, identity
from .packed_archive_rollover import BUCKETS, paired_packed_access
from .state_archive_scan import _root_bucket
from .state_storage import MAX_OBJECTS, OPPORTUNITY_FILES, read_private_file
from .weather_originals import _ordinary_archive_inventory, retained_input_reads

MAX_ROOTS = 64
MAX_SECONDS = 30


def _deadline(guard):
    end = monotonic()+MAX_SECONDS
    def check():
        guard()
        if monotonic()>=end:
            raise TimeoutError('bounded packed archive catalog opportunity elapsed')
    return check


def _directory_snapshot(root):
    # Root metadata also detects changes to its operational pointer files.
    names = {'.',*catalog.BUCKETS,*BUCKETS}
    return {name:catalog.signature(root/name) for name in names if (root/name).is_dir()}


def capture_storage(store, journal, *, intent_sha256, guard=lambda: None):
    """Measure physical custody, counting the pack and standby copies once each."""
    from .packed_archive_admission import packed_archive_files
    guard = _deadline(guard)
    root = Path(store)
    with paired_packed_access(root,journal,intent_sha256=intent_sha256,guard=guard) as (index,verify):
        directories = _directory_snapshot(root)
        ordinary = _ordinary_archive_inventory(root,reserve=0)
        standby, packed = packed_archive_files(root,index,guard=guard)
        if (_ordinary_archive_inventory(root,reserve=0)!=ordinary
                or _directory_snapshot(root)!=directories):
            raise ValueError('packed archive storage changed during inventory')
        verify()
        result = dict(schema='earthship-packed-archive-storage/v1',store=str(root),
                      intent_sha256=intent_sha256,physical_objects=0,physical_bytes=0,
                      buckets={},collection_authorized=False)
        for name, rows in (('ordinary',ordinary),('standby',standby),('pack',packed)):
            size = sum(size for _,size in rows)
            result['buckets'][name] = dict(objects=len(rows),bytes=size)
            result['physical_objects'] += len(rows)
            result['physical_bytes'] += size
        result['storage_id'] = identity(result)
        return result


def _logical_path(relative):
    if not isinstance(relative,str):
        raise ValueError('literal packed archive dependency path required')
    path = Path(relative)
    if relative in ('current.json',*OPPORTUNITY_FILES):
        return path, _root_bucket(relative)
    if (len(path.parts) != 2 or path.as_posix() != relative or path.parts[0] not in catalog.BUCKETS
            or not catalog.NAME.fullmatch(path.name)):
        raise ValueError('literal packed archive dependency path required')
    return path, path.parts[0]


def _read_row(root,relative,index,guard):
    path,bucket = _logical_path(relative)
    original = root/path
    guard()
    if bucket!='weather-blobs' or not index.covers(root,path.stem):
        row = catalog._read_catalog_row(root,original,bucket,guard=guard)
        row['custody'] = dict(kind='loose')
        return row,None
    metadata = index.original_metadata(root,path.stem)
    raw = index.read_wrapper(root,path.stem)
    if sha256(raw).hexdigest()!=metadata['bytes_sha256'] or len(raw)!=metadata['signature'][5]:
        raise ValueError('packed logical archive member differs')
    try:
        loose = read_private_file(original,catalog.MAX_FILE)[0]
    except FileNotFoundError:
        loose = None
    if loose is not None and loose!=raw:
        raise ValueError('loose original differs from packed archive custody')
    row = catalog._catalog_row_for_bytes(root,original,bucket,raw,metadata['signature'],guard=guard)
    if index.original_metadata(root,path.stem)!=metadata:
        raise ValueError('packed logical archive member changed during decode')
    row['custody'] = dict(kind='pack',pack_id=metadata['pack_id'])
    return row,metadata


def capture_closure(store,journal,*,intent_sha256,roots,guard=lambda:None):
    """Resolve all required paths from explicit roots using existing domain decoders."""
    if not isinstance(roots,(list,tuple)) or not 1<=len(roots)<=MAX_ROOTS:
        raise ValueError('bounded explicit packed archive roots required')
    for relative in roots:
        _logical_path(relative)
    if len(set(roots))!=len(roots):
        raise ValueError('unique packed archive roots required')
    roots = sorted(roots)
    guard = _deadline(guard)
    root = Path(store)
    with paired_packed_access(root,journal,intent_sha256=intent_sha256,guard=guard) as (index,verify):
        by_path = {}
        carriers = {}
        pending = set(roots)
        metadata_bytes = 0
        with retained_input_reads():
            while pending:
                guard()
                relative = pending.pop()
                row,metadata = _read_row(root,relative,index,guard)
                if metadata is not None:
                    _,previous = carriers.setdefault(metadata['pack_id'],(relative,metadata))
                    if previous['carrier']!=metadata['carrier']:
                        raise ValueError('packed archive carrier changed during closure')
                by_path[relative] = row
                metadata_bytes += len(canonical(row))
                pending.update(path for path in row['required_paths'] if path not in by_path)
                if len(by_path)+len(pending)>MAX_OBJECTS or metadata_bytes>catalog.MAX_FILE:
                    raise ValueError('packed archive closure budget exhausted')
        rows = [catalog._resolve_row(by_path[path],by_path) for path in sorted(by_path)]
        for row in rows:
            guard()
            if row['custody']['kind']=='loose' and catalog.signature(root/row['path'])!=row['signature']:
                raise ValueError('loose dependency changed during packed catalog capture')
        for path,metadata in carriers.values():
            guard()
            if index.original_metadata(root,Path(path).stem)!=metadata:
                raise ValueError('packed archive carrier changed before closure')
        result = dict(schema='earthship-packed-archive-closure/v1',store=str(root),
                      intent_sha256=intent_sha256,roots=roots,objects=rows,
                      required_paths_closed=True,collection_authorized=False,
                      external_consumer_inventory_qualified=False)
        if len(canonical(result))>catalog.MAX_FILE:
            raise ValueError('packed archive closure metadata budget exhausted')
        result['closure_id'] = identity(result)
        verify()
        return result
