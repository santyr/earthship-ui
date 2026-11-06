"""Resumable read-only catalog capture over one literal optimistic inventory.

Segments share exact file/directory signatures and parser-source bytes. No part
grants collection authority. Final assembly refuses changed inputs or gaps.
"""
from .state_storage import OPPORTUNITY_FILES
from pathlib import Path
from hashlib import sha256
from .codec import canonical,loads,identity
from .state_storage import MAX_OBJECTS,entries
from . import state_archive_catalog as catalog
from household_observation import _directory

INDEX='earthship-shared-archive-scan-index/v1'
SEGMENT='earthship-shared-archive-scan-segment/v1'
MAX_SEGMENT_OBJECTS=512
MAX_CATALOG_OBJECTS=catalog.MAX_CATALOG_OBJECTS
PARSER_ROOT=Path(__file__).resolve().parent.parent


def _root_bucket(name):
    return 'pointer' if name=='current.json' else 'opportunity' if name in OPPORTUNITY_FILES else 'root'


def _sources(guard,*,root=None):
    root=PARSER_ROOT if root is None else Path(root)
    if not root.is_absolute() or root.resolve()!=root:raise ValueError('literal parser source root required')
    result={};total=0
    for path in sorted(root.rglob('*.py')):
        relative=path.relative_to(root)
        if path.name.startswith('test_') or 'tests' in relative.parts:continue
        guard()
        if path.resolve()!=path or len(result)>=1024:raise ValueError('bounded literal parser sources required')
        before=catalog.signature(path);raw=path.read_bytes();total+=len(raw)
        if before!=catalog.signature(path) or len(raw)!=before[5] or total>catalog.MAX_FILE:
            raise ValueError('bounded unchanged parser sources required')
        result[relative.as_posix()]=dict(bytes_sha256=sha256(raw).hexdigest(),signature=before)
    return result


def _snapshot(value,schema,key,fields):
    raw=canonical(value)
    if len(raw)>catalog.MAX_FILE:raise ValueError('bounded archive scan metadata required')
    value=loads(raw)
    if set(value)!=fields or value['schema']!=schema or value[key]!=identity({k:v for k,v in value.items() if k!=key}):
        raise ValueError('closed original archive scan document required')
    return value


def _index(value,*,parser_root=None):
    parser_root=PARSER_ROOT if parser_root is None else Path(parser_root)
    if not parser_root.is_absolute() or parser_root.resolve()!=parser_root:raise ValueError('literal indexed parser root required')
    value=_snapshot(value,INDEX,'index_id',set('schema index_id store directories files total_bytes parser_root parser_sources'.split()))
    files=value['files'];directories=value['directories'];root=Path(value['store'])
    if (not root.is_absolute() or root.resolve()!=root or value['parser_root']!=str(parser_root) or
            not isinstance(files,list) or not 1<=len(files)<=MAX_CATALOG_OBJECTS or not isinstance(directories,dict) or
            '.' not in directories or set(directories)-{'.',*catalog.BUCKETS} or
            type(value['total_bytes']) is not int or not 0<=value['total_bytes']<=catalog.MAX_TOTAL):
        raise ValueError('bounded original archive scan index required')
    seen=set();total=0
    for row in files:
        if not isinstance(row,dict) or set(row)!=set('path bucket signature'.split()):raise ValueError('closed original indexed file required')
        path=Path(row['path']);bucket=row['bucket'];sig=row['signature']
        if (path.is_absolute() or '..' in path.parts or path.as_posix()!=row['path'] or row['path'] in seen or
                bucket not in (*catalog.BUCKETS,'pointer','opportunity','root') or
                (bucket in catalog.BUCKETS and (len(path.parts)!=2 or path.parent.as_posix()!=bucket or bucket not in directories)) or
                (bucket not in catalog.BUCKETS and (len(path.parts)!=1 or bucket!=_root_bucket(path.name))) or
                not isinstance(sig,list) or len(sig)!=8 or any(type(n) is not int or n<0 for n in sig)):
            raise ValueError('literal unique indexed archive path required')
        seen.add(row['path']);total+=sig[5]
    if total!=value['total_bytes']:raise ValueError('indexed original byte total differs')
    return value


