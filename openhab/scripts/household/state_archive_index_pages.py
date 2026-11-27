"""Explicit bounded source-index transport; never a legacy flat-index facade.

Only metadata is paged. Original namespace, parser authority and file signatures
retain their original meanings. A dated index grants no lease or collection.
"""
from collections.abc import Mapping
from pathlib import Path
from hashlib import sha256
from .codec import canonical,loads,identity
from .state_storage import read_private_file,require_private_directory,entries
from .state_archive_catalog import signature,MAX_FILE,MAX_CATALOG_OBJECTS
from .state_archive_index_fields import index_fields,capture_components

SCHEMA='earthship-shared-archive-scan-index/v2'
PAGE='earthship-shared-archive-scan-index-page/v1'
PAGE_ROWS=512
MAX_METADATA=128*1024**2
HEADER=set('store directories total_bytes parser_root parser_sources'.split())
FIELDS=HEADER|set('schema index_id header_id objects page_directory pages'.split())


def _literal(path):
    path=Path(path)
    if not path.is_absolute() or path.resolve()!=path:
        raise ValueError('literal paged source-index path required')
    return path


def _page(header_id,ordinal,start,files):
    value=dict(schema=PAGE,header_id=header_id,ordinal=ordinal,start=start,files=files)
    value['page_id']=identity(value)
    return value


def _read(path,pin,metadata,guard):
    guard();path=_literal(path);before=signature(path)
    raw=read_private_file(path,MAX_FILE)[0]
    if signature(path)!=before or sha256(raw).hexdigest()!=pin:
        raise ValueError('same pinned paged source-index metadata required')
    value=loads(raw)
    if canonical(value)!=raw:raise ValueError('canonical paged source-index metadata required')
    if str(path)in metadata and metadata[str(path)]!=before:
        raise ValueError('paged source-index metadata changed between reads')
    metadata[str(path)]=before
    return value,len(raw)


