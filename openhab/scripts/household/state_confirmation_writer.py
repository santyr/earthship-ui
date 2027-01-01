"""Commit proof of actual pointer readback under the existing publication lock."""
from pathlib import Path
from hashlib import sha256
import os
import shutil
from .codec import canonical, identity
from .state_fields import clock
from .state_storage import (
    MAX_ARCHIVE_BYTES, acquire_publication_lock, read_private_file, require_private_directory,
)
from .state_contracts import MAX_STATE_BYTES
from .state_pointer import read_current, validate_original_state
from .state_confirmation import BUCKET, MAX_BYTES, SCHEMA, _matches, read_confirmed_state


def confirm_committed_state(store,state,*,clock_now,guard,maximum_store_bytes=16*1024**2,under_lock=False):
    from .weather_originals import archive_size,retain_under_lock
    if type(under_lock) is not bool or type(maximum_store_bytes) is not int or not 1<=maximum_store_bytes<=MAX_ARCHIVE_BYTES:
        raise ValueError('bounded existing state retention budget required')
    state=validate_original_state(state);root=Path(store);require_private_directory(root)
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
        if archive_size(root,reserve=1)+len(raw)>maximum_store_bytes:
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
