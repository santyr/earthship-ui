"""Shared original file-row checks and optimistic namespace acquisition."""
from pathlib import Path
from . import state_archive_catalog as catalog
from .state_storage import MAX_DIRECTORY_OBJECTS,entries
from household_observation import _directory
MAX_CATALOG_OBJECTS=catalog.MAX_CATALOG_OBJECTS


def index_fields(value,*,parser_root):
    from .state_archive_scan import _root_bucket
    parser_root=Path(parser_root)
    if not parser_root.is_absolute() or parser_root.resolve()!=parser_root:
        raise ValueError('literal indexed parser root required')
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


def capture_components(store,*,guard,parser_root):
    from .state_archive_scan import _sources,_root_bucket
    parser_root=Path(parser_root)
    root=Path(store)
    if not root.is_absolute() or root.resolve()!=root:raise ValueError('resolved original store required')
    _directory(root);directories={'.':catalog.signature(root)};files=[];total=0
    sources=_sources(guard,root=parser_root)
    def add(path,bucket):
        nonlocal total
        guard();sig=catalog.signature(path);total+=sig[5]
        if len(files)>=MAX_CATALOG_OBJECTS or total>catalog.MAX_TOTAL:raise ValueError('archive catalog budget exhausted')
        files.append(dict(path=path.relative_to(root).as_posix(),bucket=bucket,signature=sig))
    for path in sorted(entries(root)):
        guard()
        if path.name in catalog.BUCKETS:
            _directory(path);directories[path.name]=catalog.signature(path)
            for child in sorted(entries(path,maximum=MAX_DIRECTORY_OBJECTS)):add(child,path.name)
        elif path.is_file() or path.is_symlink():
            add(path,_root_bucket(path.name))
        else:raise ValueError('unexpected archive directory refused')
    return dict(store=str(root),directories=directories,total_bytes=total,
                parser_root=str(parser_root),parser_sources=sources),files
