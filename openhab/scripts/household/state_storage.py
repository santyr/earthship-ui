"""Private file custody and bounded recovery of interrupted immutable links.

Run link recovery only under the writer lock. Immutable bytes never change.
Unlinked partial temporaries are retained as uninterpreted interrupted evidence.
"""
import os,re,stat,fcntl
from time import monotonic,sleep
from pathlib import Path
MAX_OBJECTS=16384
# Aggregate serving inventory only. Default enumeration and graph/planner
# bounds stay unchanged; byte quotas and collection authority remain separate.
# At the observed December growth rate these inventory bounds leave
# roughly 30% time margin beyond the remaining 160 GiB quota runway.
MAX_ARCHIVE_OBJECTS=688128
# Storage enumeration is independent of the original graph/planner limit.
# Only archive inventory and interrupted-link recovery opt into this bound.
MAX_DIRECTORY_OBJECTS=327680
# Supported explicit shared-archive ceiling; callers retain their existing defaults.
# Changing the installed quota still requires an approved operational budget.
MAX_ARCHIVE_BYTES=171798691840
ARCHIVE_BUCKETS=('objects','weather-originals','weather-emissions','weather-blobs','advice-originals','state-emissions','observation-originals')
MAX_ARCHIVE_FILE=16*1024**2
# Paged read-only inventory includes aggregate charged originals plus bounded
# uncharged root controls/interrupted evidence. Flat catalogs and local graph
# planning retain MAX_OBJECTS; this does not enlarge producer directories.
MAX_CATALOG_OBJECTS=MAX_ARCHIVE_OBJECTS+MAX_OBJECTS


MAX_READER_DRAIN_SECONDS=2.0

def acquire_publication_lock(fd,*,guard):
    """Drain brief readers before mutation, within the caller's original budget.

    Retrying this nonblocking lock request never repeats publication or inference.
    A collector/long reader still refuses with the original BlockingIOError;
    the caller's deadline can refuse earlier. No queue or freshness renewal.
    """
    deadline=monotonic()+MAX_READER_DRAIN_SECONDS
    previous=None
    while True:
        guard()
        if previous is not None and monotonic()>=deadline:raise previous
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError as error:
            # A saved traceback would retain this frame, the caller's guard and
            # its frozen input buffers after successful acquisition until GC.
            # Keep the original refusal without retaining the helper frame.
            previous=error.with_traceback(None);guard()
            remaining=deadline-monotonic()
            if remaining<=0:raise
            sleep(min(0.01,remaining))
        else:
            guard();return




def _open_private_file(path, maximum, directory_fd):
    if directory_fd is None and path.absolute().resolve() != path.absolute():
        raise ValueError('resolved original file required')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory_fd)
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1
                or stat.S_IMODE(info.st_mode) != 0o600 or info.st_size > maximum):
            raise ValueError('bounded owned private file required')
    except BaseException:
        os.close(fd)
        raise
    return fd, info


def require_private_file(path, maximum):
    """Verify the ownership and size of a file another reader will open."""
    fd, _ = _open_private_file(path, maximum, None)
    os.close(fd)


def read_private_file(path,maximum,*,directory_fd=None):
    """Original private-file contract, without importing a numerical owner.

    Keep the frozen household_observation reader's exact metadata and refusal
    semantics; historical runtime bytes and replay imports remain untouched.
    """
    fd, info = _open_private_file(path, maximum, directory_fd)
    try:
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

def _entry_limit(maximum, reserve):
    if type(maximum) is not int or not 1<=maximum<=MAX_DIRECTORY_OBJECTS or type(reserve) is not int or not 0<=reserve<=maximum:
        raise ValueError('bounded directory inventory required')
    return maximum - reserve


def _scan_names(directory, limit):
    with os.scandir(directory) as children:
        for count, entry in enumerate(children, 1):
            if count > limit:
                raise ValueError('state archive object-count budget exhausted')
            yield entry.name


def iter_entries(directory, *, reserve=0, maximum=MAX_OBJECTS):
    root = Path(directory)
    return (root / name for name in _scan_names(root, _entry_limit(maximum, reserve)))


def entries(directory, *, reserve=0, maximum=MAX_OBJECTS):
    return list(iter_entries(directory, reserve=reserve, maximum=maximum))

def recover_pending_links(directory,*,maximum,maximum_entries=MAX_DIRECTORY_OBJECTS):
    limit = _entry_limit(maximum_entries, 0)
    # The last committed name and its temporary hard link can coexist
    # briefly. Read one extra entry only for this interrupted write case.
    root = Path(directory)
    # Finish counting before recovery. Keep only interrupted names during
    # normal publication, even in a full weather archive.
    count = 0
    pending = []
    for count, name in enumerate(_scan_names(root, limit + 1), 1):
        if re.fullmatch(r'\.pending-[a-f0-9]{32}', name):
            pending.append(root / name)
    overflow = count > limit
    if overflow and len(pending) != 1:
        raise ValueError('state archive object-count budget exhausted')
    for path in pending:
        info=path.lstat()
        if overflow and info.st_nlink != 2:
            raise ValueError('state archive object-count budget exhausted')
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o777!=0o600 or info.st_size>maximum:raise ValueError('unexpected interrupted state object')
        if info.st_nlink==1:
            # Keep original partial bytes, outside the committed-object namespace.
            retained=path.with_name('.interrupted-'+path.name.removeprefix('.pending-'))
            if retained.exists() or retained.is_symlink():raise ValueError('interrupted evidence target already exists')
            os.rename(path,retained)
        elif info.st_nlink==2:
            peers = []
            # Only an interrupted hard link needs an immutable peer scan.
            for name in _scan_names(root, limit + 1):
                if re.fullmatch(r'[a-f0-9]{64}\.json', name):
                    candidate = root / name
                    peer = candidate.lstat()
                    if (peer.st_dev, peer.st_ino) == (info.st_dev, info.st_ino):
                        peers.append(candidate)
            if len(peers)!=1:raise ValueError('interrupted link has no unique immutable peer')
            path.unlink()  # The complete immutable peer retains every original byte.
        else:raise ValueError('unexpected interrupted link count')
    if pending:
        fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)

OPPORTUNITY_FILES=('forecast-opportunity.json','forecast-capture-ready.json','forecast-capture-request.json',
    'observation-capture-ready.json','observation-capture-request.json')


def signature(path):
    s=path.lstat()
    return [s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]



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


def write_exclusive(path, encoded):
    """Durable staged file. The caller owns lock, rename and directory fsync."""
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:stream.write(encoded);stream.flush();os.fsync(stream.fileno())
