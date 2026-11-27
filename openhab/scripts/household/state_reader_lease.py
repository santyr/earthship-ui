"""Short reader leases on the existing publication/collection owner lock.

The lease spans acquisition through durable consumer registration (or rollback).
It authorizes no collection and creates no files. Collectors must take this same
lock exclusively and discover database roots after acquiring it, not before.
"""
from contextlib import contextmanager
from pathlib import Path
import fcntl
import os
import stat
from .state_storage import require_private_directory

PACKED_HANDOFF_LOCK = 'packed-handoff.lock'


@contextmanager
def _archive_lock(store, *, operation, guard, lock_name):
    root = Path(store)
    directory = require_private_directory(root)
    path = root/lock_name
    guard()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    try:
        opened = os.fstat(fd)
        if (not stat.S_ISREG(opened.st_mode) or opened.st_uid != os.getuid()
                or stat.S_IMODE(opened.st_mode) != 0o600 or opened.st_nlink != 1):
            raise ValueError('existing private publication lock required')
        def verify():
            guard()
            current = path.lstat()
            if (require_private_directory(root) != directory
                    or (current.st_dev,current.st_ino,current.st_mode,current.st_uid,current.st_nlink)
                    != (opened.st_dev,opened.st_ino,opened.st_mode,opened.st_uid,opened.st_nlink)):
                raise ValueError('publication reader lock identity changed')
        fcntl.flock(fd, operation | fcntl.LOCK_NB)
        verify()
        try:
            yield verify
        finally:
            verify()
    finally:
        os.close(fd)


def publication_reader(store, *, guard=lambda: None):
    return _archive_lock(store, operation=fcntl.LOCK_SH, guard=guard, lock_name='publication.lock')


def publication_exclusive(store, *, guard=lambda: None):
    """Exclude participating readers and the existing publisher; no deletion."""
    return _archive_lock(store, operation=fcntl.LOCK_EX, guard=guard, lock_name='publication.lock')


def packed_handoff_reader(store, *, guard=lambda: None):
    """Hold the paired rollover out while allowing normal publication locks."""
    return _archive_lock(store, operation=fcntl.LOCK_SH, guard=guard, lock_name=PACKED_HANDOFF_LOCK)