def _verify(index,guard):
    root=Path(index['store'])
    if _sources(guard)!=index['parser_sources']:raise ValueError('archive parser sources changed between segments')
    # A segment index must cover the literal namespace, including directories
    # with no objects. Metadata omissions cannot turn a partial scan complete.
    actual_directories={'.'};actual_files=set()
    for path in entries(root):
        guard()
        if path.name in catalog.BUCKETS:
            _directory(path);actual_directories.add(path.name)
            actual_files.update(child.relative_to(root).as_posix() for child in entries(path))
        elif path.is_file() or path.is_symlink():actual_files.add(path.name)
        else:raise ValueError('unexpected archive directory refused')
    if actual_directories!=set(index['directories']) or actual_files!={r['path'] for r in index['files']}:
        raise ValueError('archive namespace changed or incomplete')
    for name,sig in index['directories'].items():
        guard();_directory(root/name)
        if catalog.signature(root/name)!=sig:raise ValueError('archive directory changed between segments')
    for row in index['files']:
        guard()
        if catalog.signature(root/row['path'])!=row['signature']:raise ValueError('archive original changed between segments')
    for name,sig in index['directories'].items():
        guard()
        if catalog.signature(root/name)!=sig:raise ValueError('archive directory changed during scan revalidation')


def begin_capture(store,*,guard=lambda:None):
    root=Path(store)
    if not root.is_absolute() or root.resolve()!=root:raise ValueError('resolved original store required')
    _directory(root);directories={'.':catalog.signature(root)};files=[];total=0
    sources=_sources(guard)
    def add(path,bucket):
        nonlocal total
        guard();sig=catalog.signature(path);total+=sig[5]
        if len(files)>=MAX_CATALOG_OBJECTS or total>catalog.MAX_TOTAL:raise ValueError('archive catalog budget exhausted')
        files.append(dict(path=path.relative_to(root).as_posix(),bucket=bucket,signature=sig))
    for path in sorted(entries(root)):
        guard()
        if path.name in catalog.BUCKETS:
            _directory(path);directories[path.name]=catalog.signature(path)
            for child in sorted(entries(path)):add(child,path.name)
        elif path.is_file() or path.is_symlink():
            add(path,_root_bucket(path.name))
        else:raise ValueError('unexpected archive directory refused')
    value=dict(schema=INDEX,store=str(root),directories=directories,files=files,total_bytes=total,
        parser_root=str(PARSER_ROOT),parser_sources=sources)
    value['index_id']=identity(value);value=_index(value);_verify(value,guard);return value


def capture_segment(index,*,start,stop,guard=lambda:None):
    index=_index(index)
    if (type(start) is not int or type(stop) is not int or not 0<=start<stop<=len(index['files']) or
            stop-start>MAX_SEGMENT_OBJECTS):raise ValueError('bounded explicit archive scan segment required')
    _verify(index,guard);root=Path(index['store']);rows=[]
    for item in index['files'][start:stop]:
        row=catalog._read_catalog_row(root,root/item['path'],item['bucket'],guard=guard)
        if row['signature']!=item['signature']:raise ValueError('same indexed original required for segment')
        rows.append(row)
    _verify(index,guard)
    value=dict(schema=SEGMENT,index_id=index['index_id'],start=start,stop=stop,objects=rows)
    value['segment_id']=identity(value)
    return _snapshot(value,SEGMENT,'segment_id',set('schema segment_id index_id start stop objects'.split()))


def finish_capture(index,segments,*,guard=lambda:None):
    index=_index(index)
    if not isinstance(segments,list) or not 1<=len(segments)<=MAX_OBJECTS:raise ValueError('bounded complete archive scan segments required')
    frozen=[];size=0
    for value in segments:
        size+=len(canonical(value))
        if size>catalog.MAX_FILE:raise ValueError('bounded combined archive scan metadata required')
        frozen.append(_snapshot(value,SEGMENT,'segment_id',set('schema segment_id index_id start stop objects'.split())))
    rows=[];position=0
    for segment in sorted(frozen,key=lambda v:v['start']):
        start=segment['start'];stop=segment['stop'];objects=segment['objects']
        if (type(start) is not int or type(stop) is not int or start!=position or not start<stop<=len(index['files']) or
                stop-start>MAX_SEGMENT_OBJECTS or segment['index_id']!=index['index_id'] or
                not isinstance(objects,list) or len(objects)!=stop-start):raise ValueError('exact nonoverlapping complete segments required')
        for row,item in zip(objects,index['files'][start:stop]):
            if (row['path']!=item['path'] or row['signature']!=item['signature'] or row['bytes']!=item['signature'][5] or
                    row['id']!=identity(dict(path=row['path'],bytes_sha256=row['bytes_sha256']))):
                raise ValueError('same literal original segment rows required')
        rows.extend(objects);position=stop
    if position!=len(index['files']):raise ValueError('missing archive scan segment refused')
    _verify(index,guard)
    result=catalog._assemble_catalog(Path(index['store']),index['directories'],rows,index['total_bytes'],guard=guard)
    _verify(index,guard)
    return result
