"""Bounded catalog transport; v2 logical identities and owner checks survive.

One closed manifest and individually pinned pages replace a giant JSON wire.
No archive bytes, lifecycle policy, numerical output or collection authority is
changed. Readers never need to serialize the whole logical catalog.
"""
from dataclasses import dataclass,field
from pathlib import Path
from hashlib import sha256
from types import MappingProxyType
import os
from .codec import canonical,loads,identity
from .state_fields import DIGEST,clock
from .state_storage import MAX_OBJECTS,entries,read_private_file,require_private_directory
from . import state_archive_catalog as legacy

MAX_FILE=legacy.MAX_FILE
MAX_METADATA_BYTES=64*MAX_FILE
MAX_PAGE_ROWS=256
MAX_CATALOG_OBJECTS=legacy.MAX_CATALOG_OBJECTS
SCHEMA='earthship-shared-archive-catalog/v3'
PAGE='earthship-shared-archive-catalog-page/v1'
HEADER=set('schema store directories total_bytes current_id file_inventory_complete internal_paths_closed domain_original_replay_qualified external_consumer_inventory_qualified execution_authorized automatic_actuation'.split())
ROW=set('id path bytes bytes_sha256 signature schema required_paths historical_paths external_references state_bytes_sha256 retain_until dependencies historical_links'.split())


def _copy(value):return loads(canonical({'value':value}))['value']
def _pin(value):return isinstance(value,str) and DIGEST.fullmatch(value) is not None
def _sig(value):return isinstance(value,list) and len(value)==8 and all(type(n) is int and n>=0 for n in value)


def _logical_identity(header,objects,guard):
    digest=sha256();size=0
    def emit(raw):
        nonlocal size
        digest.update(raw);size+=len(raw)
    emit(b'{')
    for ordinal,key in enumerate(sorted([*header,'objects'])):
        if ordinal:emit(b',')
        emit(canonical(key)+b':')
        if key!='objects':emit(canonical(header[key]));continue
        emit(b'[')
        for i,row in enumerate(objects()):
            guard()
            if i:emit(b',')
            emit(canonical(row))
        emit(b']')
    emit(b'}');pin=digest.hexdigest()
    return pin,size+len(canonical({'catalog_id':pin}))-1


def _header(value):
    if (not isinstance(value,dict) or set(value)!=HEADER or value['schema']!=legacy.SCHEMA or
            not isinstance(value['store'],str) or not Path(value['store']).is_absolute() or Path(value['store']).resolve()!=Path(value['store']) or
            type(value['total_bytes']) is not int or not 0<=value['total_bytes']<=legacy.MAX_TOTAL or not _pin(value['current_id']) or
            any(value[k] is not True for k in ('file_inventory_complete','internal_paths_closed')) or
            any(value[k] is not False for k in ('domain_original_replay_qualified','external_consumer_inventory_qualified','execution_authorized','automatic_actuation')) or
            not isinstance(value['directories'],dict) or '.' not in value['directories'] or
            set(value['directories'])-{'.',*legacy.BUCKETS} or not all(_sig(v) for v in value['directories'].values())):
        raise ValueError('closed original catalog header required')


def _row(value):
    if (not isinstance(value,dict) or set(value)!=ROW or not _pin(value['id']) or not _pin(value['bytes_sha256']) or
            not isinstance(value['path'],str) or Path(value['path']).is_absolute() or '..' in Path(value['path']).parts or
            Path(value['path']).as_posix()!=value['path'] or len(Path(value['path']).parts) not in (1,2) or
            not _sig(value['signature']) or type(value['bytes']) is not int or value['bytes']!=value['signature'][5] or
            value['id']!=identity(dict(path=value['path'],bytes_sha256=value['bytes_sha256']))):
        raise ValueError('closed literal catalog row required')
    for key in ('required_paths','historical_paths','dependencies'):
        items=value[key]
        if not isinstance(items,list) or len(items)>MAX_OBJECTS or any(not isinstance(p,str) for p in items) or len(set(items))!=len(items):
            raise ValueError('bounded original catalog references required')
    if value['state_bytes_sha256'] is not None and not _pin(value['state_bytes_sha256']):raise ValueError('original state byte pin required')
    if value['retain_until'] is not None:clock(value['retain_until'])


