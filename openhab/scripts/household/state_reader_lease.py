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
from household_observation import _directory as require_private_directory


@contextmanager
def publication_reader(store, *, guard=lambda: None):
    root = Path(store)
    directory = require_private_directory(root)
    path = root/'publication.lock'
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
        fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        verify()
        try:
            yield verify
        finally:
            verify()
    finally:
        os.close(fd)
