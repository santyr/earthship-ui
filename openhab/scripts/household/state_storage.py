"""Private file custody and bounded recovery of interrupted immutable links.

Run link recovery only under the writer lock. Immutable bytes never change.
Unlinked partial temporaries are retained as uninterpreted interrupted evidence.
"""
import os,re,stat
from pathlib import Path
MAX_OBJECTS=16384
# Explicit storage enumeration; graph/planner and default callers stay bounded
# by MAX_OBJECTS. This does not change any installed serving or byte quota.
MAX_DIRECTORY_OBJECTS=32768
# Aggregate serving inventory only. Keep original per-directory, graph and
# planner bounds; byte/disk quotas and collection authority remain separate.
MAX_ARCHIVE_OBJECTS=32768
# Supported explicit shared-archive ceiling; callers retain their existing defaults.
# Changing the installed quota still requires an approved operational budget.
MAX_ARCHIVE_BYTES=4*1024**3
OPPORTUNITY_FILES=('forecast-opportunity.json','forecast-capture-ready.json','forecast-capture-request.json',
    'observation-capture-ready.json','observation-capture-request.json')


def read_private_file(path,maximum,*,directory_fd=None):
    """Original private-file contract, without importing a numerical owner.

    Keep the frozen household_observation reader's exact metadata and refusal
    semantics; historical runtime bytes and replay imports remain untouched.
    """
    if directory_fd is None and path.absolute().resolve()!=path.absolute():raise ValueError('resolved original file required')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=directory_fd)
    try:
        info=os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_nlink!=1 or stat.S_IMODE(info.st_mode)!=0o600 or info.st_size>maximum:
            raise ValueError('bounded owned private file required')
        raw=os.read(fd,maximum+1)
        if len(raw)>maximum:raise ValueError('private file exceeds bound')
        after=os.fstat(fd)
        metadata=lambda item:(item.st_dev,item.st_ino,item.st_mode,item.st_size,item.st_mtime_ns,item.st_ctime_ns)
        if metadata(after)!=metadata(info):raise ValueError('original private file changed')
        return raw,metadata(info)
    finally:os.close(fd)


def require_private_directory(path):
    """Original resolved, owned 0700 directory contract."""
    if path.absolute().resolve()!=path.absolute():raise ValueError('resolved cache directory required')
    info=path.stat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.getuid() or stat.S_IMODE(info.st_mode)!=0o700:
        raise ValueError('owned private cache directory required')
    return info.st_dev,info.st_ino,info.st_mode

def entries(directory,*,reserve=0,maximum=MAX_OBJECTS):
    if type(maximum) is not int or not 1<=maximum<=MAX_DIRECTORY_OBJECTS or type(reserve) is not int or not 0<=reserve<=maximum:
        raise ValueError('bounded directory inventory required')
    result=[]
    for path in Path(directory).iterdir():
        if len(result)>=maximum-reserve:raise ValueError('state archive object-count budget exhausted')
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
