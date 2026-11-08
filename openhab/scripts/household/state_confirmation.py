"""Whole-root readback custody from the existing owner, independent of domains.

The original candidate object is insufficient publication evidence. Only a
matching actual current pointer may create this immutable confirmation. Reads of
archived confirmations do not require that historical root to remain selected.
"""
from .state_storage import acquire_publication_lock
from .state_storage import MAX_ARCHIVE_BYTES
from pathlib import Path
from hashlib import sha256
import fcntl,os,shutil
from .codec import canonical,loads,identity
from .state_fields import clock,DIGEST
from .state_contracts import validate_household_state,MAX_STATE_BYTES
from .state_storage import read_private_file,require_private_directory

SCHEMA='earthship-confirmed-shared-state/v1'
BUCKET='state-emissions'
MAX_BYTES=4096
FIELDS=set('schema state_id bundle_id state_bytes_sha256 root_published_at confirmed_at root_readback_verified issued automatic_actuation confirmation_id'.split())


def validate_marker(value):
    if (not isinstance(value,dict) or set(value)!=FIELDS or value['schema']!=SCHEMA or
            value['confirmation_id']!=identity({k:v for k,v in value.items() if k!='confirmation_id'}) or
            any(value[k] is not True for k in ('root_readback_verified','issued')) or value['automatic_actuation'] is not False or
            len(canonical(value))>MAX_BYTES):raise ValueError('closed actual root readback confirmation required')
    for key in ('state_id','state_bytes_sha256','confirmation_id'):
        if not isinstance(value[key],str) or not DIGEST.fullmatch(value[key]):raise ValueError('original root confirmation identity required')
    if value['bundle_id'] is not None and (not isinstance(value['bundle_id'],str) or not DIGEST.fullmatch(value['bundle_id'])):
        raise ValueError('original root bundle identity required')
    if clock(value['confirmed_at'])<clock(value['root_published_at']):raise ValueError('actual root readback predates publication')
    return value


def _matches(marker,state):
    validate_marker(marker)
    if (marker['state_id']!=state['state_id'] or marker['state_bytes_sha256']!=sha256(canonical(state)).hexdigest() or
            marker['root_published_at']!=state['published_at'] or
            marker['bundle_id']!=(None if state['forecast'] is None else state['forecast']['bundle_id'])):
        raise ValueError('confirmed original state bytes or bundle differ')


def read_confirmed_state(store,state_id,*,guard):
    if not isinstance(state_id,str) or not DIGEST.fullmatch(state_id):raise ValueError('original confirmed state identity required')
    root=Path(store);guard()
    directories={p:require_private_directory(p) for p in (root,root/'objects',root/BUCKET)}
    paths=(root/'objects'/(state_id+'.json'),root/BUCKET/(state_id+'.json'))
    original=read_private_file(paths[0],MAX_STATE_BYTES);confirmation=read_private_file(paths[1],MAX_BYTES)
    value=loads(original[0])
    if not isinstance(value,dict) or not isinstance(value.get('published_at'),str):raise ValueError('original archived state required')
    state=validate_household_state(value,now=value['published_at']);marker=loads(confirmation[0])
    if state['state_id']!=state_id or canonical(state)!=original[0] or canonical(marker)!=confirmation[0]:
        raise ValueError('canonical confirmed original root required')
    _matches(marker,state);guard()
    if (read_private_file(paths[0],MAX_STATE_BYTES)!=original or read_private_file(paths[1],MAX_BYTES)!=confirmation or
            any(require_private_directory(p)!=signature for p,signature in directories.items())):
        raise ValueError('original root readback custody changed')
    return marker,state


def confirm_committed_state(store,state,*,clock_now,guard,maximum_store_bytes=16*1024**2,under_lock=False):
    from .state_publication import read_current
    from .weather_originals import archive_inventory,retain_under_lock
    if type(under_lock) is not bool or type(maximum_store_bytes) is not int or not 1<=maximum_store_bytes<=MAX_ARCHIVE_BYTES:
        raise ValueError('bounded existing state retention budget required')
    state=validate_household_state(state,now=state['published_at']);root=Path(store);require_private_directory(root)
    fd=None
    try:
        if not under_lock:
            fd=os.open(root/'publication.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
            acquire_publication_lock(fd,guard=guard)
        guard()
        if read_current(root)!=state:raise ValueError('same actual current root required for confirmation')
        archived=read_private_file(root/'objects'/(state['state_id']+'.json'),MAX_STATE_BYTES)
        if archived[0]!=canonical(state):raise ValueError('same actual archived root required for confirmation')
        path=root/BUCKET/(state['state_id']+'.json')
        try:previous=read_private_file(path,MAX_BYTES)
        except FileNotFoundError:previous=None
        if previous is not None:
            marker,original=read_confirmed_state(root,state['state_id'],guard=guard)
            if original!=state or clock(marker['confirmed_at'])>clock_now():raise ValueError('future or changed original root confirmation')
            return marker
        marker=dict(schema=SCHEMA,state_id=state['state_id'],bundle_id=None if state['forecast'] is None else state['forecast']['bundle_id'],
            state_bytes_sha256=sha256(canonical(state)).hexdigest(),root_published_at=state['published_at'],
            confirmed_at=clock_now().isoformat(),root_readback_verified=True,issued=True,automatic_actuation=False)
        marker['confirmation_id']=identity(marker);_matches(marker,state);raw=canonical(marker)
        if sum(size for _,size in archive_inventory(root,reserve=1))+len(raw)>maximum_store_bytes:
            raise ValueError('state confirmation retention budget exhausted')
        if shutil.disk_usage(root).free<len(raw)+32*1024**2:raise ValueError('state confirmation disk reserve exhausted')
        guard()
        if read_current(root)!=state or read_private_file(root/'objects'/(state['state_id']+'.json'),MAX_STATE_BYTES)!=archived:
            raise ValueError('actual current root changed before confirmation')
        retain_under_lock(path,raw)
        if read_confirmed_state(root,state['state_id'],guard=guard)!=(marker,state):raise ValueError('root confirmation readback differs')
        return marker
    finally:
        if fd is not None:os.close(fd)
