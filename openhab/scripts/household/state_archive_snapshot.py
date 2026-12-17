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
from .state_archive_catalog import MAX_FILE,MAX_CATALOG_OBJECTS,signature
from .state_storage import MAX_ARCHIVE_BYTES,read_private_file,require_private_directory,entries,_write_new,_discard_private_cache
from .state_fields import clock,DIGEST

SCHEMA='earthship-shared-archive-snapshot/v1'
SCHEMA_V2='earthship-shared-archive-snapshot/v2'
FIELDS=set('schema snapshot_id source_index archive_index file_sha256 capture_started_at source_capture_finished_at completed_at maximum_store_bytes source_lease_active source_archive_modified live_consumer_inventory_qualified collection_authorized automatic_actuation'.split())
FIELDS_V2=FIELDS|{'acquisition'}
PAGED_SCHEMA='earthship-shared-archive-snapshot-manifest/v2'
HASH_PAGE='earthship-shared-archive-snapshot-hashes/v1'
PAGE_ROWS=256
# Two individually bounded scan indexes plus a bounded digest inventory. The
# original flat wire and every individual file retain their 16-MiB ceilings.
MAX_METADATA_BYTES=3*MAX_FILE


def _now():return datetime.now(timezone.utc).isoformat()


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


def _document(value,*,paged=False):
    raw=canonical(value)
    if len(raw)>(MAX_METADATA_BYTES if paged else MAX_FILE):raise ValueError('bounded archive snapshot manifest required')
    value=loads(raw)
    expected=FIELDS_V2 if value.get('schema')==SCHEMA_V2 else FIELDS
    if (set(value)!=expected or value['schema'] not in (SCHEMA,SCHEMA_V2) or
            value['snapshot_id']!=identity({k:v for k,v in value.items() if k!='snapshot_id'}) or
            any(value[k] is not False for k in ('source_lease_active','source_archive_modified',
                'live_consumer_inventory_qualified','collection_authorized','automatic_actuation'))):
        raise ValueError('closed dated archive snapshot required')
    if value['schema']==SCHEMA_V2:
        from .state_archive_copy import validate_acquisition
        validate_acquisition(value)
    return value


def _validate(value,destination,guard,*,paged=False):
    value=_document(value,paged=paged)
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


def _write_manifest(value,destination,guard,*,paged):
    if not paged:return canonical(value)
    total=0
    def write(name,part):
        nonlocal total
        guard();raw=canonical(part);total+=len(raw)
        if len(raw)>MAX_FILE or total>MAX_METADATA_BYTES:raise ValueError('bounded snapshot metadata pages required')
        _write_new(destination/name,raw)
        return dict(name=name,bytes=len(raw),bytes_sha256=sha256(raw).hexdigest())
    source=write('source-index.json',value['source_index'])
    archive=write('archive-index.json',value['archive_index'])
    items=sorted(value['file_sha256'].items());pages=[]
    for start in range(0,len(items),PAGE_ROWS):
        ordinal=len(pages)
        pages.append(write('hashes-%04d.json'%ordinal,dict(schema=HASH_PAGE,index=ordinal,entries=dict(items[start:start+PAGE_ROWS]))))
    header={k:v for k,v in value.items() if k not in ('source_index','archive_index','file_sha256')}
    result=dict(schema=PAGED_SCHEMA,header=header,source_index=source,archive_index=archive,digest_pages=pages)
    result['manifest_id']=identity(result);raw=canonical(result)
    if len(raw)>MAX_FILE or total+len(raw)>MAX_METADATA_BYTES:raise ValueError('bounded snapshot metadata manifest required')
    return raw


