"""Bounded operational hints over immutable observation requests.

No source acquisition, inference, admission retry or deletion of originals.
"""
from pathlib import Path
from datetime import timedelta
import fcntl,os,secrets,shutil,time
from .codec import canonical,loads,identity
from .state_fields import clock,DIGEST
from .state_storage import (MAX_ARCHIVE_BYTES,require_private_directory as _directory,
    read_private_file as _private_file)

READY='observation-capture-ready.json'
REQUEST='observation-capture-request.json'
POINTER='earthship-observation-dispatch-pointer/v1'
FIELDS=set('schema pointer_id request_sha256 request_id started_at recorded_at expires_at'.split())


def validate_pointer(value):
    if (not isinstance(value,dict) or set(value)!=FIELDS or value['schema']!=POINTER
            or value['pointer_id']!=identity({k:v for k,v in value.items() if k!='pointer_id'})
            or len(canonical(value))>1024):raise ValueError('closed observation dispatch pointer required')
    for name in ('request_sha256','request_id'):
        if not isinstance(value[name],str) or not DIGEST.fullmatch(value[name]):raise ValueError('exact observation dispatch identity required')
    started,recorded,expires=(clock(value[name]) for name in ('started_at','recorded_at','expires_at'))
    if not started<=recorded<expires<=started+timedelta(seconds=80):raise ValueError('original observation dispatch deadline required')
    return loads(canonical(value))


def pointer_for(pin,request):
    value=dict(schema=POINTER,request_sha256=pin,**{k:request[k] for k in ('request_id','started_at','recorded_at','expires_at')})
    value['pointer_id']=identity(value);return validate_pointer(value)


def read_pointer(store,name):
    if name not in (READY,REQUEST):raise ValueError('fixed observation dispatch pointer required')
    try:raw=_private_file(Path(store)/name,1024)[0]
    except FileNotFoundError:return None
    value=validate_pointer(loads(raw))
    if canonical(value)!=raw:raise ValueError('canonical observation dispatch pointer required')
    return value


def _lock(root,guard,*,wait=False):
    _directory(root);fd=os.open(root/'publication.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
    try:
        deadline=time.monotonic()+10
        while True:
            guard()
            try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);return fd
            except BlockingIOError:
                if not wait:raise
                left=deadline-time.monotonic()
                if left<=0:raise TimeoutError('bounded observation metadata claim elapsed')
                time.sleep(min(.025,left))
    except BaseException:os.close(fd);raise


def _sync(root):
    fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)


def mark_ready(*,store,request_sha256,clock_now,guard,maximum_store_bytes):
    from .observation_request import read_request
    from .weather_originals import archive_inventory
    from .state_publication import _write
    if type(maximum_store_bytes) is not int or not 1<=maximum_store_bytes<=MAX_ARCHIVE_BYTES:
        raise ValueError('bounded observation dispatch archive required')
    root=Path(store);fd=_lock(root,guard);temp=root/('.pending-'+secrets.token_hex(16))
    try:
        request,_=read_request(root,request_sha256,guard=guard);pointer=pointer_for(request_sha256,request)
        def check():
            guard()
            if not clock(request['recorded_at'])<=clock(clock_now().isoformat())<clock(request['expires_at']):
                raise ValueError('original observation readiness opportunity elapsed or future')
        check();previous=read_pointer(root,READY);claimed=read_pointer(root,REQUEST)
        for old in (previous,claimed):
            if old is not None:
                if old==pointer:return dict(status='already_ready' if old==previous else 'already_claimed',request_sha256=request_sha256)
                if clock(old['recorded_at'])>=clock(pointer['recorded_at']):raise ValueError('older observation readiness refused')
        raw=canonical(pointer);old_size=0 if previous is None else len(canonical(previous))
        if sum(size for _,size in archive_inventory(root,reserve=int(previous is None)))+max(0,len(raw)-old_size)>maximum_store_bytes:
            raise ValueError('observation readiness archive budget exhausted')
        if shutil.disk_usage(root).free<len(raw)+32*1024**2:raise ValueError('observation readiness disk reserve exhausted')
        check();_write(temp,raw);check();os.replace(temp,root/READY);_sync(root)
        if read_pointer(root,READY)!=pointer:raise ValueError('observation readiness readback differs')
        check();return dict(status='ready',request_sha256=request_sha256)
    finally:temp.unlink(missing_ok=True);os.close(fd)


def claim(*,store,guard):
    """Move one ready hint before admission; no fallback to unknown old work."""
    root=Path(store);fd=_lock(root,guard,wait=True)
    try:
        try:
            pending=read_pointer(root,READY);previous=read_pointer(root,REQUEST)
        except (ValueError,OSError):
            _retain_refused_signal(root);raise
        if pending is None:return None
        if previous is not None and previous!=pending and clock(previous['recorded_at'])>=clock(pending['recorded_at']):
            _retain_refused_signal(root)
            raise ValueError('older observation dispatch claim refused')
        before=_private_file(root/READY,1024);guard()
        if _private_file(root/READY,1024)!=before:raise ValueError('observation ready pointer changed before claim')
        os.replace(root/READY,root/REQUEST);_sync(root)
        if read_pointer(root,REQUEST)!=pending:raise ValueError('observation claim readback differs')
        return dict(status='claimed',request_sha256=pending['request_sha256'],expires_at=pending['expires_at'])
    finally:os.close(fd)


def _retain_refused_signal(root):
    """Retain malformed/older hints off PathExists; never touch their originals."""
    source=root/READY
    if not source.exists() and not source.is_symlink():return
    if source.lstat().st_uid!=os.getuid():raise ValueError('owned observation signal required')
    target=root/('.interrupted-'+secrets.token_hex(16))
    if target.exists() or target.is_symlink():raise ValueError('observation signal evidence target exists')
    os.rename(source,target);_sync(root)


def acknowledge(*,store,request_sha256,guard):
    """Remove matching operational hints only; newer hints and originals survive."""
    if not isinstance(request_sha256,str) or not DIGEST.fullmatch(request_sha256):raise ValueError('exact handled observation request required')
    root=Path(store);fd=_lock(root,guard)
    try:
        removed=[];newer=[]
        for name in (READY,REQUEST):
            pointer=read_pointer(root,name)
            if pointer is None:continue
            if pointer['request_sha256']!=request_sha256:newer.append(name);continue
            guard()
            if read_pointer(root,name)!=pointer:raise ValueError('observation acknowledgement pointer changed')
            (root/name).unlink();removed.append(name)
        if removed:_sync(root)
        return dict(status='acknowledged' if removed else 'newer_request_preserved' if newer else 'already_acknowledged',removed=removed)
    finally:os.close(fd)