@dataclass(frozen=True)
class CatalogRows:
    catalog:object

    def __iter__(self):return self.catalog.iter_objects()
    def __len__(self):return loads(self.catalog.content)['object_count']


@dataclass(frozen=True)
class CatalogPages:
    directory:Path
    content:bytes
    manifest_name:str='CATALOG.json'
    _files:tuple=field(init=False,repr=False)
    _directory_signature:tuple=field(init=False,repr=False)
    _locations:object=field(init=False,repr=False,default=None)

    def __post_init__(self):
        require_private_directory(self.directory)
        if self.manifest_name not in ('CATALOG.json','CATALOG.pending.json'):raise ValueError('literal catalog manifest name required')
        if len(self.content)>MAX_FILE:raise ValueError('bounded catalog manifest required')
        m=loads(self.content)
        if (canonical(m)!=self.content or set(m)!=set('schema header catalog_id object_count pages total_metadata_bytes flat_wire_bytes manifest_id'.split()) or
                m['schema']!=SCHEMA or m['manifest_id']!=identity({k:v for k,v in m.items() if k!='manifest_id'}) or not _pin(m['catalog_id']) or
                type(m['object_count']) is not int or not 1<=m['object_count']<=MAX_CATALOG_OBJECTS or
                not isinstance(m['pages'],list) or not 1<=len(m['pages'])<=MAX_OBJECTS):
            raise ValueError('closed identified paged catalog manifest required')
        _header(m['header']);total=count=0
        for i,p in enumerate(m['pages']):
            if (not isinstance(p,dict) or set(p)!=set('name index objects bytes bytes_sha256'.split()) or
                    type(p['index']) is not int or p['index']!=i or p['name']!='page-%04d.json'%i or
                    type(p['objects']) is not int or not 1<=p['objects']<=MAX_PAGE_ROWS or
                    type(p['bytes']) is not int or not 1<=p['bytes']<=MAX_FILE or not _pin(p['bytes_sha256'])):
                raise ValueError('ordered bounded catalog pages required')
            total+=p['bytes'];count+=p['objects']
        if (type(m['total_metadata_bytes']) is not int or total!=m['total_metadata_bytes'] or total+len(self.content)>MAX_METADATA_BYTES or
                count!=m['object_count'] or type(m['flat_wire_bytes']) is not int or m['flat_wire_bytes']<1):
            raise ValueError('exact bounded metadata totals required')
        names=[self.manifest_name,*[p['name'] for p in m['pages']]]
        object.__setattr__(self,'_files',tuple((name,tuple(legacy.signature(self.directory/name))) for name in names))
        object.__setattr__(self,'_directory_signature',tuple(legacy.signature(self.directory)))

    def __getitem__(self,key):
        m=loads(self.content)
        if key=='objects':return CatalogRows(self)
        if key=='catalog_id':return m['catalog_id']
        return _copy(m['header'][key])

    def get(self,key,default=None):
        try:return self[key]
        except KeyError:return default

    def _page(self,p,guard):
        guard();path=self.directory/p['name'];before=legacy.signature(path)
        raw,_=read_private_file(path,MAX_FILE)
        if (len(raw)!=p['bytes'] or sha256(raw).hexdigest()!=p['bytes_sha256'] or
                tuple(before)!=dict(self._files)[p['name']] or legacy.signature(path)!=before):
            raise ValueError('catalog page changed or byte pin differs')
        value=loads(raw)
        if (canonical(value)!=raw or set(value)!=set('schema header_id index objects page_id'.split()) or
                value['schema']!=PAGE or value['header_id']!=identity(loads(self.content)['header']) or
                type(value['index']) is not int or value['index']!=p['index'] or
                value['page_id']!=identity({k:v for k,v in value.items() if k!='page_id'}) or
                not isinstance(value['objects'],list) or len(value['objects'])!=p['objects']):
            raise ValueError('closed original catalog page required')
        for row in value['objects']:_row(row)
        return value['objects']

    def iter_objects(self,*,guard=lambda:None):
        for p in loads(self.content)['pages']:
            for row in self._page(p,guard):yield row

    def _metadata(self,guard):
        guard();require_private_directory(self.directory)
        if tuple(legacy.signature(self.directory))!=self._directory_signature:raise ValueError('catalog metadata directory changed')
        if {p.name for p in entries(self.directory)}!={name for name,_ in self._files}:raise ValueError('catalog page namespace changed')
        for name,sig in self._files:
            guard()
            if tuple(legacy.signature(self.directory/name))!=sig:raise ValueError('catalog metadata changed')
        if read_private_file(self.directory/self.manifest_name,MAX_FILE)[0]!=self.content:raise ValueError('catalog manifest changed')

    def revalidate(self,*,guard=lambda:None):
        self._metadata(guard);m=loads(self.content);h=m['header'];root=Path(h['store']);by_path={};ids=set();locations={};total=edges=0
        for name,sig in h['directories'].items():
            guard();require_private_directory(root/name)
            if legacy.signature(root/name)!=sig:raise ValueError('archive directory changed')
        for p in m['pages']:
            for ordinal,row in enumerate(self._page(p,guard)):
                guard();path=row['path']
                if path in by_path or row['id'] in ids:raise ValueError('one literal catalog row per original required')
                if legacy.signature(root/path)!=row['signature']:raise ValueError('archive original changed')
                by_path[path]=dict(id=row['id'],bytes_sha256=row['bytes_sha256']);ids.add(row['id']);locations[path]=(p['index'],ordinal)
                total+=row['bytes'];edges+=len(row['dependencies'])
        if len(by_path)!=m['object_count'] or total!=h['total_bytes'] or edges>65536 or 'current.json' not in by_path or by_path['current.json']['id']!=h['current_id']:
            raise ValueError('complete original catalog totals/current pointer required')
        actual=set();directories={'.'}
        for path in entries(root):
            guard()
            if path.name in legacy.BUCKETS:
                require_private_directory(path);directories.add(path.name);actual.update(str(p.relative_to(root)) for p in entries(path))
            elif path.is_file() or path.is_symlink():actual.add(path.name)
            else:raise ValueError('unexpected archive directory refused')
        if actual!=set(by_path) or directories!=set(h['directories']):raise ValueError('complete literal archive namespace required')
        def checked_rows():
            for row in self.iter_objects(guard=guard):
                expected=legacy._resolve_row(_copy(row),by_path)
                if expected!=row:raise ValueError('original catalog dependency or historical links differ')
                yield row
        pin,size=_logical_identity(h,checked_rows,guard)
        if pin!=m['catalog_id'] or size!=m['flat_wire_bytes']:raise ValueError('logical catalog identity or wire size differs')
        for name,sig in h['directories'].items():
            guard()
            if legacy.signature(root/name)!=sig:raise ValueError('archive directory changed during revalidation')
        # Repeat original signatures after metadata/edge checks, preserving the
        # same final-custody requirement as flat revalidation.
        for row in self.iter_objects(guard=guard):
            guard()
            if legacy.signature(root/row['path'])!=row['signature']:raise ValueError('archive original changed during revalidation')
        for name,sig in h['directories'].items():
            guard()
            if legacy.signature(root/name)!=sig:raise ValueError('archive directory changed during final inventory check')
        self._metadata(guard)
        object.__setattr__(self,'_locations',MappingProxyType(locations))
        return True

    def lookup(self,paths,*,guard=lambda:None):
        if not isinstance(paths,(set,frozenset,list,tuple)) or len(paths)>MAX_OBJECTS or any(not isinstance(p,str) for p in paths):
            raise ValueError('bounded explicit catalog paths required')
        if self._locations is None:self.revalidate(guard=guard)
        groups={};result={};pages=loads(self.content)['pages']
        for path in paths:
            if path in self._locations:
                page,ordinal=self._locations[path];groups.setdefault(page,[]).append((path,ordinal))
        for page,items in groups.items():
            rows=self._page(pages[page],guard)
            for path,ordinal in items:result[path]=rows[ordinal]
        return result


