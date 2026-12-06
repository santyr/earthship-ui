"""Bounded dated archive acquisition; no long production lease or collection.

An optimistic complete inventory is anchored by checking its directories and
copying every mutable root control under a short shared publication lock. Later
publications may append objects or replace controls. Every indexed immutable
original must retain its original signature through copying and final closure.
Private readback hashes and signatures are bound into complete segment receipts.
"""
from pathlib import Path
from datetime import datetime,timezone
from hashlib import sha256
from time import monotonic
import os,fcntl,re,shutil,stat
from .codec import canonical,loads,identity
from .state_fields import clock,DIGEST
from .state_storage import entries,read_private_file,require_private_directory,MAX_ARCHIVE_BYTES
from .state_archive_scan import begin_capture,_index,_sources,MAX_SEGMENT_OBJECTS
from .state_archive_catalog import signature,MAX_FILE,BUCKETS
from .state_archive_snapshot import _write_new,_read_copy,_write_manifest,MAX_METADATA_BYTES

ANCHOR='earthship-shared-archive-copy-anchor/v1'
PAGED_ANCHOR='earthship-shared-archive-copy-anchor/v2'
SEGMENT='earthship-shared-archive-copy-segment/v1'
STREAMING_SEGMENT='earthship-shared-archive-copy-segment/v2'
ACQUISITION='earthship-shared-archive-resumable-acquisition/v1'
SNAPSHOT='earthship-shared-archive-snapshot/v2'
MAX_ANCHOR_SECONDS=1.0
MAX_CONTROLS=16
MAX_CONTROL_BYTES=2*1024**2
MAX_COPY_BYTES=64*1024**2
MAX_SEGMENTS=1024
ANCHOR_FIELDS=set('schema anchor_id store destination work_directory source_index_id source_index_sha256 started_at anchored_at maximum_store_bytes controls source_lease_active source_archive_modified collection_authorized automatic_actuation'.split())
CONTROL_FIELDS=set('path bytes bytes_sha256 source_signature copy_signature'.split())
ROW_FIELDS=CONTROL_FIELDS|{'position'}
SEGMENT_FIELDS=set('schema segment_id anchor_id source_index_id start stop objects source_reads_finished_at copied_at'.split())


def _now():return datetime.now(timezone.utc).isoformat()
def _pin(v):return isinstance(v,str) and DIGEST.fullmatch(v) is not None
def _sig(v):return isinstance(v,list) and len(v)==8 and all(type(n) is int and n>=0 for n in v)

def _read(path):
    before=signature(path);raw,_=read_private_file(path,MAX_FILE);value=loads(raw)
    if signature(path)!=before or canonical(value)!=raw:raise ValueError('unchanged canonical acquisition metadata required')
    return value,sha256(raw).hexdigest(),before

def _identified(value,schema,key,fields):
    if not isinstance(value,dict) or set(value)!=fields or value['schema']!=schema or value[key]!=identity({k:v for k,v in value.items() if k!=key}):
        raise ValueError('closed identified acquisition metadata required')

def _literal(path):
    path=Path(path)
    if not path.is_absolute() or path.resolve()!=path:raise ValueError('literal acquisition path required')
    return path

