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
from .state_storage import MAX_OBJECTS,MAX_DIRECTORY_OBJECTS,entries,read_private_file,require_private_directory
from . import state_archive_catalog as legacy

MAX_FILE=legacy.MAX_FILE
MAX_METADATA_BYTES=64*MAX_FILE
MAX_PAGE_ROWS=256
MAX_CATALOG_OBJECTS=legacy.MAX_CATALOG_OBJECTS
SCHEMA='earthship-shared-archive-catalog/v3'
PARTITIONED_SCHEMA='earthship-shared-archive-catalog/v4'
MAX_GRAPH_PARTITIONS=64
MAX_PARTITION_ROWS=4096
MAX_LOCAL_EDGES=65536
PAGE='earthship-shared-archive-catalog-page/v1'
HEADER=set('schema store directories total_bytes current_id file_inventory_complete internal_paths_closed domain_original_replay_qualified external_consumer_inventory_qualified execution_authorized automatic_actuation'.split())
ROW=set('id path bytes bytes_sha256 signature schema required_paths historical_paths external_references state_bytes_sha256 retain_until dependencies historical_links'.split())


def _copy(value):return loads(canonical({'value':value}))['value']
def _pin(value):return isinstance(value,str) and DIGEST.fullmatch(value) is not None
def _sig(value):return isinstance(value,list) and len(value)==8 and all(type(n) is int and n>=0 for n in value)


class _GraphPartitions:
    """Metadata slices only; preserve every original edge and filesystem owner."""
    def __init__(self,size):
        if type(size) is not int or not 1<=size<=MAX_PARTITION_ROWS:raise ValueError('bounded explicit graph partition size required')
        self.size=size;self.parts=[];self.position=0;self.start=0;self.owned=set();self.imports=set();self.edges=0;self.bytes=0

    def _flush(self):
        if not self.owned:return
        if len(self.parts)>=MAX_GRAPH_PARTITIONS:raise ValueError('catalog graph partition count exhausted')
        self.parts.append(dict(index=len(self.parts),start=self.start,stop=self.position,objects=len(self.owned),
            imports=len(self.imports),local_plan_nodes=len(self.owned)+len(self.imports),dependency_edges=self.edges,bytes=self.bytes,
            owned_ids_sha256=identity(sorted(self.owned)),import_ids_sha256=identity(sorted(self.imports))))
        self.start=self.position;self.owned=set();self.imports=set();self.edges=0;self.bytes=0

    def add(self,row,position):
        if type(position) is not int or position!=self.position:raise ValueError('complete ordered graph partition rows required')
        deps=row['dependencies'];node=row['id']
        if len(deps)>64:raise ValueError('original local per-node dependency bound exceeded')
        if node in self.owned:raise ValueError('unique original graph partition node required')
        added={dep for dep in deps if dep not in self.owned and dep not in self.imports and dep!=node}
        imports=len(self.imports)+len(added)-(1 if node in self.imports else 0)
        if self.owned and (len(self.owned)>=self.size or self.edges+len(deps)>MAX_LOCAL_EDGES or len(self.owned)+1+imports>MAX_OBJECTS):
            self._flush()
        self.owned.add(node);self.imports.discard(node)
        self.imports.update(dep for dep in deps if dep not in self.owned)
        self.edges+=len(deps);self.bytes+=row['bytes'];self.position+=1
        if len(self.owned)+len(self.imports)>MAX_OBJECTS or self.edges>MAX_LOCAL_EDGES:raise ValueError('original local graph budget exhausted')

    def finish(self):
        self._flush();return self.parts


