"""Close decoded packed inventory pages in a bounded private graph database."""
from hashlib import sha256
from pathlib import Path
import sqlite3

from .codec import canonical, identity
from .packed_archive_catalog import _deadline, _logical_path
from .packed_archive_inventory_pages import PAGE_ROWS, _open_inventory, _read, _unchanged, inventory_rows
from .state_fields import DIGEST
from .state_storage import _write_new, require_private_directory

MAX_GRAPH_BYTES = 512*1024**2
MAX_MISSING_SAMPLE = 64
LEGACY_DECODED_SCHEMA = 'earthship-packed-archive-decoded-page/v1'
DECODED_SCHEMA = 'earthship-packed-archive-decoded-page/v2'


def _schema(db):
    db.execute('PRAGMA journal_mode=DELETE')
    db.execute('PRAGMA cache_size=-8192')
    db.execute(f'PRAGMA max_page_count={MAX_GRAPH_BYTES//db.execute("PRAGMA page_size").fetchone()[0]}')
    db.executescript('''
        CREATE TABLE expected (
            page INTEGER NOT NULL, path TEXT NOT NULL, kind TEXT NOT NULL,
            signature BLOB NOT NULL, byte_pin TEXT, pack_id TEXT,
            PRIMARY KEY (path, kind)
        ) WITHOUT ROWID;
        CREATE INDEX expected_by_page ON expected(page, path);
        CREATE TABLE nodes (
            path TEXT PRIMARY KEY, id TEXT NOT NULL UNIQUE, byte_pin TEXT NOT NULL,
            state_pin TEXT, row BLOB NOT NULL
        ) WITHOUT ROWID;
        CREATE TABLE required (
            origin TEXT NOT NULL, target TEXT NOT NULL, PRIMARY KEY(origin,target)
        ) WITHOUT ROWID;
        CREATE INDEX required_by_target ON required(target);
    ''')


def _expected_rows(manifest,pin,guard):
    for offset, row in enumerate(inventory_rows(manifest,manifest_sha256=pin,guard=guard)):
        role, path = row['role'],row['path']
        if role=='member':
            yield offset//PAGE_ROWS,path,'pack',canonical(row['signature']),row['bytes_sha256'],row['pack_id']
        elif role=='ordinary' or role=='control' and path=='current.json':
            try:
                _logical_path(path)
            except ValueError:
                continue
            yield offset//PAGE_ROWS,path,'loose',canonical(row['signature']),None,None


def _digest(value):
    return isinstance(value,str) and DIGEST.fullmatch(value) is not None


def _decode_row(row,expected):
    fields={'id','path','bytes','bytes_sha256','signature','schema','required_paths','historical_paths',
            'external_references','state_bytes_sha256','retain_until','custody'}
    if not isinstance(row,dict) or set(row)!=fields or not isinstance(row['path'],str):
        raise ValueError('closed decoded packed archive node required')
    source=expected.pop(row['path'],None)
    custody=row['custody']
    if (source is None or not isinstance(custody,dict)
            or not _digest(row['bytes_sha256']) or row['id']!=identity(dict(path=row['path'],bytes_sha256=row['bytes_sha256']))
            or row['retain_until'] is not None or not isinstance(row['signature'],list)
            or len(row['signature'])!=8 or type(row['bytes']) is not int or row['bytes']!=row['signature'][5]
            or row['state_bytes_sha256'] is not None and not _digest(row['state_bytes_sha256'])):
        raise ValueError('decoded packed archive node does not match its inventory')
    kind, sig, byte_pin, pack_id=source
    expected_custody=dict(kind=kind) if kind=='loose' else dict(kind=kind,pack_id=pack_id)
    if (custody!=expected_custody or canonical(row['signature'])!=sig
            or byte_pin is not None and row['bytes_sha256']!=byte_pin):
        raise ValueError('decoded packed archive node custody differs')
    for key in ('required_paths','historical_paths'):
        value=row[key]
        if (not isinstance(value,list) or len(value)>128 or not all(isinstance(v,str) for v in value)
                or sorted(set(value))!=value):
            raise ValueError('bounded ordered decoded dependency paths required')
        for path in value:
            _logical_path(path)
    return row['path'],row['id'],row['bytes_sha256'],row['state_bytes_sha256'],canonical(row)


def _ingest(db,manifest,read_pages,refs,metadata,guard):
    parser_pin=None
    for ordinal,(source,ref) in enumerate(zip(manifest['pages'],refs,strict=True)):
        guard()
        value,_=_read(read_pages/f'PAGE-{ordinal:04d}.json',ref,metadata,guard)
        fields={'schema','inventory_id','ordinal','source_page_sha256',
                'objects','required_paths_closed','collection_authorized','page_id'}
        schema=value.get('schema') if isinstance(value,dict) else None
        if schema==DECODED_SCHEMA:fields.add('parser_manifest_sha256')
        if (schema not in (LEGACY_DECODED_SCHEMA,DECODED_SCHEMA) or set(value)!=fields
                or value['inventory_id']!=manifest['inventory_id']
                or schema==DECODED_SCHEMA and not _digest(value['parser_manifest_sha256'])
                or type(value['ordinal']) is not int or value['ordinal']!=ordinal
                or value['source_page_sha256']!=source['sha256'] or value['required_paths_closed'] is not False
                or value['collection_authorized'] is not False or not isinstance(value['objects'],list)
                or len(value['objects'])>source['rows']
                or value['page_id']!=identity({k:v for k,v in value.items() if k!='page_id'})):
            raise ValueError('same pinned decoded page required')
        current=value.get('parser_manifest_sha256')
        if ordinal==0:
            parser_pin=current
        elif current!=parser_pin:
            raise ValueError('same packed archive parser sources required across pages')
        expected={path:(kind,sig,byte_pin,pack_id) for path,kind,sig,byte_pin,pack_id in
                  db.execute('SELECT path,kind,signature,byte_pin,pack_id FROM expected WHERE page=?',(ordinal,))}
        for row in value['objects']:
            guard()
            db.execute('INSERT INTO nodes VALUES (?,?,?,?,?)',_decode_row(row,expected))
            db.executemany('INSERT INTO required VALUES (?,?)',((row['path'],path) for path in row['required_paths']))
        if expected:
            raise ValueError('decoded packed archive page omitted indexed originals')
    return parser_pin