def _load(work,guard,*,paged=False):
    work=_literal(work);require_private_directory(work);guard()
    anchor,pin,sig=_read(work/'ANCHOR.json');_identified(anchor,PAGED_ANCHOR if paged else ANCHOR,'anchor_id',ANCHOR_FIELDS)
    index,index_pin,index_sig=_read(work/'SOURCE-INDEX.json')
    if paged:
        from .state_archive_index_pages import open_capture_index
        index=open_capture_index(work/'SOURCE-INDEX.json',manifest_sha256=index_pin,guard=guard)
    else:index=_index(index)
    if (anchor['work_directory']!=str(work) or anchor['source_index_sha256']!=index_pin or
            anchor['source_index_id']!=index['index_id'] or anchor['store']!=index['store'] or
            any(anchor[k] is not False for k in ('source_lease_active','source_archive_modified','collection_authorized','automatic_actuation')) or
            not clock(anchor['started_at'])<=clock(anchor['anchored_at']) or
            type(anchor['maximum_store_bytes']) is not int or not index['total_bytes']<=anchor['maximum_store_bytes']<=MAX_ARCHIVE_BYTES or
            (_sources(guard,root=index['parser_root'])if paged else _sources(guard))!=index['parser_sources']):raise ValueError('same bounded dated acquisition required')
    destination=_literal(anchor['destination']);require_private_directory(destination);require_private_directory(destination/'archive')
    original=_literal(index['store']);require_private_directory(original)
    if signature(original)[:4]!=index['directories']['.'][:4]:raise ValueError('same original archive directory required')
    controls={r['path']:r for r in index['files'] if r['bucket'] not in BUCKETS}
    if (not isinstance(anchor['controls'],list) or not 1<=len(anchor['controls'])<=MAX_CONTROLS or
            len(anchor['controls'])!=len(controls) or sum(r['signature'][5] for r in controls.values())>MAX_CONTROL_BYTES):
        raise ValueError('complete bounded anchored controls required')
    seen=set()
    for row in anchor['controls']:
        if (not isinstance(row,dict) or set(row)!=CONTROL_FIELDS or row['path'] not in controls or row['path'] in seen or
                not _sig(row['source_signature']) or not _sig(row['copy_signature']) or
                row['source_signature']!=controls[row['path']]['signature'] or type(row['bytes']) is not int or row['bytes']!=row['source_signature'][5] or not _pin(row['bytes_sha256'])):
            raise ValueError('same original anchored controls required')
        seen.add(row['path'])
    if {p.name for p in entries(work)}!={'ANCHOR.json','SOURCE-INDEX.json','segments','copy.lock',*(['index-pages']if paged else [])}:
        raise ValueError('complete acquisition workspace required')
    require_private_directory(work/'segments')
    pins=dict(anchor=(pin,sig),index=(index_pin,index_sig))
    if paged:pins['paged_index']=index
    return anchor,index,pins

def _close(work,anchor,index,pins,guard):
    if (_sources(guard,root=index['parser_root'])if 'paged_index'in pins else _sources(guard))!=index['parser_sources']:raise ValueError('acquisition parser source changed')
    if 'paged_index'in pins:pins['paged_index'].revalidate_metadata()
    for name,key in [('ANCHOR.json','anchor'),('SOURCE-INDEX.json','index')]:
        pin,sig=pins[key]
        if signature(work/name)!=sig:raise ValueError('acquisition metadata changed')

def _workspace_lock(work):
    path=work/'copy.lock';read_private_file(path,1)
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        info=os.fstat(fd)
        if [info.st_dev,info.st_ino,info.st_mode,info.st_uid,info.st_nlink,info.st_size,info.st_mtime_ns,info.st_ctime_ns]!=signature(path):
            raise ValueError('same private acquisition lock required')
        return fd
    except BaseException:os.close(fd);raise


def begin_copy(store,*,destination,work_directory,maximum_store_bytes,guard=lambda:None,clock_now=_now):
    return _begin_copy(store,destination=destination,work_directory=work_directory,
        maximum_store_bytes=maximum_store_bytes,guard=guard,clock_now=clock_now)


def begin_paged_copy(store,*,destination,work_directory,maximum_store_bytes,
                     guard=lambda:None,clock_now=_now,parser_root=None):
    """Use the same short control anchor with an explicit paged source index.

    Failed preparation may leave private provisional index pages; without the
    closing ANCHOR.json they are not an acquisition. Legacy APIs stay strict.
    """
    return _begin_copy(store,destination=destination,work_directory=work_directory,
        maximum_store_bytes=maximum_store_bytes,guard=guard,clock_now=clock_now,
        paged=True,parser_root=parser_root)