def open_catalog(directory,*,guard=lambda:None):
    root=Path(directory)
    if not root.is_absolute() or root.resolve()!=root:raise ValueError('literal paged catalog directory required')
    guard();raw,_=read_private_file(root/'CATALOG.json',MAX_FILE)
    view=CatalogPages(root,raw);view.revalidate(guard=guard);return view


def _write(path,value):
    raw=canonical(value)
    if len(raw)>MAX_FILE:raise ValueError('catalog document exceeds original bound')
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:stream.write(raw)
    return raw


def _write_pages(header,objects,*,directory,page_rows,guard,expected_id=None,final_check=lambda:None):
    if type(page_rows) is not int or not 1<=page_rows<=MAX_PAGE_ROWS:raise ValueError('bounded explicit page size required')
    _header(header);root=Path(directory);source=Path(header['store'])
    if (not root.is_absolute() or root.resolve()!=root or root.exists() or root==source or source in root.parents or root in source.parents):
        raise ValueError('new separate literal catalog directory required')
    guard();root.mkdir(mode=0o700);pages=[];batch=[];count=metadata=0;header_id=identity(header)
    def form(rows,index):
        value=dict(schema=PAGE,header_id=header_id,index=index,objects=rows)
        return dict(value,page_id=identity(value))
    def flush():
        nonlocal batch,metadata
        guard();i=len(pages)
        if i>=MAX_OBJECTS:raise ValueError('catalog page count bound exhausted')
        raw=_write(root/('page-%04d.json'%i),form(batch,i));metadata+=len(raw)
        if metadata>MAX_METADATA_BYTES:raise ValueError('aggregate catalog metadata bound exhausted')
        pages.append(dict(name='page-%04d.json'%i,index=i,objects=len(batch),bytes=len(raw),bytes_sha256=sha256(raw).hexdigest()));batch=[]
    batch_bytes=0
    for row in objects():
        guard();_row(row);size=len(canonical(row));overhead=len(canonical(form([],len(pages))))
        if batch and (len(batch)>=page_rows or overhead+batch_bytes+size+len(batch)>MAX_FILE):flush();batch_bytes=0
        batch.append(row);batch_bytes+=size;count+=1
        if count>MAX_CATALOG_OBJECTS:raise ValueError('archive object bound exhausted')
    if batch:flush()
    if not count:raise ValueError('nonempty original catalog required')
    def reread():
        for p in pages:
            guard();raw,_=read_private_file(root/p['name'],MAX_FILE)
            if sha256(raw).hexdigest()!=p['bytes_sha256']:raise ValueError('catalog page changed during preparation')
            yield from loads(raw)['objects']
    pin,size=_logical_identity(header,reread,guard)
    if expected_id is not None and pin!=expected_id:raise ValueError('original logical catalog differs')
    manifest=dict(schema=SCHEMA,header=header,catalog_id=pin,object_count=count,pages=pages,total_metadata_bytes=metadata,flat_wire_bytes=size)
    manifest['manifest_id']=identity(manifest)
    if metadata+len(canonical(manifest))>MAX_METADATA_BYTES:raise ValueError('aggregate catalog metadata bound exhausted')
    # Validate the complete prepared set before exposing its root. The pending
    # manifest is retained on refusal and cannot be opened as a finished set.
    raw=_write(root/'CATALOG.pending.json',manifest)
    CatalogPages(root,raw,'CATALOG.pending.json').revalidate(guard=guard)
    final_check()
    os.replace(root/'CATALOG.pending.json',root/'CATALOG.json')
    return CatalogPages(root,raw)


