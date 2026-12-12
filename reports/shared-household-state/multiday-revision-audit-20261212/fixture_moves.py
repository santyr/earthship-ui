"""Standalone archive file primitives from the selected scorer for isolated drills."""
import ctypes,os
from hashlib import sha256
from household.state_archive_catalog import MAX_FILE
from household.state_storage import signature
from household_observation import _private_file

def _original(path,row,*,exact=False):
    before=signature(path)
    # Rename may change ctime; the original inode, owner, mode, single link,
    # size, mtime and every byte must survive quarantine and restoration.
    if before[:7]!=row['signature'][:7] or exact and before!=row['signature']:
        raise ValueError('collection original signature changed')
    raw,_=_private_file(path,MAX_FILE)
    if signature(path)!=before or len(raw)!=row['bytes'] or sha256(raw).hexdigest()!=row['bytes_sha256']:
        raise ValueError('collection original bytes changed')
    return before

def _rename(source,destination):
    """Atomic two-directory rename with no destination replacement."""
    rename=getattr(ctypes.CDLL(None,use_errno=True),'renameat2',None)
    if rename is None:raise ValueError('no-clobber collection rename unavailable')
    rename.argtypes=(ctypes.c_int,ctypes.c_char_p,ctypes.c_int,ctypes.c_char_p,ctypes.c_uint)
    rename.restype=ctypes.c_int
    left=os.open(source.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        right=os.open(destination.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:
            if rename(left,os.fsencode(source.name),right,os.fsencode(destination.name),1):
                code=ctypes.get_errno();raise OSError(code,os.strerror(code))
            os.fsync(left);os.fsync(right)
        finally:os.close(right)
    finally:os.close(left)

def _exists(path):return path.exists() or path.is_symlink()