def _begin_copy(store,*,destination,work_directory,maximum_store_bytes,guard,
                clock_now,paged=False,parser_root=None):
    root=_literal(store);destination=_literal(destination);work=_literal(work_directory)
    paths=[root,destination,work]
    if any(a==b or a in b.parents or b in a.parents for i,a in enumerate(paths) for b in paths[i+1:]) or destination.exists() or work.exists():
        raise ValueError('new separate acquisition and snapshot directories required')
    if type(maximum_store_bytes) is not int or not 1<=maximum_store_bytes<=MAX_ARCHIVE_BYTES:
        raise ValueError('bounded acquisition byte budget required')
    require_private_directory(root);started=clock_now()
    if paged:
        from .state_archive_index_pages import begin_capture_pages
        index=begin_capture_pages(root,directory=work,guard=guard,parser_root=parser_root)
    else:index=begin_capture(root,guard=guard)
    if index['total_bytes']>maximum_store_bytes:raise ValueError('acquisition byte budget exhausted')
    controls=[r for r in index['files'] if r['bucket'] not in BUCKETS]
    if not 1<=len(controls)<=MAX_CONTROLS or sum(r['signature'][5] for r in controls)>MAX_CONTROL_BYTES:
        raise ValueError('bounded complete control anchor required')
    if shutil.disk_usage(destination.parent).free<index['total_bytes']+64*1024**2:
        raise ValueError('acquisition disk reserve exhausted')
    locked=next((r for r in controls if r['path']=='publication.lock'),None);buffers=[]
    if locked is None:raise ValueError('original publication lock required')
    fd=os.open(root/'publication.lock',os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as lock:
        fcntl.flock(lock,fcntl.LOCK_SH|fcntl.LOCK_NB);deadline=monotonic()+MAX_ANCHOR_SECONDS
        def short_guard():
            guard()
            if monotonic()>=deadline:raise TimeoutError('short original control-anchor deadline')
        info=os.fstat(lock.fileno())
        if [info.st_dev,info.st_ino,info.st_mode,info.st_uid,info.st_nlink,info.st_size,info.st_mtime_ns,info.st_ctime_ns]!=locked['signature']:
            raise ValueError('same original publication lock required')
        for name,sig in index['directories'].items():
            short_guard()
            if signature(root/name)!=sig:raise ValueError('archive changed before control anchor')
        for row in controls:
            short_guard();path=root/row['path']
            if signature(path)!=row['signature']:raise ValueError('original control changed before anchor')
            raw,_=read_private_file(path,MAX_FILE)
            if signature(path)!=row['signature'] or len(raw)!=row['signature'][5]:raise ValueError('original control changed during anchor')
            buffers.append((row,raw))
        for name,sig in index['directories'].items():
            short_guard()
            if signature(root/name)!=sig:raise ValueError('archive changed during control anchor')
        for row in controls:
            short_guard()
            if signature(root/row['path'])!=row['signature']:raise ValueError('original control changed before anchor close')
        short_guard();anchored=clock_now();short_guard()
    # All private writes and all immutable-original bulk copying are unlocked.
    guard();destination.mkdir(mode=0o700);archive=destination/'archive';archive.mkdir(mode=0o700)
    for name in index['directories']:
        if name!='.':(archive/name).mkdir(mode=0o700)
    anchored_rows=[]
    for row,raw in buffers:
        guard();target=archive/row['path'];_write_new(target,raw)
        anchored_rows.append(dict(path=row['path'],bytes=len(raw),bytes_sha256=sha256(raw).hexdigest(),source_signature=row['signature'],copy_signature=signature(target)))
    if not paged:work.mkdir(mode=0o700)
    (work/'segments').mkdir(mode=0o700);_write_new(work/'copy.lock',b'')
    if paged:
        guard();index.revalidate_metadata();index_pin=index.manifest_sha256
    else:
        raw=canonical(index);_write_new(work/'SOURCE-INDEX.json',raw);index_pin=sha256(raw).hexdigest()
    anchor=dict(schema=PAGED_ANCHOR if paged else ANCHOR,store=str(root),destination=str(destination),work_directory=str(work),source_index_id=index['index_id'],source_index_sha256=index_pin,started_at=started,anchored_at=anchored,maximum_store_bytes=maximum_store_bytes,controls=anchored_rows,source_lease_active=False,source_archive_modified=False,collection_authorized=False,automatic_actuation=False)
    anchor['anchor_id']=identity(anchor);_write_new(work/'ANCHOR.json',canonical(anchor));return anchor


def _read_original(path,maximum,*,read_mode,guard):
    if read_mode=='buffered/v1':return read_private_file(path,maximum)
    if read_mode!='rwf_dontcache/v1':raise ValueError('explicit original copy read mode required')
    path=_literal(path);guard();fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        info=os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_nlink!=1
                or stat.S_IMODE(info.st_mode)!=0o600 or info.st_size>maximum):raise ValueError('bounded owned private file required')
        metadata=lambda item:(item.st_dev,item.st_ino,item.st_mode,item.st_size,item.st_mtime_ns,item.st_ctime_ns)
        buffer=bytearray(65536);chunks=[];offset=0
        while offset<info.st_size:
            guard();count=os.preadv(fd,[memoryview(buffer)[:min(len(buffer),info.st_size-offset)]],offset,0x80)
            if count<=0:raise ValueError('complete original copy bytes required')
            chunks.append(bytes(memoryview(buffer)[:count]));offset+=count
        if os.preadv(fd,[memoryview(buffer)[:1]],offset,0x80) or metadata(os.fstat(fd))!=metadata(info):raise ValueError('original private file changed')
        return b''.join(chunks),metadata(info)
    finally:os.close(fd)