def write_catalog(catalog,*,directory,page_rows=MAX_PAGE_ROWS,guard=lambda:None):
    if type(page_rows) is not int or not 1<=page_rows<=MAX_PAGE_ROWS:raise ValueError('bounded explicit page size required')
    catalog=legacy.snapshot_catalog(catalog)
    if isinstance(catalog,CatalogPages):raise ValueError('original flat catalog required for compatibility export')
    legacy.revalidate(catalog,guard=guard)
    header={k:v for k,v in catalog.items() if k not in ('objects','catalog_id')}
    return _write_pages(header,lambda:iter(catalog['objects']),directory=directory,page_rows=page_rows,guard=guard,
        expected_id=catalog['catalog_id'],final_check=lambda:legacy.revalidate(catalog,guard=guard))


def finish_capture(index,*,segments,segment_reader,directory,page_rows=MAX_PAGE_ROWS,guard=lambda:None):
    from .state_archive_scan import _index,_verify,MAX_SEGMENT_OBJECTS,SEGMENT
    index=_index(index);segments=_copy(segments)
    if not isinstance(segments,list) or not 1<=len(segments)<=MAX_OBJECTS or not callable(segment_reader):raise ValueError('bounded pinned capture segments required')
    position=0;metadata=0;by_path={}
    for ref in segments:
        if (not isinstance(ref,dict) or set(ref)!=set('start stop bytes_sha256'.split()) or type(ref['start']) is not int or type(ref['stop']) is not int or
                ref['start']!=position or not position<ref['stop']<=len(index['files']) or ref['stop']-position>MAX_SEGMENT_OBJECTS or not _pin(ref['bytes_sha256'])):
            raise ValueError('exact nonoverlapping complete segment references required')
        position=ref['stop']
    if position!=len(index['files']):raise ValueError('complete capture segments required')
    def captured_rows():
        nonlocal metadata
        metadata=0
        for ref in segments:
            guard();raw=segment_reader(_copy(ref))
            if not isinstance(raw,bytes):raise ValueError('original capture segment bytes required')
            metadata+=len(raw)
            if len(raw)>MAX_FILE or metadata>MAX_METADATA_BYTES or sha256(raw).hexdigest()!=ref['bytes_sha256']:
                raise ValueError('bounded original capture segment bytes required')
            value=loads(raw)
            if (canonical(value)!=raw or set(value)!=set('schema index_id start stop objects segment_id'.split()) or value['schema']!=SEGMENT or
                    value['segment_id']!=identity({k:v for k,v in value.items() if k!='segment_id'}) or value['index_id']!=index['index_id'] or
                    type(value['start']) is not int or type(value['stop']) is not int or value['start']!=ref['start'] or value['stop']!=ref['stop'] or
                    not isinstance(value['objects'],list) or len(value['objects'])!=ref['stop']-ref['start']):raise ValueError('closed original capture segment required')
            for row,item in zip(value['objects'],index['files'][ref['start']:ref['stop']]):
                guard()
                if (not isinstance(row,dict) or set(row)!=ROW-{'dependencies','historical_links'} or
                        row['path']!=item['path'] or row['signature']!=item['signature'] or row['bytes']!=item['signature'][5] or row['id']!=identity(dict(path=row['path'],bytes_sha256=row['bytes_sha256']))):
                    raise ValueError('same indexed original segment row required')
                yield row
    _verify(index,guard)
    for row in captured_rows():
        if row['path'] in by_path:raise ValueError('unique original capture path required')
        by_path[row['path']]=dict(id=row['id'],bytes_sha256=row['bytes_sha256'])
    if 'current.json' not in by_path:raise ValueError('actual current pointer required')
    header=legacy._header(Path(index['store']),index['directories'],index['total_bytes'],by_path['current.json']['id'])
    def resolved():
        for row in captured_rows():yield legacy._resolve_row(row,by_path)
    return _write_pages(header,resolved,directory=directory,page_rows=page_rows,guard=guard,final_check=lambda:_verify(index,guard))