class PagedCaptureIndex(Mapping):
    """A bounded logical view with its actual v2 manifest identity.

    Rows are held once, within the existing object and total metadata bounds.
    Mapping (rather than dict) intentionally cannot serialize as a flat index.
    Consumers must explicitly support this contract and close its metadata.
    """
    def __init__(self,path,*,manifest_sha256,guard=lambda:None):
        self.path=_literal(path);require_private_directory(self.path.parent)
        self.metadata={};m,size=_read(self.path,manifest_sha256,self.metadata,guard)
        if (set(m)!=FIELDS or m['schema']!=SCHEMA or
                m['index_id']!=identity({k:v for k,v in m.items()if k!='index_id'}) or
                m['header_id']!=identity({k:m[k]for k in HEADER}) or
                type(m['objects'])is not int or not 1<=m['objects']<=MAX_CATALOG_OBJECTS or
                m['page_directory']!='index-pages' or not isinstance(m['pages'],list) or
                not 1<=len(m['pages'])<=(MAX_CATALOG_OBJECTS+PAGE_ROWS-1)//PAGE_ROWS):
            raise ValueError('closed bounded paged source-index manifest required')
        self.manifest=m;self.manifest_sha256=manifest_sha256;self._content=canonical(m)
        directory=self.path.parent/m['page_directory'];require_private_directory(directory)
        self.metadata[str(directory)]=signature(directory)
        self._files=[];expected=set();position=0;previous=None
        for ordinal,ref in enumerate(m['pages']):
            if (not isinstance(ref,dict) or set(ref)!=set('name start stop bytes sha256 page_id'.split()) or
                    ref['name']!='PAGE-%04d.json'%ordinal or type(ref['start'])is not int or
                    type(ref['stop'])is not int or ref['start']!=position or
                    not position<ref['stop']<=min(position+PAGE_ROWS,m['objects']) or
                    (ordinal<len(m['pages'])-1 and ref['stop']-position!=PAGE_ROWS) or
                    type(ref['bytes'])is not int or not 1<=ref['bytes']<=MAX_FILE):
                raise ValueError('complete ordered bounded source-index pages required')
            expected.add(ref['name']);page,length=_read(directory/ref['name'],ref['sha256'],self.metadata,guard)
            size+=length
            if (size>MAX_METADATA or length!=ref['bytes'] or
                    set(page)!=set('schema header_id ordinal start files page_id'.split()) or
                    page['schema']!=PAGE or page['header_id']!=m['header_id'] or
                    page['ordinal']!=ordinal or type(page['ordinal'])is not int or
                    page['start']!=position or not isinstance(page['files'],list) or
                    len(page['files'])!=ref['stop']-position or
                    page['page_id']!=ref['page_id'] or
                    page['page_id']!=identity({k:v for k,v in page.items()if k!='page_id'})):
                raise ValueError('same identified source-index page required')
            for row in page['files']:
                guard();name=row['path']
                if previous is not None and name<=previous:
                    raise ValueError('ordered unique original source-index rows required')
                previous=name
            self._files.extend(page['files']);position=ref['stop']
        if position!=m['objects'] or {p.name for p in entries(directory)}!=expected:
            raise ValueError('complete paged source-index namespace required')
        index_fields(self,parser_root=m['parser_root'])
        self.metadata_bytes=size
        guard();self.revalidate_metadata()

    def __getitem__(self,key):
        return self._files if key=='files'else self.manifest[key]

    def __iter__(self):return iter((*self.manifest,'files'))

    def __len__(self):return len(self.manifest)+1

    def revalidate_metadata(self):
        # No caller callbacks during the closing sweep.
        if canonical(self.manifest)!=self._content or len(self._files)!=self.manifest['objects']:
            raise ValueError('paged source-index view changed in memory')
        for ordinal,ref in enumerate(self.manifest['pages']):
            value=_page(self.manifest['header_id'],ordinal,ref['start'],self._files[ref['start']:ref['stop']])
            if sha256(canonical(value)).hexdigest()!=ref['sha256']:
                raise ValueError('paged source-index rows changed in memory')
        for path,sig in self.metadata.items():
            if signature(Path(path))!=sig:raise ValueError('paged source-index metadata changed at closing boundary')
        return True


def open_capture_index(path,*,manifest_sha256,guard=lambda:None):
    return PagedCaptureIndex(path,manifest_sha256=manifest_sha256,guard=guard)


def validated_index(value):
    """Explicit view dispatch; serialized v2 documents never pass the flat API."""
    if type(value)is not PagedCaptureIndex:
        raise ValueError('actual validated paged source-index view required')
    value.revalidate_metadata()
    return value


def begin_capture_pages(store,*,directory,guard=lambda:None,parser_root=None):
    from .state_archive_scan import PARSER_ROOT,_verify
    destination=_literal(directory)
    if destination.exists()or destination==Path(store)or Path(store)in destination.parents or destination in Path(store).parents:
        raise ValueError('new separate paged source-index directory required')
    parser_root=PARSER_ROOT if parser_root is None else _literal(parser_root)
    header,files=capture_components(store,guard=guard,parser_root=parser_root)
    logical=dict(header,files=files)
    index_fields(logical,parser_root=parser_root)
    _verify(logical,guard,parser_root=parser_root)
    return _write_capture_pages(header,files,directory=destination,guard=guard,
        close_source=lambda:_verify(logical,guard,parser_root=parser_root))


def _write_capture_pages(header,files,*,directory,guard=lambda:None,close_source=lambda:None):
    """Private transport writer; callers separately qualify namespace acquisition."""
    from .state_archive_snapshot import _write_new
    destination=_literal(directory)
    if set(header)!=HEADER or destination.exists():
        raise ValueError('new literal source-index page staging required')
    index_fields(dict(header,files=files),parser_root=header['parser_root'])
    if any(a['path']>=b['path']for a,b in zip(files,files[1:])):
        raise ValueError('ordered unique paged source-index input required')
    destination.mkdir(mode=0o700);pages_dir=destination/'index-pages';pages_dir.mkdir(mode=0o700)
    context=identity(header);refs=[];size=0;metadata={}
    for start in range(0,len(files),PAGE_ROWS):
        guard();part=_page(context,len(refs),start,files[start:start+PAGE_ROWS]);raw=canonical(part);size+=len(raw)
        if len(raw)>MAX_FILE or size>MAX_METADATA:
            raise ValueError('bounded source-index metadata pages required')
        name='PAGE-%04d.json'%len(refs);path=pages_dir/name;_write_new(path,raw)
        metadata[str(path)]=signature(path)
        refs.append(dict(name=name,start=start,stop=start+len(part['files']),bytes=len(raw),sha256=sha256(raw).hexdigest(),page_id=part['page_id']))
    m=dict(schema=SCHEMA,**header,objects=len(files),header_id=context,page_directory='index-pages',pages=refs)
    m['index_id']=identity(m);raw=canonical(m)
    if len(raw)>MAX_FILE or size+len(raw)>MAX_METADATA:
        raise ValueError('bounded source-index metadata manifest required')
    directory_signature=signature(pages_dir)
    close_source();guard()
    if signature(pages_dir)!=directory_signature or {p.name for p in entries(pages_dir)}!={r['name']for r in refs}:
        raise ValueError('source-index page namespace changed before publication')
    for name,sig in metadata.items():
        if signature(Path(name))!=sig:raise ValueError('source-index pages changed before publication')
    _write_new(destination/'SOURCE-INDEX.json',raw)
    return open_capture_index(destination/'SOURCE-INDEX.json',manifest_sha256=sha256(raw).hexdigest())