def _copy_objects(anchor,index,selected,*,guard,source_read_mode='buffered/v1'):
    """One bounded original/control copy engine for contiguous or sparse work."""
    if not isinstance(selected,(list,tuple)) or not 1<=len(selected)<=MAX_SEGMENT_OBJECTS:
        raise ValueError('bounded explicit selected original copy rows required')
    positions=[]
    for position,row in selected:
        if type(position) is not int or not 0<=position<len(index['files']) or row!=index['files'][position]:
            raise ValueError('same indexed original copy position required')
        positions.append(position)
    if positions!=sorted(set(positions)) or sum(row['signature'][5] for _,row in selected)>MAX_COPY_BYTES:
        raise ValueError('bounded ordered original copy selection required')
    controls={r['path']:r for r in anchor['controls']};source=Path(index['store']);archive=Path(anchor['destination'])/'archive';objects=[]
    for position,row in selected:
        guard();target=archive/row['path']
        _literal(target.parent);require_private_directory(target.parent)
        if row['path'] in controls:
            control=controls[row['path']];before=signature(target);raw=_read_copy(target)
            if before!=control['copy_signature'] or signature(target)!=before or sha256(raw).hexdigest()!=control['bytes_sha256']:
                raise ValueError('anchored private control changed')
        else:
            path=source/row['path']
            if signature(path)!=row['signature']:raise ValueError('indexed immutable original changed before copy')
            raw,_=_read_original(path,MAX_FILE,read_mode=source_read_mode,guard=guard)
            if signature(path)!=row['signature'] or len(raw)!=row['signature'][5]:raise ValueError('indexed immutable original changed during copy')
            if not target.exists():_write_new(target,raw)
            before=signature(target)
            if _read_copy(target)!=raw or signature(target)!=before:raise ValueError('private original copy differs')
        objects.append(dict(position=position,path=row['path'],bytes=len(raw),bytes_sha256=sha256(raw).hexdigest(),source_signature=row['signature'],copy_signature=before))
    return objects


def copy_segment(work_directory,*,anchor_id,start,stop,guard=lambda:None,clock_now=_now,source_read_mode='buffered/v1'):
    return _copy_segment(work_directory,anchor_id=anchor_id,start=start,stop=stop,
        guard=guard,clock_now=clock_now,source_read_mode=source_read_mode)


def copy_paged_segment(work_directory,*,anchor_id,start,stop,guard=lambda:None,
                       clock_now=_now,source_read_mode='buffered/v1'):
    """Actual full-copy receipt with an explicit paged anchor."""
    return _copy_segment(work_directory,anchor_id=anchor_id,start=start,stop=stop,
        guard=guard,clock_now=clock_now,source_read_mode=source_read_mode,paged=True)