def _partition_manifest(value):
    size=value['graph_partition_rows'];parts=value['graph_partitions'];_GraphPartitions(size)
    if not isinstance(parts,list) or not 1<=len(parts)<=MAX_GRAPH_PARTITIONS:raise ValueError('bounded complete catalog graph partitions required')
    position=0;physical=0
    fields=set('index start stop objects imports local_plan_nodes dependency_edges bytes owned_ids_sha256 import_ids_sha256'.split())
    for number,part in enumerate(parts):
        if (not isinstance(part,dict) or set(part)!=fields or any(type(part[k]) is not int or part[k]<0 for k in fields-{'owned_ids_sha256','import_ids_sha256'}) or
                part['index']!=number or part['start']!=position or not position<part['stop']<=value['object_count'] or
                part['objects']!=part['stop']-position or part['objects']>size or
                part['local_plan_nodes']!=part['objects']+part['imports'] or part['local_plan_nodes']>MAX_OBJECTS or
                part['dependency_edges']>MAX_LOCAL_EDGES or not _pin(part['owned_ids_sha256']) or not _pin(part['import_ids_sha256'])):
            raise ValueError('closed bounded original graph partition required')
        position=part['stop'];physical+=part['bytes']
    if position!=value['object_count'] or physical!=value['header']['total_bytes']:raise ValueError('complete graph partition coverage and bytes required')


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
        fields=set('schema header catalog_id object_count pages total_metadata_bytes flat_wire_bytes manifest_id'.split())
        if m.get('schema')==PARTITIONED_SCHEMA:fields|={'graph_partition_rows','graph_partitions'}
        if (canonical(m)!=self.content or set(m)!=fields or
                m['schema'] not in (SCHEMA,PARTITIONED_SCHEMA) or m['manifest_id']!=identity({k:v for k,v in m.items() if k!='manifest_id'}) or not _pin(m['catalog_id']) or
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
        if m['schema']==PARTITIONED_SCHEMA:_partition_manifest(m)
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
        graph=_GraphPartitions(m['graph_partition_rows']) if m['schema']==PARTITIONED_SCHEMA else None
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
                if graph is not None:graph.add(row,len(by_path)-1)
        if len(by_path)!=m['object_count'] or total!=h['total_bytes'] or (graph is None and edges>MAX_LOCAL_EDGES) or 'current.json' not in by_path or by_path['current.json']['id']!=h['current_id']:
            raise ValueError('complete original catalog totals/current pointer required')
        if graph is not None and graph.finish()!=m['graph_partitions']:raise ValueError('exact original graph partition membership/imports required')
        actual=set();directories={'.'}
        for path in entries(root):
            guard()
            if path.name in legacy.BUCKETS:
                require_private_directory(path);directories.add(path.name);actual.update(str(p.relative_to(root)) for p in entries(path,maximum=MAX_DIRECTORY_OBJECTS))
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


def _write_pages(header,objects,*,directory,page_rows,guard,expected_id=None,final_check=lambda:None,partition_rows=None):
    if type(page_rows) is not int or not 1<=page_rows<=MAX_PAGE_ROWS:raise ValueError('bounded explicit page size required')
    _header(header);root=Path(directory);source=Path(header['store'])
    if (not root.is_absolute() or root.resolve()!=root or root.exists() or root==source or source in root.parents or root in source.parents):
        raise ValueError('new separate literal catalog directory required')
    graph=_GraphPartitions(partition_rows) if partition_rows is not None else None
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
        if graph is not None:graph.add(row,count)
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
    if graph is not None:manifest.update(schema=PARTITIONED_SCHEMA,graph_partition_rows=partition_rows,graph_partitions=graph.finish())
    manifest['manifest_id']=identity(manifest)
    if metadata+len(canonical(manifest))>MAX_METADATA_BYTES:raise ValueError('aggregate catalog metadata bound exhausted')
    # Validate the complete prepared set before exposing its root. The pending
    # manifest is retained on refusal and cannot be opened as a finished set.
    raw=_write(root/'CATALOG.pending.json',manifest)
    CatalogPages(root,raw,'CATALOG.pending.json').revalidate(guard=guard)
    final_check()
    os.replace(root/'CATALOG.pending.json',root/'CATALOG.json')
    return CatalogPages(root,raw)


def write_catalog(catalog,*,directory,page_rows=MAX_PAGE_ROWS,guard=lambda:None,partition_rows=None):
    if type(page_rows) is not int or not 1<=page_rows<=MAX_PAGE_ROWS:raise ValueError('bounded explicit page size required')
    catalog=legacy.snapshot_catalog(catalog)
    if isinstance(catalog,CatalogPages):raise ValueError('original flat catalog required for compatibility export')
    legacy.revalidate(catalog,guard=guard)
    header={k:v for k,v in catalog.items() if k not in ('objects','catalog_id')}
    return _write_pages(header,lambda:iter(catalog['objects']),directory=directory,page_rows=page_rows,guard=guard,
        expected_id=catalog['catalog_id'],final_check=lambda:legacy.revalidate(catalog,guard=guard),partition_rows=partition_rows)


BINDING='earthship-catalog-capture-compatibility/v1'
TRANSPORT_SOURCES=frozenset({'household/state_archive_scan.py','household/state_archive_catalog_pages.py'})


def bind_capture(index,*,capture_parser_root,guard=lambda:None):
    """Pin a prior capture without rewriting its index or running older code.

    Only these two scan/transport modules may differ. Every row parser and
    domain dependency must have identical source bytes in both closures.
    The caller retains this receipt outside the immutable catalog page set.
    No replay, consumer, lifecycle or collection authority is upgraded.
    """
    from . import state_archive_scan as scan
    capture_parser_root=Path(capture_parser_root)
    index=scan._index(index,parser_root=capture_parser_root)
    captured=scan._sources(guard,root=capture_parser_root);current=scan._sources(guard)
    if (captured!=index['parser_sources'] or set(captured)!=set(current) or not TRANSPORT_SOURCES<=set(captured) or
            any(captured[n]['bytes_sha256']!=current[n]['bytes_sha256'] for n in captured if n not in TRANSPORT_SOURCES)):
        raise ValueError('unchanged complete row-parser source closure required')
    differences=[dict(path=n,captured_sha256=captured[n]['bytes_sha256'],validator_sha256=current[n]['bytes_sha256'])
        for n in sorted(TRANSPORT_SOURCES) if captured[n]['bytes_sha256']!=current[n]['bytes_sha256']]
    value=dict(schema=BINDING,index_id=index['index_id'],captured_parser_root=str(capture_parser_root),validator_parser_root=str(scan.PARSER_ROOT),
        captured_sources_id=identity(captured),validator_sources_id=identity(current),row_parser_sources={n:captured[n]['bytes_sha256'] for n in sorted(captured) if n not in TRANSPORT_SOURCES},
        transport_differences=differences,domain_original_replay_qualified=False,external_consumer_inventory_qualified=False,execution_authorized=False)
    value['binding_id']=identity(value)
    if len(canonical(value))>MAX_FILE:raise ValueError('bounded capture compatibility receipt required')
    return value


def _binding(index,binding,guard):
    from . import state_archive_scan as scan
    if binding is None:return scan._index(index),None
    binding=_copy(binding)
    if not isinstance(binding,dict) or not isinstance(binding.get('captured_parser_root'),str):
        raise ValueError('explicit pinned capture compatibility receipt required')
    root=Path(binding['captured_parser_root']);index=scan._index(index,parser_root=root)
    expected=bind_capture(index,capture_parser_root=root,guard=guard)
    if binding!=expected:raise ValueError('same original capture compatibility receipt required')
    return index,root


def _capture_rows(index,*,segments,segment_reader,guard,capture_binding):
    from .state_archive_scan import _index,_verify,MAX_SEGMENT_OBJECTS,SEGMENT
    capture_binding=None if capture_binding is None else _copy(capture_binding)
    index,parser_root=_binding(index,capture_binding,guard);segments=_copy(segments)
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
    _verify(index,guard,parser_root=parser_root)
    return index,parser_root,capture_binding,segments,captured_rows


def audit_capture_closure(index,*,segments,segment_reader,guard=lambda:None,capture_binding=None):
    """Inventory unresolved original edges without granting a closed catalog.

    Incomplete publication artifacts remain literal originals. This diagnostic
    never fabricates their missing states, removes edges, or authorizes cleanup.
    The original strict finish_capture contract is unchanged.
    """
    from .state_archive_scan import _verify
    index,parser_root,binding,segments,rows=_capture_rows(index,segments=segments,
        segment_reader=segment_reader,guard=guard,capture_binding=capture_binding)
    paths={item['path'] for item in index['files']};seen=set();unresolved=[];edges=total=report_bytes=0
    for row in rows():
        if row['path'] in seen:raise ValueError('unique original capture path required')
        seen.add(row['path']);total+=row['bytes']
        required=row['required_paths']
        if (not isinstance(required,list) or len(required)>64 or any(not isinstance(p,str) for p in required) or
                len(set(required))!=len(required)):
            raise ValueError('bounded literal original dependency paths required')
        edges+=len(required)
        missing=[p for p in required if p not in paths]
        if missing:
            item=dict(path=row['path'],object_id=row['id'],bytes_sha256=row['bytes_sha256'],schema=row['schema'],missing_paths=missing)
            report_bytes+=len(canonical(item))
            if report_bytes>MAX_FILE-4096:raise ValueError('unresolved dependency report budget exhausted')
            unresolved.append(item)
    if seen!=paths or total!=index['total_bytes'] or 'current.json' not in seen:
        raise ValueError('complete literal original inventory required')
    result=dict(schema='earthship-archive-capture-closure-audit/v1',index_id=index['index_id'],
        segment_refs_id=identity(segments),capture_binding_id=None if binding is None else binding['binding_id'],
        objects=len(seen),archive_bytes=total,dependency_edges=edges,unresolved=unresolved,
        unresolved_objects=len(unresolved),unresolved_targets=len({p for r in unresolved for p in r['missing_paths']}),
        file_inventory_complete=True,internal_paths_closed=not unresolved,
        domain_original_replay_qualified=False,external_consumer_inventory_qualified=False,
        filesystem_ownership_qualified=False,execution_authorized=False,automatic_actuation=False)
    result['audit_id']=identity(result);raw=canonical(result)
    if len(raw)>MAX_FILE:raise ValueError('bounded original closure audit required')
    # No reader/caller callback follows these terminal source/namespace checks.
    _binding(index,binding,guard);_verify(index,guard,parser_root=parser_root)
    return loads(raw)


def finish_capture(index,*,segments,segment_reader,directory,page_rows=MAX_PAGE_ROWS,guard=lambda:None,capture_binding=None,partition_rows=None):
    from .state_archive_scan import _verify
    index,parser_root,capture_binding,segments,captured_rows=_capture_rows(index,segments=segments,
        segment_reader=segment_reader,guard=guard,capture_binding=capture_binding)
    by_path={}
    for row in captured_rows():
        if row['path'] in by_path:raise ValueError('unique original capture path required')
        by_path[row['path']]=dict(id=row['id'],bytes_sha256=row['bytes_sha256'])
    if 'current.json' not in by_path:raise ValueError('actual current pointer required')
    header=legacy._header(Path(index['store']),index['directories'],index['total_bytes'],by_path['current.json']['id'])
    def resolved():
        for row in captured_rows():yield legacy._resolve_row(row,by_path)
    def final_check():
        _binding(index,capture_binding,guard)
        _verify(index,guard,parser_root=parser_root)
    return _write_pages(header,resolved,directory=directory,page_rows=page_rows,guard=guard,final_check=final_check,partition_rows=partition_rows)


def _held_preparation(item,row,incoming,read_original):
    """Identify an unissued, unattached preparation using its original bytes."""
    from .state_advice_originals import FIELDS,MAX_BYTES
    path=item['path']
    if (incoming!=0 or not path.startswith('advice-originals/') or
            row['schema'] not in ('earthship-household-advice-original/v2','earthship-household-advice-original/v3')):
        return None
    raw=read_original()
    value=loads(raw)
    if (isinstance(value,dict) and set(value)==FIELDS and len(raw)<=MAX_BYTES and canonical(value)==raw and
            isinstance(value['inputs'],dict) and isinstance(value['runtime_manifest'],dict) and
            all(_pin(value[k]) for k in ('bundle_id','input_snapshot_id','advisory_id')) and
            isinstance(value['producer_revision'],str) and len(value['producer_revision'])==40 and
            all(c in '0123456789abcdef' for c in value['producer_revision']) and
            value['issued'] is False and value['automatic_actuation'] is False and
            _pin(value['state_id']) and value['state_id']==Path(path).stem and _pin(value['state_bytes_sha256']) and
            value['evidence_id']==identity({k:v for k,v in value.items() if k!='evidence_id'}) and
            row['required_paths']==item['missing_paths']==['objects/'+value['state_id']+'.json']):
        return dict(**item,state_id=value['state_id'],state_bytes_sha256=value['state_bytes_sha256'],
            evidence_id=value['evidence_id'],incoming_reference_count=0,issued=False,
            classification='unattached_unissued_advice_preparation',disposition='retain_unresolved_original',
            retain_until=None,delivery_qualified=False,domain_original_replay_qualified=False)
    return None


def audit_capture_preparations(index,*,segments,segment_reader,guard=lambda:None,capture_binding=None):
    """Conservative custody for unattached, unissued advice preparation bytes.

    This is not proof of non-delivery or semantic replay. Every unresolved edge
    survives, every unresolved original stays retained, and strict catalogs still
    require a closed graph. Referenced or unsupported originals stay unclassified.
    """
    from .state_archive_scan import _verify
    index,parser_root,binding,segments,rows=_capture_rows(index,segments=segments,
        segment_reader=segment_reader,guard=guard,capture_binding=capture_binding)
    closure=audit_capture_closure(index,segments=segments,segment_reader=segment_reader,
        guard=guard,capture_binding=binding)
    unresolved={r['path']:r for r in closure['unresolved']};incoming={path:0 for path in unresolved};candidates={}
    for row in rows():
        for path in row['required_paths']:
            if path in incoming:incoming[path]+=1
        if row['path'] in unresolved:candidates[row['path']]=row
    held=[];unclassified=[];root=Path(index['store'])
    for path,item in unresolved.items():
        guard();row=candidates[path]
        def read_original():
            original=root/path;before=legacy.signature(original);raw,_=read_private_file(original,MAX_FILE)
            if before!=row['signature'] or legacy.signature(original)!=before or sha256(raw).hexdigest()!=row['bytes_sha256']:
                raise ValueError('same captured preparation original bytes required')
            return raw
        preparation=_held_preparation(item,row,incoming[path],read_original)
        if preparation is not None:
            held.append(preparation)
        else:unclassified.append(dict(**item,incoming_reference_count=incoming[path],
            disposition='retain_unresolved_original',retain_until=None))
    result=dict(schema='earthship-capture-preparation-custody/v1',index_id=index['index_id'],
        closure_audit_id=closure['audit_id'],segment_refs_id=closure['segment_refs_id'],
        objects=closure['objects'],archive_bytes=closure['archive_bytes'],dependency_edges=closure['dependency_edges'],
        unresolved_objects=closure['unresolved_objects'],unresolved_targets=closure['unresolved_targets'],
        held_preparations=held,unclassified_unresolved=unclassified,
        file_inventory_complete=closure['file_inventory_complete'],internal_paths_closed=closure['internal_paths_closed'],
        missing_state_bytes_recovered=False,domain_original_replay_qualified=False,external_consumer_inventory_qualified=False,
        filesystem_ownership_qualified=False,execution_authorized=False,automatic_actuation=False)
    result['custody_id']=identity(result);raw=canonical(result)
    if len(raw)>MAX_FILE:raise ValueError('bounded unresolved preparation custody required')
    _binding(index,binding,guard);_verify(index,guard,parser_root=parser_root)
    return loads(raw)


INVENTORY='earthship-retained-capture-inventory/v1'
INVENTORY_SUMMARY=set('objects archive_bytes dependency_edges unresolved_objects unresolved_targets internal_paths_closed file_inventory_complete missing_state_bytes_recovered domain_original_replay_qualified external_consumer_inventory_qualified filesystem_ownership_qualified execution_authorized automatic_actuation'.split())


def _inventory_file(path):
    path=Path(path)
    if not path.is_absolute() or path.resolve()!=path:raise ValueError('literal retained inventory input required')
    before=legacy.signature(path);raw,_=read_private_file(path,MAX_FILE)
    if legacy.signature(path)!=before:raise ValueError('inventory input changed during staging')
    return dict(path=str(path),bytes=len(raw),bytes_sha256=sha256(raw).hexdigest(),signature=before)


@dataclass(frozen=True)
class CaptureInventoryPages:
    """Complete typed captured references, never a closed CatalogPages object."""
    directory:Path
    content:bytes
    manifest_name:str='INVENTORY.json'
    _files:tuple=field(init=False,repr=False)
    _directory_signature:tuple=field(init=False,repr=False)
    _segment_directory_signature:tuple=field(init=False,repr=False)
    _validated:bool=field(init=False,repr=False,default=False)
    _locations:object=field(init=False,repr=False,default=None)
    _lookup_store:object=field(init=False,repr=False,default=None)

    def __post_init__(self):
        require_private_directory(self.directory)
        if self.manifest_name not in ('INVENTORY.json','INVENTORY.pending.json') or len(self.content)>MAX_FILE:
            raise ValueError('bounded literal inventory manifest required')
        m=loads(self.content);fields=set('schema index custody capture_binding segments summary inventory_id'.split())
        if (not isinstance(m,dict) or set(m)!=fields or canonical(m)!=self.content or m['schema']!=INVENTORY or
                m['inventory_id']!=identity({k:v for k,v in m.items() if k!='inventory_id'}) or
                not isinstance(m['summary'],dict) or set(m['summary'])!=INVENTORY_SUMMARY or
                any(m['summary'][k] is not False for k in ('missing_state_bytes_recovered','domain_original_replay_qualified','external_consumer_inventory_qualified','filesystem_ownership_qualified','execution_authorized','automatic_actuation')) or
                m['summary']['file_inventory_complete'] is not True or
                any(type(m['summary'][k]) is not int or m['summary'][k]<0 for k in ('objects','archive_bytes','dependency_edges','unresolved_objects','unresolved_targets')) or
                not 1<=m['summary']['objects']<=MAX_CATALOG_OBJECTS or type(m['summary']['internal_paths_closed']) is not bool or
                not isinstance(m['segments'],list) or not 1<=len(m['segments'])<=MAX_OBJECTS-3):
            raise ValueError('identified bounded retained inventory without authority required')
        refs=[m['index'],m['custody']];position=0
        for number,ref in enumerate(m['segments']):
            if (not isinstance(ref,dict) or set(ref)!=set('path bytes bytes_sha256 signature start stop'.split()) or
                    type(ref['start']) is not int or type(ref['stop']) is not int or ref['start']!=position or
                    not position<ref['stop']<=m['summary']['objects'] or ref['stop']-position>512 or
                    Path(ref['path']).name!='SEGMENT-%04d.json'%number):raise ValueError('complete ordered original inventory segments required')
            position=ref['stop'];refs.append({k:ref[k] for k in ('path','bytes','bytes_sha256','signature')})
        if position!=m['summary']['objects']:raise ValueError('full retained inventory coverage required')
        total=len(self.content);paths=set()
        for ref in refs:
            if (not isinstance(ref,dict) or set(ref)!=set('path bytes bytes_sha256 signature'.split()) or
                    not isinstance(ref['path'],str) or not Path(ref['path']).is_absolute() or Path(ref['path']).resolve()!=Path(ref['path']) or
                    ref['path'] in paths or type(ref['bytes']) is not int or not 1<=ref['bytes']<=MAX_FILE or not _pin(ref['bytes_sha256']) or not _sig(ref['signature'])):
                raise ValueError('bounded pinned literal inventory input required')
            paths.add(ref['path']);total+=ref['bytes']
        if total>MAX_METADATA_BYTES or len({Path(r['path']).parent for r in m['segments']})!=1:
            raise ValueError('bounded single inventory segment namespace required')
        segment_root=Path(m['segments'][0]['path']).parent;require_private_directory(segment_root)
        pinned={r['path']:tuple(r['signature']) for r in refs};pinned[str(self.directory/self.manifest_name)]=tuple(legacy.signature(self.directory/self.manifest_name))
        object.__setattr__(self,'_files',tuple(sorted(pinned.items())))
        object.__setattr__(self,'_directory_signature',tuple(legacy.signature(self.directory)))
        object.__setattr__(self,'_segment_directory_signature',tuple(legacy.signature(segment_root)))

    def _read(self,ref):
        path=Path(ref['path']);before=tuple(legacy.signature(path));raw,_=read_private_file(path,MAX_FILE)
        if (before!=dict(self._files)[str(path)] or tuple(legacy.signature(path))!=before or
                len(raw)!=ref['bytes'] or sha256(raw).hexdigest()!=ref['bytes_sha256']):
            raise ValueError('same pinned retained inventory bytes required')
        return raw

    def _metadata(self):
        m=loads(self.content);require_private_directory(self.directory)
        if (tuple(legacy.signature(self.directory))!=self._directory_signature or
                {p.name for p in entries(self.directory)}!={self.manifest_name}):raise ValueError('inventory manifest namespace changed')
        segment_root=Path(m['segments'][0]['path']).parent;require_private_directory(segment_root)
        if (tuple(legacy.signature(segment_root))!=self._segment_directory_signature or
                {str(p) for p in entries(segment_root)}!={r['path'] for r in m['segments']}):raise ValueError('complete inventory segment namespace changed')
        for path,sig in self._files:
            if tuple(legacy.signature(Path(path)))!=sig:raise ValueError('retained inventory metadata changed')
        if read_private_file(self.directory/self.manifest_name,MAX_FILE)[0]!=self.content:raise ValueError('retained inventory manifest changed')

    def _inputs(self):
        m=loads(self.content);index=loads(self._read(m['index']));custody=loads(self._read(m['custody']))
        refs=[{k:r[k] for k in ('start','stop','bytes_sha256')} for r in m['segments']];locations={r['start']:r for r in m['segments']}
        return m,index,custody,refs,lambda ref:self._read(locations[ref['start']])

    def revalidate(self,*,guard=lambda:None):
        object.__setattr__(self,'_validated',False)
        m,index,custody,refs,reader=self._inputs()
        actual=audit_capture_preparations(index,segments=refs,segment_reader=reader,guard=guard,capture_binding=m['capture_binding'])
        if actual!=custody or {k:actual[k] for k in INVENTORY_SUMMARY}!=m['summary']:
            raise ValueError('same complete original preparation custody required')
        self._metadata();object.__setattr__(self,'_validated',True);return True

    def iter_rows(self,*,guard=lambda:None):
        if not self._validated:raise ValueError('complete retained inventory validation required')
        object.__setattr__(self,'_validated',False)
        from .state_archive_scan import _verify
        m,index,custody,refs,reader=self._inputs()
        index,parser_root,binding,_,rows=_capture_rows(index,segments=refs,segment_reader=reader,guard=guard,capture_binding=m['capture_binding'])
        by_path={r['path']:dict(object_id=r['id'],bytes_sha256=r['bytes_sha256']) for r in rows()}
        dispositions={r['path']:r for r in [*custody['held_preparations'],*custody['unclassified_unresolved']]}
        for row in rows():
            resolved=[];unresolved=[]
            for path in row['required_paths']:
                if path in by_path:resolved.append(dict(path=path,**by_path[path]))
                else:unresolved.append(dict(path=path,object_id=None,expected_state_bytes_sha256=(row['state_bytes_sha256'] if path.startswith('objects/') and _pin(row['state_bytes_sha256']) else None)))
            yield dict(row,resolved_dependencies=resolved,unresolved_dependencies=unresolved,
                custody_disposition=dispositions.get(row['path'],{}).get('disposition','unassessed_retention'))
        _binding(index,binding,guard);_verify(index,guard,parser_root=parser_root);self._metadata();object.__setattr__(self,'_validated',True)

    def lookup(self,paths,*,guard=lambda:None):
        """Bounded discovery rows; never a closed catalog or collection permit.

        Locations are cached only after consuming the complete validated stream.
        Each later read rechecks pinned metadata and selected archive signatures.
        The caller still owes full final inventory validation when binding roots.
        """
        if (not isinstance(paths,(set,frozenset,list,tuple)) or len(paths)>MAX_OBJECTS or
                any(not isinstance(p,str) or len(p)>4096 for p in paths)):
            raise ValueError('bounded explicit retained inventory paths required')
        if not self._validated:raise ValueError('complete retained inventory validation required')
        try:
            self._metadata();m=loads(self.content)
            if self._locations is None:
                _,index,_,_,_=self._inputs();store=index['store'];del index
                locations={};number=0
                for position,row in enumerate(self.iter_rows(guard=guard)):
                    while position>=m['segments'][number]['stop']:number+=1
                    locations[row['path']]=(number,position-m['segments'][number]['start'])
                if len(locations)!=m['summary']['objects'] or not self._validated:
                    raise ValueError('complete unique retained inventory locations required')
                self._metadata()
                object.__setattr__(self,'_locations',MappingProxyType(locations))
                object.__setattr__(self,'_lookup_store',store)
            grouped={};result={};total=0
            for path in paths:
                if path in self._locations:
                    number,ordinal=self._locations[path];grouped.setdefault(number,[]).append((path,ordinal))
            for number,selected in grouped.items():
                guard();part=loads(self._read(m['segments'][number]))
                for path,ordinal in selected:
                    guard();row=part['objects'][ordinal]
                    if row['path']!=path or legacy.signature(Path(self._lookup_store)/path)!=row['signature']:
                        raise ValueError('selected retained inventory original changed')
                    if path not in result:
                        total+=len(canonical(row))
                        if total>MAX_FILE:raise ValueError('bounded retained inventory lookup response required')
                        result[path]=row
            self._metadata()
            # No callbacks after closing selected originals and metadata.
            for path,row in result.items():
                if legacy.signature(Path(self._lookup_store)/path)!=row['signature']:
                    raise ValueError('selected inventory original changed at lookup boundary')
            return result
        except BaseException:
            object.__setattr__(self,'_validated',False)
            object.__setattr__(self,'_locations',None)
            object.__setattr__(self,'_lookup_store',None)
            raise

    def summary(self):
        if not self._validated:raise ValueError('complete retained inventory validation required')
        self._metadata()
        m=loads(self.content);return dict(inventory_id=m['inventory_id'],**_copy(m['summary']))


def stage_capture_inventory(*,index_file,custody_file,segment_files,capture_binding,directory,guard=lambda:None):
    """Stage only; an explicit pinned finish must validate every original."""
    if not isinstance(segment_files,list) or not 1<=len(segment_files)<=MAX_OBJECTS-3:raise ValueError('bounded inventory segment files required')
    guard();index_ref=_inventory_file(index_file);custody_ref=_inventory_file(custody_file)
    index=loads(read_private_file(Path(index_file),MAX_FILE)[0]);custody=loads(read_private_file(Path(custody_file),MAX_FILE)[0])
    if custody.get('custody_id')!=identity({k:v for k,v in custody.items() if k!='custody_id'}) or custody.get('index_id')!=index.get('index_id'):
        raise ValueError('same identified original capture custody required')
    refs=[];position=0
    for number,path in enumerate(segment_files):
        guard();ref=_inventory_file(path);part=loads(read_private_file(Path(path),MAX_FILE)[0])
        if part.get('start')!=position:raise ValueError('complete original inventory ranges required')
        refs.append(dict(ref,start=part['start'],stop=part['stop']));position=part['stop']
    root=Path(directory);protected={Path(index['store']),Path(index_file).parent,Path(custody_file).parent,*[Path(p).parent for p in segment_files]}
    if (not root.is_absolute() or root.resolve()!=root or root.exists() or
            any(root==p or p in root.parents or root in p.parents for p in protected)):
        raise ValueError('new isolated retained inventory directory required')
    m=dict(schema=INVENTORY,index=index_ref,custody=custody_ref,capture_binding=_copy(capture_binding),segments=refs,
        summary={k:custody[k] for k in INVENTORY_SUMMARY});m['inventory_id']=identity(m)
    raw=canonical(m)
    if len(raw)>MAX_FILE:raise ValueError('bounded retained inventory manifest required')
    guard();root.mkdir(mode=0o700);_write(root/'INVENTORY.pending.json',m)
    view=CaptureInventoryPages(root,raw,'INVENTORY.pending.json');view._metadata()
    for path in (root/'INVENTORY.pending.json',root):
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
        try:os.fsync(fd)
        finally:os.close(fd)
    return dict(directory=str(root),pending_manifest_sha256=sha256(raw).hexdigest(),inventory_id=m['inventory_id'],complete=False,execution_authorized=False)


def _open_inventory(directory,pin,name):
    root=Path(directory)
    if not root.is_absolute() or root.resolve()!=root or not _pin(pin):raise ValueError('literal inventory directory and explicit manifest pin required')
    raw,_=read_private_file(root/name,MAX_FILE)
    if sha256(raw).hexdigest()!=pin:raise ValueError('original retained inventory manifest bytes required')
    return CaptureInventoryPages(root,raw,name)


def finish_capture_inventory(directory,*,pending_manifest_sha256,guard=lambda:None):
    view=_open_inventory(directory,pending_manifest_sha256,'INVENTORY.pending.json');view.revalidate(guard=guard)
    os.replace(view.directory/'INVENTORY.pending.json',view.directory/'INVENTORY.json')
    fd=os.open(view.directory,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    result=CaptureInventoryPages(view.directory,view.content)
    old={p:sig for p,sig in view._files if p!=str(view.directory/view.manifest_name)}
    if any(dict(result._files).get(p)!=sig for p,sig in old.items()):raise ValueError('inventory inputs changed during publication')
    result._metadata();object.__setattr__(result,'_validated',True);return result


def open_capture_inventory(directory,*,manifest_sha256,guard=lambda:None):
    view=_open_inventory(directory,manifest_sha256,'INVENTORY.json');view.revalidate(guard=guard);return view