def _read_manifest(value,destination,guard):
    if value.get('schema')!=PAGED_SCHEMA:return value,False,{}
    if (set(value)!=set('schema header source_index archive_index digest_pages manifest_id'.split()) or
            value['manifest_id']!=identity({k:v for k,v in value.items() if k!='manifest_id'}) or
            not isinstance(value['header'],dict) or set(value['header'])!=(FIELDS_V2 if value['header'].get('schema')==SCHEMA_V2 else FIELDS)-{'source_index','archive_index','file_sha256'} or
            not isinstance(value['digest_pages'],list) or not 1<=len(value['digest_pages'])<=(MAX_CATALOG_OBJECTS+PAGE_ROWS-1)//PAGE_ROWS):
        raise ValueError('closed paged snapshot manifest required')
    signatures={};total=len(canonical(value))
    def read(ref,name):
        nonlocal total
        guard()
        if (not isinstance(ref,dict) or set(ref)!=set('name bytes bytes_sha256'.split()) or ref['name']!=name or
                type(ref['bytes']) is not int or not 1<=ref['bytes']<=MAX_FILE or
                not isinstance(ref['bytes_sha256'],str) or not DIGEST.fullmatch(ref['bytes_sha256'])):
            raise ValueError('bounded literal snapshot metadata reference required')
        total+=ref['bytes']
        if total>MAX_METADATA_BYTES:raise ValueError('bounded combined snapshot metadata required')
        path=destination/name;before=signature(path);raw,_=read_private_file(path,MAX_FILE)
        if signature(path)!=before or len(raw)!=ref['bytes'] or sha256(raw).hexdigest()!=ref['bytes_sha256']:
            raise ValueError('snapshot metadata page changed')
        part=loads(raw)
        if canonical(part)!=raw:raise ValueError('canonical snapshot metadata page required')
        signatures[name]=before;return part
    source=read(value['source_index'],'source-index.json');archive=read(value['archive_index'],'archive-index.json');pins={};previous=None
    for ordinal,ref in enumerate(value['digest_pages']):
        page=read(ref,'hashes-%04d.json'%ordinal)
        if (set(page)!=set('schema index entries'.split()) or page['schema']!=HASH_PAGE or type(page['index']) is not int or page['index']!=ordinal or
                not isinstance(page['entries'],dict) or not 1<=len(page['entries'])<=PAGE_ROWS or
                (ordinal<len(value['digest_pages'])-1 and len(page['entries'])!=PAGE_ROWS)):
            raise ValueError('closed complete snapshot digest page required')
        for name,pin in page['entries'].items():
            if previous is not None and name<=previous:raise ValueError('ordered unique snapshot digest paths required')
            previous=name;pins[name]=pin
    if {p.name for p in entries(destination)}!={'archive','SNAPSHOT.json',*signatures}:raise ValueError('complete snapshot metadata namespace required')
    return dict(value['header'],source_index=source,archive_index=archive,file_sha256=pins),True,signatures


def _require_metadata_capacity(source,*,paged):
    # Both fields are mandatory in every completed logical snapshot. Digest
    # text has a fixed length, so this is a strict lower bound before copying,
    # without guessing the future private inodes, clocks or index identity.
    minimum=dict(source_index=source,file_sha256={row['path']:'0'*64 for row in source['files']})
    if len(canonical(minimum))>(MAX_METADATA_BYTES if paged else MAX_FILE):
        raise ValueError('snapshot metadata cannot fit selected format before copy')


def verify_snapshot(destination,*,guard=lambda:None):
    destination=Path(destination)
    if not destination.is_absolute() or destination.resolve()!=destination:
        raise ValueError('literal private snapshot path required')
    require_private_directory(destination);guard()
    path=destination/'SNAPSHOT.json';before=signature(path)
    raw,_=read_private_file(path,MAX_FILE);value=loads(raw)
    if canonical(value)!=raw:raise ValueError('canonical original snapshot manifest required')
    directory_before=signature(destination)
    value,paged,signatures=_read_manifest(value,destination,guard)
    result=_validate(value,destination,guard,paged=paged)
    if paged and (signature(destination)!=directory_before or any(signature(destination/name)!=sig for name,sig in signatures.items())):
        raise ValueError('snapshot metadata changed during verification')
    if signature(path)!=before:raise ValueError('archive snapshot manifest changed during verification')
    return result


def capture_snapshot(store,*,destination,maximum_store_bytes,guard=lambda:None,clock_now=_now,paged_metadata=False):
    root=Path(store);destination=Path(destination)
    if (not root.is_absolute() or root.resolve()!=root or not destination.is_absolute() or
            destination.resolve()!=destination or root==destination or root in destination.parents or
            destination in root.parents or destination.exists()):
        raise ValueError('new separate literal private snapshot directory required')
    if type(paged_metadata) is not bool:raise ValueError('explicit snapshot metadata format required')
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
        _require_metadata_capacity(source,paged=paged_metadata)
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
    result['snapshot_id']=identity(result);result=_validate(result,destination,guard,paged=paged_metadata)
    guard();raw=_write_manifest(result,destination,guard,paged=paged_metadata)
    pending=destination/'SNAPSHOT.pending.json';_write_new(pending,raw)
    os.replace(pending,destination/'SNAPSHOT.json')
    return result
