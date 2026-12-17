"""Bounded private SQLite snapshots; no database creation or owner authority."""
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
import os,sqlite3,stat
from .codec import canonical,identity
from .state_fields import clock
from .state_storage import require_private_directory
from .state_archive_catalog import signature,MAX_FILE

MAX_DATABASE_BYTES=512*1024**2


@dataclass(frozen=True)
class ReadonlySnapshot:
    database:Path
    signature:tuple
    connection:sqlite3.Connection


@contextmanager
def readonly_snapshot(database,*,maximum_bytes,guard=lambda:None,timeout=2):
    if type(maximum_bytes) is not int or not 1<=maximum_bytes<=MAX_DATABASE_BYTES:
        raise ValueError('bounded read-only database allowance required')
    if type(timeout) not in (int,float) or not 0<=timeout<=2:
        raise ValueError('bounded read-only database wait required')
    path=Path(database)
    if not path.is_absolute() or path.resolve()!=path:raise ValueError('literal existing read-only database required')
    require_private_directory(path.parent);before=signature(path)
    if (not stat.S_ISREG(before[2]) or before[3]!=os.getuid() or stat.S_IMODE(before[2])!=0o600 or
            before[4]!=1 or before[5]>maximum_bytes):raise ValueError('bounded private single-link read-only database required')
    guard();interrupt=[]
    db=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=timeout)
    def progress():
        try:guard();return 0
        except BaseException as error:interrupt.append(error);return 1
    try:
        db.execute('PRAGMA query_only=ON');db.execute('PRAGMA cache_size=-2048')
        db.set_progress_handler(progress,1000);db.execute('BEGIN')
        if db.execute('PRAGMA page_count').fetchone()[0]*db.execute('PRAGMA page_size').fetchone()[0]>maximum_bytes:
            raise ValueError('bounded logical read-only database required')
        yield ReadonlySnapshot(path,tuple(before),db)
        if signature(path)!=before:raise ValueError('read-only database changed during dated census')
    except sqlite3.DatabaseError:
        if interrupt:raise interrupt[0]
        raise
    finally:
        db.set_progress_handler(None,0);db.rollback();db.close()


def capture_schema(database,*,now,maximum_bytes=MAX_DATABASE_BYTES,guard=lambda:None):
    """Schema and counts from one transaction, never a current/global root census."""
    clock(now)
    with readonly_snapshot(database,maximum_bytes=maximum_bytes,guard=guard,timeout=.25) as snapshot:
        db=snapshot.connection
        rows=db.execute("SELECT type,name,tbl_name,sql FROM sqlite_master WHERE type IN ('table','index','view','trigger') ORDER BY type,name LIMIT 257").fetchall()
        if len(rows)>256:raise ValueError('bounded database schema required')
        schema=[];counts={};used=0
        for kind,name,table,sql in rows:
            guard()
            if not isinstance(name,str) or not 1<=len(name)<=128 or sql is not None and len(sql)>32768:
                raise ValueError('bounded database schema entry required')
            row=dict(type=kind,name=name,table=table,sql=sql);used+=len(canonical(row))
            if used>1024**2:raise ValueError('bounded database schema metadata required')
            schema.append(row)
            if kind=='table':
                if len(counts)>=64:raise ValueError('bounded database table count required')
                quoted='"'+name.replace('"','""')+'"'
                counts[name]=db.execute('SELECT COUNT(*) FROM '+quoted).fetchone()[0]
        result=dict(schema='earthship-private-sqlite-schema-census/v1',database=str(snapshot.database),
            database_signature=list(snapshot.signature),captured_at=now,definitions=schema,row_counts=counts,
            journal_mode=db.execute('PRAGMA journal_mode').fetchone()[0],
            page_size=db.execute('PRAGMA page_size').fetchone()[0],page_count=db.execute('PRAGMA page_count').fetchone()[0],
            read_only=True,consistent_database_snapshot=True,body_rows_captured=False,
            cross_database_snapshot_qualified=False,live_owner_qualified=False,
            global_consumer_roots_qualified=False,reader_leases_qualified=False,lifecycle_qualified=False,
            execution_authorized=False,collection_authorized=False,automatic_actuation=False)
    result['census_id']=identity(result)
    if len(canonical(result))>MAX_FILE:raise ValueError('bounded schema census required')
    return result