def copy_paged_segments(work_directory,*,anchor_id,ranges,guard=lambda:None,
                        clock_now=_now,source_read_mode='buffered/v1'):
    """Verify one paged index for up to eight ordinary bounded copy receipts."""
    return _copy_segments(work_directory,anchor_id=anchor_id,ranges=ranges,guard=guard,
        clock_now=clock_now,source_read_mode=source_read_mode,paged=True)


def _copy_segment(work_directory,*,anchor_id,start,stop,guard,clock_now,
                   source_read_mode,paged=False):
    return _copy_segments(work_directory,anchor_id=anchor_id,ranges=[(start,stop)],
        guard=guard,clock_now=clock_now,source_read_mode=source_read_mode,paged=paged)[0]


def _copy_segments(work_directory,*,anchor_id,ranges,guard,clock_now,source_read_mode,paged):
    if source_read_mode not in ('buffered/v1','rwf_dontcache/v1'):
        raise ValueError('explicit original copy read mode required')
    if not isinstance(ranges,(list,tuple)) or not 1<=len(ranges)<=8:
        raise ValueError('bounded acquisition copy batch required')
    ranges=tuple(tuple(pair) if isinstance(pair,(list,tuple)) else () for pair in ranges)
    if any(len(pair)!=2 or any(type(i) is not int for i in pair) for pair in ranges):
        raise ValueError('bounded explicit archive scan segment required')
    if any(before[1]>after[0] for before,after in zip(ranges,ranges[1:])):
        raise ValueError('ordered nonoverlapping copy segments required')
    if source_read_mode!='buffered/v1':
        runtime_path=Path(__file__).resolve();runtime_before=signature(runtime_path);runtime_pin=sha256(runtime_path.read_bytes()).hexdigest()
    work=_literal(work_directory);fd=_workspace_lock(work)
    try:
        anchor,index,pins=_load(work,guard,paged=paged)
        if not _pin(anchor_id) or anchor['anchor_id']!=anchor_id:
            raise ValueError('explicit original acquisition anchor required')
        if len(entries(work/'segments'))+len(ranges)>MAX_SEGMENTS:
            raise ValueError('copy segment count exhausted')
        selections=[]
        for start,stop in ranges:
            if not 0<=start<stop<=len(index['files']) or stop-start>MAX_SEGMENT_OBJECTS:
                raise ValueError('bounded explicit copy segment required')
            selected=index['files'][start:stop]
            if sum(r['signature'][5] for r in selected)>MAX_COPY_BYTES:
                raise ValueError('copy segment byte budget exhausted')
            receipt=work/'segments'/('segment-%08d-%08d.json'%(start,stop))
            if receipt.exists():raise ValueError('copy segment already committed')
            selections.append((start,stop,selected,receipt))
        controls={r['path'] for r in anchor['controls']}
        source=Path(index['store']);archive=Path(anchor['destination'])/'archive'
        completed=[]
        for start,stop,selected,receipt in selections:
            objects=_copy_objects(anchor,index,list(enumerate(selected,start)),guard=guard,source_read_mode=source_read_mode)
            finished=clock_now()
            value=dict(schema=SEGMENT,anchor_id=anchor['anchor_id'],source_index_id=index['index_id'],
                start=start,stop=stop,objects=objects,source_reads_finished_at=finished,copied_at=clock_now())
            if source_read_mode!='buffered/v1':
                value.update(schema=STREAMING_SEGMENT,source_read_mode=source_read_mode,
                    reader_runtime=dict(path=str(runtime_path),sha256=runtime_pin,signature=runtime_before))
            value['segment_id']=identity(value)
            raw=canonical(value)
            if len(raw)>MAX_FILE:raise ValueError('bounded copy receipt required')
            completed.append((receipt,value,raw))
        # All supplied callbacks finish before checking the original and
        # copied files that authorize these ordinary per-segment receipts.
        _close(work,anchor,index,pins,guard)
        if source_read_mode!='buffered/v1' and (signature(runtime_path)!=runtime_before
                or sha256(runtime_path.read_bytes()).hexdigest()!=runtime_pin):
            raise ValueError('original acquisition reader changed')
        for _,value,_ in completed:
            for row in value['objects']:
                if row['path'] not in controls and signature(source/row['path'])!=row['source_signature']:
                    raise ValueError('immutable original changed before segment close')
                if signature(archive/row['path'])!=row['copy_signature']:
                    raise ValueError('private copy changed before segment close')
        for receipt,_,raw in completed:
            _write_new(receipt,raw)
        return [value for _,value,_ in completed]
    finally:os.close(fd)