def _summarize(db,guard):
    db.set_progress_handler(lambda: (guard(),0)[1],1000)
    missing_count=db.execute('''
        SELECT count(*) FROM (SELECT DISTINCT r.target FROM required r
        LEFT JOIN nodes n ON n.path=r.target WHERE n.path IS NULL)
    ''').fetchone()[0]
    missing_sample=[row[0] for row in db.execute('''
        SELECT DISTINCT r.target FROM required r LEFT JOIN nodes n ON n.path=r.target
        WHERE n.path IS NULL ORDER BY r.target LIMIT ?
    ''',(MAX_MISSING_SAMPLE,))]
    incomplete_bindings=db.execute('''
        SELECT count(*) FROM (
            SELECT n.path FROM nodes n LEFT JOIN required r ON n.path=r.origin
              AND r.target GLOB 'objects/*.json'
            LEFT JOIN nodes t ON t.path=r.target WHERE n.state_pin IS NOT NULL
            GROUP BY n.path HAVING count(r.target)!=1 OR max(t.byte_pin) IS NULL
        )
    ''').fetchone()[0]
    if db.execute('''
        SELECT 1 FROM nodes n JOIN required r ON n.path=r.origin
        JOIN nodes t ON t.path=r.target WHERE n.state_pin IS NOT NULL
          AND r.target GLOB 'objects/*.json' AND n.state_pin!=t.byte_pin LIMIT 1
    ''').fetchone():
        raise ValueError('archive state-byte custody differs in packed graph')
    digest=sha256()
    for item in db.execute('''
        SELECT n.path,n.id,r.target,t.id FROM nodes n LEFT JOIN required r ON n.path=r.origin
        LEFT JOIN nodes t ON t.path=r.target ORDER BY n.path,r.target
    '''):
        guard()
        digest.update(canonical(list(item)))
    return dict(objects=db.execute('SELECT count(*) FROM nodes').fetchone()[0],
                required_edges=db.execute('SELECT count(*) FROM required').fetchone()[0],
                missing_required_targets=missing_count,missing_target_sample=missing_sample,
                incomplete_state_bindings=incomplete_bindings,relation_sha256=digest.hexdigest(),
                required_paths_closed=missing_count==0 and incomplete_bindings==0)


def finish_inventory_graph(manifest,*,manifest_sha256,decoded_directory,page_sha256s,directory,guard=lambda:None):
    """Assemble every exact prescribed node and identify unresolved required links."""
    guard=_deadline(guard)
    metadata={}
    content,_,_=_open_inventory(manifest,manifest_sha256,metadata,guard)
    if (not isinstance(page_sha256s,(list,tuple)) or len(page_sha256s)!=len(content['pages'])
            or not all(_digest(p) for p in page_sha256s)):
        raise ValueError('one pinned decoded page for every inventory page required')
    read_pages,destination=Path(decoded_directory),Path(directory)
    require_private_directory(read_pages)
    require_private_directory(destination.parent)
    if (not destination.is_absolute() or destination.resolve()!=destination
            or destination.is_relative_to(read_pages)
            or destination.is_relative_to(Path(manifest).parent)
            or destination.is_relative_to(Path(content['store']))):
        raise ValueError('separate private packed graph output required')
    destination.mkdir(mode=0o700)
    database=destination/'graph.sqlite3'
    _write_new(database,b'')
    db=sqlite3.connect(database)
    try:
        _schema(db)
        with db:
            db.executemany('INSERT INTO expected VALUES (?,?,?,?,?,?)',
                           _expected_rows(manifest,manifest_sha256,guard))
            db.execute('''DELETE FROM expected WHERE kind='loose' AND path IN
                          (SELECT path FROM expected WHERE kind='pack')''')
            parser_pin=_ingest(db,content,read_pages,page_sha256s,metadata,guard)
            result=_summarize(db,guard)
    except sqlite3.IntegrityError as error:
        raise ValueError('duplicate packed archive graph node or edge') from error
    finally:
        db.close()
    if not _unchanged(metadata):
        raise ValueError('packed archive graph inputs changed before closure')
    result.update(schema='earthship-packed-archive-graph/v1',inventory_id=content['inventory_id'],
                  parser_manifest_sha256=parser_pin,decoded_page_sha256s=list(page_sha256s),collection_authorized=False,
                  external_consumer_inventory_qualified=False)
    result['graph_id']=identity(result)
    _write_new(destination/'GRAPH.json',canonical(result))
    return result
