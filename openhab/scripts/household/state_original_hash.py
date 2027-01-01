"""Bounded original-byte hashing using Linux's best-effort cache hint.

This does not request eviction of preexisting pages, substitute copies or relax byte/signature
checks. Unsupported hosts refuse the explicit mode; there is no fallback.
"""
import os
import stat
from pathlib import Path
from hashlib import sha256
from .state_storage import signature, MAX_ARCHIVE_FILE as MAX_FILE

MODE = 'rwf_dontcache/v1'
RWF_DONTCACHE = 0x80  # linux/fs.h; Linux 6.14+ preadv2 flag.
CHUNK_BYTES = 64 * 1024


def original_sha256(path, *, expected_signature, maximum=MAX_FILE, guard=lambda: None):
    path = Path(path)
    if (type(maximum) is not int or not 0 < maximum <= MAX_FILE or
            not isinstance(expected_signature, list) or len(expected_signature) != 8 or
            any(type(value) is not int for value in expected_signature) or
            not path.is_absolute() or path.resolve() != path or not hasattr(os, 'preadv')):
        raise ValueError('bounded literal original and uncached read support required')
    expected_signature = list(expected_signature)
    guard()
    if signature(path) != expected_signature:
        raise ValueError('original signature changed before hash read')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    metadata = lambda s: [s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_nlink,
                          s.st_size, s.st_mtime_ns, s.st_ctime_ns]
    try:
        before = os.fstat(fd)
        if (metadata(before) != expected_signature or not stat.S_ISREG(before.st_mode) or
                before.st_uid != os.getuid() or before.st_nlink != 1 or
                stat.S_IMODE(before.st_mode) != 0o600 or before.st_size > maximum):
            raise ValueError('unchanged bounded owned private original required')
        buffer = bytearray(CHUNK_BYTES)
        view = memoryview(buffer)
        offset = 0
        digest = sha256()
        while offset < before.st_size:
            guard()
            length = min(CHUNK_BYTES, before.st_size - offset)
            count = os.preadv(fd, [view[:length]], offset, RWF_DONTCACHE)
            if type(count) is not int or not 0 < count <= length:
                raise ValueError('complete original byte stream required')
            digest.update(view[:count])
            offset += count
        guard()
        if os.preadv(fd, [view[:1]], offset, RWF_DONTCACHE) != 0:
            raise ValueError('original grew during hash read')
        if metadata(os.fstat(fd)) != expected_signature or signature(path) != expected_signature:
            raise ValueError('original changed during hash read')
        return digest.hexdigest()
    finally:
        os.close(fd)