def validate_acquisition(value):
    try:return _validate_acquisition(value)
    except (KeyError,TypeError,AttributeError,IndexError) as error:
        raise ValueError('closed resumable acquisition provenance required') from error


def _validate_acquisition(value):
    """Closed provenance for a completed snapshot; no original code execution."""
    acquisition=value['acquisition']
    if not isinstance(acquisition,dict) or set(acquisition)!=set('schema anchor segments'.split()) or acquisition['schema']!=ACQUISITION:
        raise ValueError('closed resumable acquisition provenance required')
    anchor=acquisition['anchor'];_identified(anchor,ANCHOR,'anchor_id',ANCHOR_FIELDS)
    source=value['source_index'];private=value['archive_index'];refs=acquisition['segments']
    if (anchor['source_index_id']!=source['index_id'] or anchor['source_index_sha256']!=sha256(canonical(source)).hexdigest() or
            anchor['store']!=source['store'] or anchor['destination']!=str(Path(private['store']).parent) or
            anchor['maximum_store_bytes']!=value['maximum_store_bytes'] or anchor['started_at']!=value['capture_started_at'] or
            not clock(anchor['started_at'])<=clock(anchor['anchored_at'])<=clock(value['source_capture_finished_at'])<=clock(value['completed_at']) or
            any(anchor[k] is not False for k in ('source_lease_active','source_archive_modified','collection_authorized','automatic_actuation')) or
            not isinstance(refs,list) or not 1<=len(refs)<=MAX_SEGMENTS):raise ValueError('same dated source acquisition required')
    position=0
    for ref in refs:
        if (not isinstance(ref,dict) or set(ref)!=set('start stop segment_id bytes_sha256'.split()) or
                type(ref['start']) is not int or type(ref['stop']) is not int or ref['start']!=position or
                not position<ref['stop']<=len(source['files']) or ref['stop']-position>MAX_SEGMENT_OBJECTS or
                not _pin(ref['segment_id']) or not _pin(ref['bytes_sha256'])):raise ValueError('complete ordered acquisition segments required')
        position=ref['stop']
    if position!=len(source['files']):raise ValueError('complete dated acquisition coverage required')
    source_controls={r['path']:r for r in source['files'] if r['bucket'] not in BUCKETS};copies={r['path']:r for r in private['files']}
    controls=anchor['controls']
    if (not isinstance(controls,list) or not 1<=len(controls)<=MAX_CONTROLS or len(controls)!=len(source_controls) or
            sum(r['signature'][5] for r in source_controls.values())>MAX_CONTROL_BYTES):raise ValueError('complete original control anchor required')
    seen=set()
    for row in controls:
        if (not isinstance(row,dict) or set(row)!=CONTROL_FIELDS or row['path'] in seen or row['path'] not in source_controls or row['path'] not in copies or
                row['source_signature']!=source_controls[row['path']]['signature'] or row['copy_signature']!=copies[row['path']]['signature'] or
                not _sig(row['source_signature']) or not _sig(row['copy_signature']) or not _pin(row['bytes_sha256']) or
                type(row['bytes']) is not int or row['bytes']!=row['source_signature'][5] or row['bytes_sha256']!=value['file_sha256'].get(row['path'])):
            raise ValueError('original anchored control bytes required')
        seen.add(row['path'])
    return acquisition


