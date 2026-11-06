"""Private byte copies for dated archive audits, with no collection authority.

Only copying and source signature checks hold the existing shared read lock.
Private parsing and subsequent reader-root work happen after it is released.
The completion manifest is not a lease against future production publications.
"""
from datetime import datetime,timezone
from hashlib import sha256
from pathlib import Path
import fcntl,os,shutil
from .codec import canonical,loads,identity
from .state_archive_scan import begin_capture,_index,_verify
from .state_archive_catalog import MAX_FILE,signature
from .state_storage import MAX_ARCHIVE_BYTES,read_private_file,require_private_directory
from .state_fields import clock,DIGEST

SCHEMA='earthship-shared-archive-snapshot/v1'
FIELDS=set('schema snapshot_id source_index archive_index file_sha256 capture_started_at source_capture_finished_at completed_at maximum_store_bytes source_lease_active source_archive_modified live_consumer_inventory_qualified collection_authorized automatic_actuation'.split())


def _now():return datetime.now(timezone.utc).isoformat()


def _write_new(path,raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:
        stream.write(raw);stream.flush();os.fdatasync(stream.fileno())
        _discard_private_cache(stream.fileno())


def _discard_private_cache(fd):
    # Only newly copied audit files reach this helper. Clean copied pages need
    # not occupy the shared job's budget after their byte checks; original
    # production files and all original custody/signature checks are untouched.
    if hasattr(os,'posix_fadvise'):
        os.posix_fadvise(fd,0,0,os.POSIX_FADV_DONTNEED)


def _read_copy(path):
    raw,metadata=read_private_file(path,MAX_FILE)
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        info=os.fstat(fd)
        if (info.st_dev,info.st_ino,info.st_mode,info.st_size,info.st_mtime_ns,info.st_ctime_ns)!=tuple(metadata):
            raise ValueError('private archive copy changed before cache release')
        _discard_private_cache(fd)
    finally:os.close(fd)
    return raw


def _validate(value,destination,guard):
    raw=canonical(value)
    if len(raw)>MAX_FILE:raise ValueError('bounded archive snapshot manifest required')
    value=loads(raw)
    if (set(value)!=FIELDS or value['schema']!=SCHEMA or
            value['snapshot_id']!=identity({k:v for k,v in value.items() if k!='snapshot_id'}) or
            any(value[k] is not False for k in ('source_lease_active','source_archive_modified',
                'live_consumer_inventory_qualified','collection_authorized','automatic_actuation'))):
        raise ValueError('closed dated archive snapshot required')
    if not clock(value['capture_started_at'])<=clock(value['source_capture_finished_at'])<=clock(value['completed_at']):
        raise ValueError('actual archive snapshot clock order required')
    maximum=value['maximum_store_bytes']
    if type(maximum) is not int or not 1<=maximum<=MAX_ARCHIVE_BYTES:
        raise ValueError('bounded explicit archive snapshot budget required')
    source=_index(value['source_index']);private=_index(value['archive_index']);pins=value['file_sha256']
    root=Path(private['store']);original=Path(source['store'])
    if (root!=destination/'archive' or original==destination or original in destination.parents or destination in original.parents or
            source['total_bytes']!=private['total_bytes'] or source['total_bytes']>maximum or
            set(source['directories'])!=set(private['directories']) or
            not isinstance(pins,dict) or set(pins)!={r['path'] for r in source['files']} or
            [(r['path'],r['bucket'],r['signature'][5]) for r in source['files']]!=
            [(r['path'],r['bucket'],r['signature'][5]) for r in private['files']]):
        raise ValueError('complete separate original/private inventory required')
    _verify(private,guard)
    for row in private['files']:
        guard();pin=pins[row['path']]
        if not isinstance(pin,str) or not DIGEST.fullmatch(pin):raise ValueError('original copied byte digest required')
        raw=_read_copy(root/row['path'])
        if sha256(raw).hexdigest()!=pin:raise ValueError('private archive copy differs from original bytes')
    _verify(private,guard)
    return value


def verify_snapshot(destination,*,guard=lambda:None):
    destination=Path(destination)
    if not destination.is_absolute() or destination.resolve()!=destination:
        raise ValueError('literal private snapshot path required')
    require_private_directory(destination);guard()
    path=destination/'SNAPSHOT.json';before=signature(path)
    raw,_=read_private_file(path,MAX_FILE);value=loads(raw)
    if canonical(value)!=raw:raise ValueError('canonical original snapshot manifest required')
    result=_validate(value,destination,guard)
    if signature(path)!=before:raise ValueError('archive snapshot manifest changed during verification')
    return result


def capture_snapshot(store,*,destination,maximum_store_bytes,guard=lambda:None,clock_now=_now):
    root=Path(store);destination=Path(destination)
    if (not root.is_absolute() or root.resolve()!=root or not destination.is_absolute() or
            destination.resolve()!=destination or root==destination or root in destination.parents or
            destination in root.parents or destination.exists()):
        raise ValueError('new separate literal private snapshot directory required')
    if type(maximum_store_bytes) is not int or not 1<=maximum_store_bytes<=MAX_ARCHIVE_BYTES:
        raise ValueError('bounded explicit archive snapshot budget required')
    require_private_directory(root);guard();started=clock_now()
    lock_path=root/'publication.lock'
    fd=os.open(lock_path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as lock:
        fcntl.flock(lock,fcntl.LOCK_SH|fcntl.LOCK_NB)
        source=begin_capture(root,guard=guard)
        # Bind the held descriptor to the actual inventoried lock, not merely
        # a same-named file that could have been replaced during acquisition.
        locked=next(r for r in source['files'] if r['path']=='publication.lock')
        info=os.fstat(lock.fileno())
        if [info.st_dev,info.st_ino,info.st_mode,info.st_uid,info.st_nlink,info.st_size,info.st_mtime_ns,info.st_ctime_ns]!=locked['signature']:
            raise ValueError('original publication lock changed')
        if source['total_bytes']>maximum_store_bytes:raise ValueError('archive snapshot byte budget exhausted')
        if shutil.disk_usage(destination.parent).free<source['total_bytes']+32*1024**2:
            raise ValueError('archive snapshot disk reserve exhausted')
        guard();destination.mkdir(mode=0o700);archive=destination/'archive';archive.mkdir(mode=0o700)
        for name in source['directories']:
            if name!='.':(archive/name).mkdir(mode=0o700)
        pins={}
        for row in source['files']:
            guard();path=root/row['path'];before=signature(path)
            if before!=row['signature']:raise ValueError('source archive changed before copy')
            raw,_=read_private_file(path,MAX_FILE)
            if signature(path)!=before or len(raw)!=row['signature'][5]:raise ValueError('source archive changed during copy')
            _write_new(archive/row['path'],raw);pins[row['path']]=sha256(raw).hexdigest()
        _verify(source,guard);source_finished=clock_now()
    # No production lock is held while private bytes are validated or parsed.
    private=begin_capture(archive,guard=guard)
    result=dict(schema=SCHEMA,source_index=source,archive_index=private,file_sha256=pins,
        capture_started_at=started,source_capture_finished_at=source_finished,completed_at=clock_now(),
        maximum_store_bytes=maximum_store_bytes,source_lease_active=False,source_archive_modified=False,
        live_consumer_inventory_qualified=False,collection_authorized=False,automatic_actuation=False)
    result['snapshot_id']=identity(result);result=_validate(result,destination,guard)
    guard();pending=destination/'SNAPSHOT.pending.json';_write_new(pending,canonical(result))
    os.replace(pending,destination/'SNAPSHOT.json')
    return result
