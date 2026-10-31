"""Bounded recovery of this owner's interrupted immutable-object links.

Call only under the store's writer lock. Immutable bytes are never changed.
Unlinked partial temporaries are retained as uninterpreted interrupted evidence.
"""
import os,re,stat
from pathlib import Path
MAX_OBJECTS=16384

def entries(directory,*,reserve=0):
    result=[]
    for path in Path(directory).iterdir():
        if len(result)>=MAX_OBJECTS-reserve:raise ValueError('state archive object-count budget exhausted')
        result.append(path)
    return result

def recover_pending_links(directory,*,maximum):
    paths=entries(directory);pending=[p for p in paths if re.fullmatch(r'\.pending-[a-f0-9]{32}',p.name)]
    for path in pending:
        info=path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o777!=0o600 or info.st_size>maximum:raise ValueError('unexpected interrupted state object')
        if info.st_nlink==1:
            # Keep original partial bytes, outside the committed-object namespace.
            retained=path.with_name('.interrupted-'+path.name.removeprefix('.pending-'))
            if retained.exists() or retained.is_symlink():raise ValueError('interrupted evidence target already exists')
            os.rename(path,retained)
        elif info.st_nlink==2:
            peers=[p for p in paths if re.fullmatch('[a-f0-9]{64}\\.json',p.name) and (p.lstat().st_dev,p.lstat().st_ino)==(info.st_dev,info.st_ino)]
            if len(peers)!=1:raise ValueError('interrupted link has no unique immutable peer')
            path.unlink()  # The complete immutable peer retains every original byte.
        else:raise ValueError('unexpected interrupted link count')
    if pending:
        fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