def finish_copy(work_directory,*,anchor_id,segments,guard=lambda:None,clock_now=_now):
    """Close all receipt coverage and signatures; publish only after completion.

    Each receipt proves private byte readback in its bounded copy job. Final
    signatures prove no copied file changed since that check. This phase does
    not repeat all bulk reads or hold any production publication lock.
    """
    work=_literal(work_directory);fd=_workspace_lock(work)
    try:
        anchor,index,pins=_load(work,guard);destination=Path(anchor['destination']);archive=destination/'archive'
        if not _pin(anchor_id) or anchor['anchor_id']!=anchor_id:raise ValueError('explicit original acquisition anchor required')
        if not isinstance(segments,list) or not 1<=len(segments)<=MAX_SEGMENTS:raise ValueError('explicit pinned acquisition segments required')
        raw=canonical(dict(segments=segments))
        if len(raw)>MAX_FILE:raise ValueError('bounded pinned acquisition segments required')
        expected=loads(raw)['segments']
        if (destination/'SNAPSHOT.json').exists():raise ValueError('snapshot already completed')
        paths=sorted(entries(work/'segments'))
        if not 1<=len(paths)<=MAX_SEGMENTS:raise ValueError('bounded complete copy receipts required')
        copied={};refs=[];position=0;metadata=0;finished=clock(anchor['anchored_at']);receipt_pins=[]
        if len(paths)!=len(expected):raise ValueError('complete pinned acquisition segments required')
        for path,ref in zip(paths,expected):
            guard();part,pin,sig=_read(path);metadata+=sig[5]
            if (not isinstance(ref,dict) or set(ref)!=set('start stop segment_id bytes_sha256'.split()) or
                    ref!=dict(start=part.get('start'),stop=part.get('stop'),segment_id=part.get('segment_id'),bytes_sha256=pin)):
                raise ValueError('same explicitly pinned acquisition receipt required')
            if metadata>MAX_METADATA_BYTES:raise ValueError('copy receipt metadata budget exhausted')
            if part.get('schema')==STREAMING_SEGMENT:
                _identified(part,STREAMING_SEGMENT,'segment_id',SEGMENT_FIELDS|{'source_read_mode','reader_runtime'})
                runtime=part['reader_runtime']
                if (part['source_read_mode']!='rwf_dontcache/v1' or not isinstance(runtime,dict) or set(runtime)!={'path','sha256','signature'}
                        or not isinstance(runtime['path'],str) or not Path(runtime['path']).is_absolute()
                        or not _pin(runtime['sha256']) or not _sig(runtime['signature'])):raise ValueError('explicit bounded copy reader runtime required')
            else:_identified(part,SEGMENT,'segment_id',SEGMENT_FIELDS)
            start=part['start'];stop=part['stop']
            if (type(start) is not int or type(stop) is not int or start!=position or not start<stop<=len(index['files']) or stop-start>MAX_SEGMENT_OBJECTS or
                    path.name!='segment-%08d-%08d.json'%(start,stop) or part['anchor_id']!=anchor['anchor_id'] or part['source_index_id']!=index['index_id'] or
                    not isinstance(part['objects'],list) or len(part['objects'])!=stop-start or
                    sum(r['signature'][5] for r in index['files'][start:stop])>MAX_COPY_BYTES or
                    not clock(anchor['anchored_at'])<=clock(part['source_reads_finished_at'])<=clock(part['copied_at'])<=clock(clock_now())):
                raise ValueError('closed complete original copy receipt required')
            for n,(row,original) in enumerate(zip(part['objects'],index['files'][start:stop]),start):
                if (not isinstance(row,dict) or set(row)!=ROW_FIELDS or type(row['position']) is not int or row['position']!=n or row['path']!=original['path'] or
                        not _sig(row['source_signature']) or not _sig(row['copy_signature']) or
                        row['source_signature']!=original['signature'] or type(row['bytes']) is not int or row['bytes']!=original['signature'][5] or not _pin(row['bytes_sha256'])):
                    raise ValueError('exact indexed original copy receipt required')
                if signature(archive/row['path'])!=row['copy_signature']:raise ValueError('private copy changed after readback')
                copied[row['path']]=dict(signature=row['copy_signature'],pin=row['bytes_sha256'])
            finished=max(finished,clock(part['source_reads_finished_at']));position=stop
            refs.append(dict(start=start,stop=stop,segment_id=part['segment_id'],bytes_sha256=pin));receipt_pins.append((path,sig))
        if position!=len(index['files']):raise ValueError('complete copy coverage required')
        controls={r['path'] for r in anchor['controls']};source=Path(index['store'])
        for row in index['files']:
            guard()
            if row['path'] not in controls and signature(source/row['path'])!=row['signature']:raise ValueError('original immutable source changed before final close')
        private=begin_capture(archive,guard=guard)
        if (set(private['directories'])!=set(index['directories']) or private['total_bytes']!=index['total_bytes'] or
                [(r['path'],r['bucket'],r['signature'][5]) for r in private['files']]!=[(r['path'],r['bucket'],r['signature'][5]) for r in index['files']] or
                any(r['signature']!=copied[r['path']]['signature'] for r in private['files'])):
            raise ValueError('complete unchanged private copy inventory required')
        _close(work,anchor,index,pins,guard)
        if sorted(entries(work/'segments'))!=paths or any(signature(path)!=sig for path,sig in receipt_pins):raise ValueError('copy receipts changed during final close')
        value=dict(schema=SNAPSHOT,source_index=index,archive_index=private,file_sha256={p:r['pin'] for p,r in copied.items()},
            capture_started_at=anchor['started_at'],source_capture_finished_at=finished.isoformat(),completed_at=clock_now(),
            maximum_store_bytes=anchor['maximum_store_bytes'],source_lease_active=False,source_archive_modified=False,
            live_consumer_inventory_qualified=False,collection_authorized=False,automatic_actuation=False,
            acquisition=dict(schema=ACQUISITION,anchor=anchor,segments=refs))
        value['snapshot_id']=identity(value);validate_acquisition(value)
        guard();raw=_write_manifest(value,destination,guard,paged=True)
        # Complete every supplied callback before the terminal signature checks.
        # No callback can rewrite an earlier original after it has been checked.
        _close(work,anchor,index,pins,guard);guard()
        for row in private['files']:
            if signature(archive/row['path'])!=row['signature']:raise ValueError('private snapshot changed before publication')
        for name,sig in private['directories'].items():
            if signature(archive/name)!=sig:raise ValueError('private snapshot namespace changed before publication')
        for row in index['files']:
            if row['path'] not in controls and signature(source/row['path'])!=row['signature']:raise ValueError('original immutable source changed before publication')
        for name,part in [('ANCHOR.json','anchor'),('SOURCE-INDEX.json','index')]:
            if signature(work/name)!=pins[part][1]:raise ValueError('acquisition metadata changed before publication')
        for name,pin in index['parser_sources'].items():
            if signature(Path(index['parser_root'])/name)!=pin['signature']:raise ValueError('acquisition parser changed before publication')
        if sorted(entries(work/'segments'))!=paths or any(signature(path)!=sig for path,sig in receipt_pins):raise ValueError('copy receipts changed before publication')
        manifest=loads(raw)
        metadata_refs=[manifest['source_index'],manifest['archive_index'],*manifest['digest_pages']]
        if {p.name for p in entries(destination)}!={'archive',*(ref['name'] for ref in metadata_refs)}:raise ValueError('complete snapshot metadata namespace required')
        for ref in metadata_refs:
            part,metadata=read_private_file(destination/ref['name'],MAX_FILE)
            if len(part)!=ref['bytes'] or sha256(part).hexdigest()!=ref['bytes_sha256']:raise ValueError('snapshot metadata changed before publication')
        _write_new(destination/'SNAPSHOT.pending.json',raw);os.replace(destination/'SNAPSHOT.pending.json',destination/'SNAPSHOT.json')
        return value
    finally:os.close(fd)
