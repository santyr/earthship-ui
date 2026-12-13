"""Immutable optional receiver outcomes, separate from production scores."""
from contextlib import contextmanager
import json
import os
import shutil
import sqlite3
import stat
from weather_learning.contracts import canonical, digest, identity
from weather_learning.shadow_capacity import MIN_FREE_BYTES
from weather_learning.station_wind_projection import MAX_BYTES

DATABASE = 'receiver-wind.sqlite3'
LIMIT = 256 * 1024**2
SIZES = {'projection': MAX_BYTES, 'assessment': 128*1024}


class ReceiverStore:
    def __init__(self, state):
        self.root = state.root
        if (not self.root.is_absolute() or self.root.resolve() != self.root
                or self.root.stat().st_uid != os.getuid() or self.root.stat().st_mode & 0o077):
            raise ValueError('private weather owner required')
        self.path = self.root / DATABASE

    @contextmanager
    def connect(self, *, write=False):
        if write and shutil.disk_usage(self.root).free < MIN_FREE_BYTES + 2 * MAX_BYTES:
            raise ValueError('receiver disk reserve exhausted')
        flags = os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK
        flags |= os.O_RDWR | os.O_CREAT if write else os.O_RDONLY
        fd = os.open(self.path, flags, 0o600)
        try:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or info.st_nlink != 1 or info.st_mode & 0o077 or info.st_size > LIMIT):
                raise ValueError('bounded private receiver database required')
        finally:
            os.close(fd)
        db = sqlite3.connect(self.path.as_uri()+('?mode=rw' if write else '?mode=ro'),
                             timeout=0.5, uri=True)
        try:
            db.execute('PRAGMA cache_size=-2048')
            size = db.execute('PRAGMA page_size').fetchone()[0]
            if write:
                db.execute('PRAGMA synchronous=FULL')
                if db.execute('PRAGMA max_page_count='+str(LIMIT//size)).fetchone()[0]*size > LIMIT:
                    raise ValueError('receiver database capacity exceeded')
                db.execute('CREATE TABLE IF NOT EXISTS evidence (kind TEXT, pin TEXT, '
                           'body BLOB NOT NULL, checksum TEXT NOT NULL, PRIMARY KEY(kind,pin))')
                db.execute('BEGIN IMMEDIATE')
            with db:
                yield db
        finally:
            db.close()

    def read(self, kind, pin):
        limit = SIZES[kind]
        digest(pin)
        if not self.path.exists():
            return None
        with self.connect() as db:
            row = db.execute('SELECT CASE WHEN length(body)<=? THEN body END,checksum '
                             'FROM evidence WHERE kind=? AND pin=?',(limit,kind,pin)).fetchone()
        if row is None:
            return None
        if not isinstance(row[0],bytes):
            raise ValueError('receiver body size or encoding differs')
        obj = json.loads(row[0])
        if identity(obj) != row[1] or canonical(obj) != row[0]:
            raise ValueError('receiver evidence changed')
        return obj

    def commit(self, kind, pin, obj, *, admit):
        digest(pin)
        raw = canonical(obj)
        if len(raw) > SIZES[kind]:
            raise ValueError('receiver evidence exceeds record bound')
        checksum = identity(obj)
        admit()
        with self.connect(write=True) as db:
            row = db.execute('SELECT checksum,body=? FROM evidence WHERE kind=? AND pin=?',
                             (raw,kind,pin)).fetchone()
            if row is not None:
                if row != (checksum,1):
                    raise ValueError('immutable receiver evidence differs')
                return
            db.execute('INSERT INTO evidence VALUES(?,?,?,?)',(kind,pin,raw,checksum))
            admit()
