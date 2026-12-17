"""Bounded, dated captured rows across explicit private roots.

A complete file inventory is not a closed retention graph, current consumer
lease, domain replay, or authorization to collect. Original byte acquisition
and typed row producers are qualified separately by their execution receipts.
"""
from pathlib import Path
from hashlib import sha256
from types import MappingProxyType
from .codec import canonical,loads,identity
from .state_storage import read_private_file,require_private_directory,entries
from .state_archive_catalog import signature,MAX_FILE,MAX_CATALOG_OBJECTS
from .state_archive_catalog_pages import ROW,_row
from .state_archive_scan import _index
from .state_archive_snapshot import _write_new
from . import state_archive_copy as acquisition
from .state_archive_delta import PAGED_FULL_COPY_PLAN, validate_full_copy_plan

SCHEMA='earthship-shared-mapped-capture-inventory/v1'
FULL_SCHEMA='earthship-shared-mapped-capture-inventory/v2'
CONTINUED_SCHEMA='earthship-shared-mapped-capture-inventory/v3'
PAGED_SCHEMA='earthship-shared-mapped-capture-inventory/v4'
PAGED_FULL_SCHEMA='earthship-shared-mapped-capture-inventory/v5'
COMPACT_PAGED_FULL_SCHEMA='earthship-shared-mapped-capture-inventory/v6'
FULL_SCHEMAS=(FULL_SCHEMA,PAGED_FULL_SCHEMA,COMPACT_PAGED_FULL_SCHEMA)
CONTINUED_REUSE='earthship-shared-archive-delta-reuse-pages/v2'
CONTINUED_PAGE='earthship-shared-archive-delta-reuse-page/v2'
MAX_CAPTURE_ROOTS=64
PAGE='earthship-shared-mapped-capture-page/v1'
MAX_METADATA=128*1024**2
# Total sealed receipt or page bytes on disk. Writers and readers load
# individual bounded pages, while the index retains its own existing cap.
MAX_COMPACT_FULL_METADATA=256*1024**2
PAGE_ROWS=512


def _literal(path):
    path=Path(path)
    if not path.is_absolute() or path.resolve()!=path:
        raise ValueError('literal mapped inventory path required')
    return path


def _retained_roots(paths):
    """Names are local transport coordinates; physical namespaces stay literal."""
    if not isinstance(paths,(list,tuple)) or not 1<=len(paths)<MAX_CAPTURE_ROOTS:
        raise ValueError('bounded retained private root table required')
    values=[str(_literal(p)) for p in paths]
    if len(set(values))!=len(values):
        raise ValueError('distinct retained private roots required')
    return {'retained-%04d'%n:p for n,p in enumerate(sorted(values))}


def _continued_reuse_roots(proof,metadata,guard):
    if (type(proof['candidate_count']) is not int or not 1<=proof['candidate_count']<=MAX_CATALOG_OBJECTS or
            proof['start']!=0 or proof['stop']!=proof['candidate_count'] or
            proof['bound_files']!=proof['candidate_count'] or
            any(proof[k] is not False for k in ('original_bytes_rehashed',
                'domain_validation_recomputed','complete_current_catalog_qualified',
                'current_namespace_revalidated','consumer_roots_qualified',
                'collection_authorized','execution_authorized','automatic_actuation')) or
            proof['selected_reuse_metadata_bound'] is not True or
            proof['original_and_copied_signatures_rechecked'] is not True):
        raise ValueError('complete non-authoritative continued reuse proof required')
    roots=proof['roots']
    if (not isinstance(roots,dict) or roots!=_retained_roots(list(roots.values())) or
            proof['original_store'] in roots.values()):
        raise ValueError('literal bounded continued reuse roots required')
    baseline=_read(proof['baseline_manifest'],metadata,guard)
    if baseline.get('schema') not in (SCHEMA,CONTINUED_SCHEMA,PAGED_SCHEMA,*FULL_SCHEMAS):
        raise ValueError('actual identified baseline mapped inventory required')
    _identified(baseline,baseline['schema'],'inventory_id')
    if (baseline['inventory_id']!=proof['inventory_id'] or
            baseline['index']['sha256']!=proof['baseline_index_sha256'] or
            roots!=_retained_roots(list(baseline['roots'].values()))):
        raise ValueError('same baseline inventory and physical reuse roots required')
    return dict(roots)


def _read(ref,metadata,guard):
    if set(ref)!= {'path','sha256'} or not acquisition._pin(ref['sha256']):
        raise ValueError('explicit mapped input path and byte pin required')
    path=_literal(ref['path']);guard();before=signature(path)
    raw=read_private_file(path,MAX_FILE)[0]
    if signature(path)!=before or sha256(raw).hexdigest()!=ref['sha256']:
        raise ValueError('same pinned mapped inventory input required')
    if str(path) in metadata and metadata[str(path)]!=before:
        raise ValueError('mapped input changed between passes')
    metadata[str(path)]=before
    value=loads(raw)
    if canonical(value)!=raw:raise ValueError('canonical mapped input required')
    return value


def _read_index(ref,metadata,guard,*,paged=False):
    value=_read(ref,metadata,guard)
    if not paged:return _index(value,parser_root=value['parser_root'])
    from .state_archive_index_pages import open_capture_index
    value=open_capture_index(ref['path'],manifest_sha256=ref['sha256'],guard=guard)
    for path,sig in value.metadata.items():
        if path in metadata and metadata[path]!=sig:
            raise ValueError('paged mapped input changed between reads')
        metadata[path]=sig
    return value


def _identified(value,schema,key):
    if value.get('schema')!=schema or value.get(key)!=identity({k:v for k,v in value.items() if k!=key}):
        raise ValueError('identified mapped input required')


def _binding(value,indexed,roots):
    if not isinstance(value,dict) or set(value)!= {'retained_row','original_signature','root'}:
        raise ValueError('closed mapped row binding required')
    row=value['retained_row'];literal={k:v for k,v in row.items() if k!='custody_disposition'}
    if set(literal)!=ROW-{'dependencies','historical_links'}:
        raise ValueError('literal retained decoded row required')
    _row(dict(literal,dependencies=[],historical_links=[]))
    name=row['path'];item=indexed.get(name)
    if (item is None or value['original_signature']!=item['signature'] or
            row['bytes']!=item['signature'][5] or value['root'] not in roots or
            row['retain_until'] is not None or len(row['required_paths'])>64):
        raise ValueError('same anchored literal row and original signature required')
    return name


def _close(index,roots,physical,metadata,*,paged=False):
    # All external callbacks must have completed before this sweep.
    if paged:index.revalidate_metadata()
    for path,sig in metadata.items():
        if signature(Path(path))!=sig:raise ValueError('mapped metadata changed at closing boundary')
    for name,(root,sig) in physical.items():
        if signature(Path(roots[root])/name)!=sig:
            raise ValueError('mapped retained bytes changed at closing boundary')
    original=Path(index['store'])
    for item in index['files']:
        if item['bucket'] in acquisition.BUCKETS and signature(original/item['path'])!=item['signature']:
            raise ValueError('mapped immutable original changed at closing boundary')


def _full_capture_delta(ref,index,anchor,metadata,guard,*,paged=False):
    delta=_read(ref,metadata,guard)
    validate_full_copy_plan(delta,index,anchor,paged=paged)
    return delta


def write_full_mapped_inventory(*,anchor_ref,index_ref,delta_ref,decoded_refs,directory,guard=lambda:None):
    """A full capture has one private root and no reuse proof or old parser output."""
    return _write_mapped_inventory(anchor_ref=anchor_ref,index_ref=index_ref,
        reuse_ref=None,reuse_directory=None,decoded_refs=decoded_refs,directory=directory,
        guard=guard,full_delta_ref=delta_ref)


def write_mapped_inventory(*,anchor_ref,index_ref,reuse_ref,reuse_directory,
                           decoded_refs,directory,guard=lambda:None):
    return _write_mapped_inventory(anchor_ref=anchor_ref,index_ref=index_ref,
        reuse_ref=reuse_ref,reuse_directory=reuse_directory,decoded_refs=decoded_refs,
        directory=directory,guard=guard,full_delta_ref=None)


def write_continued_mapped_inventory(*,anchor_ref,index_ref,reuse_ref,reuse_directory,
                                     decoded_refs,directory,guard=lambda:None):
    """Continue actual mapped custody without a fabricated full snapshot."""
    return _write_mapped_inventory(anchor_ref=anchor_ref,index_ref=index_ref,
        reuse_ref=reuse_ref,reuse_directory=reuse_directory,decoded_refs=decoded_refs,
        directory=directory,guard=guard,full_delta_ref=None,continued=True)


def write_paged_mapped_inventory(*,anchor_ref,index_ref,reuse_ref,reuse_directory,
                                 decoded_refs,directory,guard=lambda:None):
    """Continue explicit private roots using an actual paged source index."""
    return _write_mapped_inventory(anchor_ref=anchor_ref,index_ref=index_ref,
        reuse_ref=reuse_ref,reuse_directory=reuse_directory,decoded_refs=decoded_refs,
        directory=directory,guard=guard,full_delta_ref=None,continued=True,paged_index=True)


def write_full_paged_mapped_inventory(*,anchor_ref,index_ref,delta_ref,
                                      decoded_refs,directory,guard=lambda:None):
    """All-reread paged capture; no baseline, reuse proof or legacy facade."""
    return _write_mapped_inventory(anchor_ref=anchor_ref,index_ref=index_ref,
        reuse_ref=None,reuse_directory=None,decoded_refs=decoded_refs,directory=directory,
        guard=guard,full_delta_ref=delta_ref,paged_index=True)


def _write_mapped_inventory(*,anchor_ref,index_ref,reuse_ref,reuse_directory,
                            decoded_refs,directory,guard,full_delta_ref,continued=False,paged_index=False):
    """Write provisional pages; publish a manifest only after exact closure."""
    metadata={};anchor=_read(anchor_ref,metadata,guard);index=_read_index(index_ref,metadata,guard,paged=paged_index)
    acquisition._identified(anchor,acquisition.PAGED_ANCHOR if paged_index else acquisition.ANCHOR,'anchor_id',acquisition.ANCHOR_FIELDS)
    if (anchor['source_index_id']!=index['index_id'] or anchor['source_index_sha256']!=index_ref['sha256'] or
            anchor['store']!=index['store'] or any(anchor[k] is not False for k in
            ('source_lease_active','source_archive_modified','collection_authorized','automatic_actuation'))):
        raise ValueError('same non-authoritative anchored index required')
    full=full_delta_ref is not None
    metadata_limit=MAX_METADATA
    schema=PAGED_SCHEMA if paged_index else CONTINUED_SCHEMA if continued else SCHEMA
    if full:
        delta=_full_capture_delta(full_delta_ref,index,anchor,metadata,guard,paged=paged_index)
        schema=PAGED_FULL_SCHEMA if paged_index else FULL_SCHEMA
        if delta['schema']==PAGED_FULL_COPY_PLAN:
            schema=COMPACT_PAGED_FULL_SCHEMA
            metadata_limit=MAX_COMPACT_FULL_METADATA
        delta_plan_id=delta['plan_id'];reuse=None
        roots={'delta':str(_literal(anchor['destination'])/'archive')}
        if index['store'] in roots.values():raise ValueError('distinct original and private capture roots required')
    else:
        reuse=_read(reuse_ref,metadata,guard)
        _identified(reuse,CONTINUED_REUSE if continued else 'earthship-shared-archive-delta-reuse-pages/v1','proof_id')
        if (reuse['current_index_id']!=index['index_id'] or reuse['original_store']!=index['store'] or
                reuse['start']!=0 or reuse['stop']!=reuse['candidate_count'] or
                reuse['bound_files']!=reuse['candidate_count'] or
                any(reuse[k] is not False for k in ('current_namespace_revalidated',
                    'complete_current_catalog_qualified','consumer_roots_qualified','collection_authorized',
                    'execution_authorized','automatic_actuation'))):
            raise ValueError('complete non-authoritative same-anchor reuse proof required')
        roots=(_continued_reuse_roots(reuse,metadata,guard) if continued else
               {'baseline':str(_literal(reuse['copied_store']))})
        roots['delta']=str(_literal(anchor['destination'])/'archive')
        if len(set(roots.values()))!=len(roots) or index['store'] in roots.values():
            raise ValueError('distinct original and private capture roots required')
        delta_plan_id=reuse['delta_plan_id']
    for root in roots.values():require_private_directory(Path(root))
    if not full:
        reuse_directory=_literal(reuse_directory);require_private_directory(reuse_directory)
    if not isinstance(decoded_refs,list) or not (0 if continued else 1)<=len(decoded_refs)<=1024:
        raise ValueError('bounded explicit decoded segment references required')
    destination=_literal(directory)
    if destination.exists() or any(destination==Path(p) or Path(p) in destination.parents or destination in Path(p).parents
            for p in [index['store'],*roots.values(),*([str(reuse_directory)] if not full else []),*metadata]):
        raise ValueError('new isolated mapped inventory destination required')
    indexed={r['path']:r for r in index['files']};locations={};physical={};pins={};input_bytes=0;reuse_count=0
    page_refs=[]
    for number,ref in enumerate(reuse['pages'] if not full else []):
        if ref['ordinal']!=number or not 1<=ref['objects']<=512:
            raise ValueError('ordered bounded reuse pages required')
        path=reuse_directory/('PAGE-%04d.json'%number)
        page_ref=dict(path=str(path),sha256=ref['bytes_sha256']);part=_read(page_ref,metadata,guard)
        _identified(part,CONTINUED_PAGE if continued else 'earthship-shared-archive-delta-reuse-page/v1','page_id')
        if (part['delta_plan_id']!=reuse['delta_plan_id'] or part['ordinal']!=number or
                part['page_id']!=ref['page_id'] or len(part['bindings'])!=ref['objects']):
            raise ValueError('same complete original reuse page required')
        input_bytes+=signature(path)[5]
        if signature(path)[5]!=ref['bytes'] or input_bytes>MAX_METADATA:
            raise ValueError('bounded complete reuse metadata required')
        page_refs.append(page_ref)
        for name,binding in part['bindings'].items():
            mapped=binding if continued else dict(binding,root='baseline');actual=_binding(mapped,indexed,roots)
            if continued and mapped['root']=='delta':raise ValueError('retained roots cannot alias the fresh delta root')
            if name!=actual or name in locations:raise ValueError('unique literal reuse row required')
            row=binding['retained_row'];locations[name]=(number,name);physical[name]=(mapped['root'],row['signature']);pins[name]=row['bytes_sha256'];reuse_count+=1
    if not full and (reuse_count!=reuse['bound_files'] or input_bytes!=reuse['metadata_bytes']):
        raise ValueError('exact full reuse coverage and metadata bytes required')
    new={};full_locations={};position=0
    for decoded_number,ref in enumerate(decoded_refs):
        part=_read(ref,metadata,guard);_identified(part,'earthship-shared-archive-delta-decoded-segment/v1','segment_id')
        input_bytes+=signature(Path(ref['path']))[5]
        if (input_bytes>metadata_limit or part['anchor_id']!=anchor['anchor_id'] or
                part['anchored_at']!=anchor['anchored_at'] or part['source_index_id']!=index['index_id'] or
                part['delta_plan_id']!=delta_plan_id or part['copied_store']!=roots['delta'] or
                part['original_store']!=index['store'] or part['start']!=position or
                not position<part['stop']<=position+512 or len(part['objects'])!=part['stop']-position or
                any(part[k] is not False for k in ('current_namespace_revalidated','consumer_roots_qualified',
                    'collection_authorized','execution_authorized','automatic_actuation'))):
            raise ValueError('complete ordered same-anchor decoded segments required')
        position=part['stop']
        for decoded_offset,binding in enumerate(part['objects']):
            mapped=dict(binding,root='delta');name=_binding(mapped,indexed,roots)
            if name in locations or name in new or name in full_locations:raise ValueError('disjoint reused and decoded rows required')
            if full:full_locations[name]=(decoded_number,decoded_offset)
            else:new[name]=mapped
            physical[name]=('delta',binding['retained_row']['signature']);pins[name]=binding['retained_row']['bytes_sha256']
    if set(locations)|set(new)|set(full_locations)!=set(indexed):raise ValueError('exact complete anchored file coverage required')
    # Every mutable control is mapped to the actual fresh anchor copy, including
    # unchanged publication.lock, rather than duplicating that logical path.
    controls={r['path']:r for r in anchor['controls']}
    if set(controls)!={r['path'] for r in index['files'] if r['bucket'] not in acquisition.BUCKETS}:
        raise ValueError('complete anchored controls required')
    from .state_archive_catalog import _read_catalog_row
    for name,control in controls.items():
        row=_read_catalog_row(Path(index['store']),Path(index['store'])/name,indexed[name]['bucket'],
            retained_path=Path(roots['delta'])/name,guard=guard)
        if (row['bytes_sha256']!=control['bytes_sha256'] or row['signature']!=control['copy_signature'] or
                pins[name]!=row['bytes_sha256'] or control['source_signature']!=indexed[name]['signature']):
            raise ValueError('same frozen control bytes and source identity required')
        new[name]=dict(retained_row=row,original_signature=control['source_signature'],root='delta')
        physical[name]=('delta',row['signature'])
    destination.mkdir(mode=0o700);pages=[];buffer=[];output_bytes=0;unresolved=[];edges=0;total=0;cached_number=None;cached=None
    def flush():
        nonlocal buffer,output_bytes
        value=dict(schema=PAGE,anchor_id=anchor['anchor_id'],ordinal=len(pages),objects=buffer)
        value['page_id']=identity(value);raw=canonical(value);output_bytes+=len(raw)
        if len(raw)>MAX_FILE or output_bytes>metadata_limit:raise ValueError('bounded mapped output metadata required')
        name='PAGE-%04d.json'%len(pages);_write_new(destination/name,raw)
        pages.append(dict(path=name,objects=len(buffer),bytes=len(raw),sha256=sha256(raw).hexdigest(),page_id=value['page_id']))
        metadata[str(destination/name)]=signature(destination/name);buffer=[]
    for item in index['files']:
        guard();name=item['path']
        if name in new:mapped=new[name]
        elif full:
            number,offset=full_locations[name]
            if cached_number!=('full',number):
                cached=_read(decoded_refs[number],metadata,guard)['objects'];cached_number=('full',number)
            mapped=dict(cached[offset],root='delta')
        else:
            number,key=locations[name]
            if cached_number!=number:
                cached=_read(page_refs[number],metadata,guard)['bindings'];cached_number=number
            mapped=cached[key] if continued else dict(cached[key],root='baseline')
        row=mapped['retained_row'];missing=[p for p in row['required_paths'] if p not in indexed]
        if missing:
            unresolved.append(dict(path=name,missing_paths=missing,prior_disposition=row.get('custody_disposition'),disposition='unresolved_retained'))
            if len(canonical(unresolved))>MAX_FILE:raise ValueError('bounded unresolved inventory report required')
        if row['state_bytes_sha256'] is not None:
            states=[p for p in row['required_paths'] if p.startswith('objects/')]
            if len(states)!=1 or (states[0] in pins and pins[states[0]]!=row['state_bytes_sha256']):
                raise ValueError('same original state-byte dependency required')
        edges+=len(row['required_paths']);total+=row['bytes'];buffer.append(mapped)
        if len(buffer)==PAGE_ROWS:flush()
    if buffer:flush()
    manifest=dict(schema=schema,anchor_id=anchor['anchor_id'],anchored_at=anchor['anchored_at'],
        index=index_ref,roots=roots,pages=pages,provenance=(dict(anchor=anchor_ref,full_delta=full_delta_ref,decoded=decoded_refs) if full else
            dict(anchor=anchor_ref,reuse=reuse_ref,decoded=decoded_refs)),
        summary=dict(objects=len(indexed),archive_bytes=total,dependency_edges=edges,
            unresolved=unresolved,internal_paths_closed=not unresolved,file_inventory_complete=True,
            current_namespace_revalidated=False,consumer_roots_qualified=False,domain_replay_qualified=False,
            collection_authorized=False,execution_authorized=False,automatic_actuation=False))
    manifest['inventory_id']=identity(manifest);raw=canonical(manifest)
    if len(raw)>MAX_FILE or total!=index['total_bytes']:raise ValueError('bounded exact mapped inventory manifest required')
    guard();_close(index,roots,physical,metadata,paged=paged_index)
    _write_new(destination/'INVENTORY.json',raw)
    return dict(directory=str(destination),manifest_sha256=sha256(raw).hexdigest(),inventory_id=manifest['inventory_id'],**manifest['summary'])


class MappedCaptureInventory:
    """Independent bounded reader; never a retention CatalogPages object."""
    def __init__(self,directory,*,manifest_sha256):
        self.directory=_literal(directory);require_private_directory(self.directory)
        self.metadata={};self.manifest=_read(dict(path=str(self.directory/'INVENTORY.json'),sha256=manifest_sha256),self.metadata,lambda:None)
        m=self.manifest;self._content=canonical(m);full=m.get('schema')in FULL_SCHEMAS;continued=m.get('schema')in(CONTINUED_SCHEMA,PAGED_SCHEMA)
        schema=m.get('schema')
        if schema not in(SCHEMA,CONTINUED_SCHEMA,PAGED_SCHEMA,*FULL_SCHEMAS):raise ValueError('explicit mapped inventory schema required')
        _identified(m,schema,'inventory_id')
        if (set(m)!=set('schema anchor_id anchored_at index roots pages provenance summary inventory_id'.split()) or
                (not continued and set(m['roots'])!=({'delta'} if full else {'baseline','delta'})) or
                set(m['provenance'])!=({'anchor','full_delta','decoded'} if full else {'anchor','reuse','decoded'}) or not isinstance(m['pages'],list) or
                not 1<=len(m['pages'])<=1024 or any(m['summary'][k] is not False for k in
                ('current_namespace_revalidated','consumer_roots_qualified','domain_replay_qualified',
                 'collection_authorized','execution_authorized','automatic_actuation')) or
                m['summary']['file_inventory_complete'] is not True):
            raise ValueError('bounded non-authoritative mapped inventory required')
        for root in m['roots'].values():require_private_directory(_literal(root))
        if continued:
            retained={k:v for k,v in m['roots'].items() if k!='delta'}
            if 'delta' not in m['roots'] or retained!=_retained_roots(list(retained.values())):
                raise ValueError('bounded continued mapped roots required')
        if len(set(m['roots'].values()))!=len(m['roots']):
            raise ValueError('separate private mapped roots required')
        expected={'INVENTORY.json'}
        for number,ref in enumerate(m['pages']):
            if (set(ref)!=set('path objects bytes sha256 page_id'.split()) or
                    ref['path']!='PAGE-%04d.json'%number or type(ref['objects']) is not int or
                    not 1<=ref['objects']<=512 or type(ref['bytes']) is not int or
                    not 1<=ref['bytes']<=MAX_FILE or not acquisition._pin(ref['sha256'])):
                raise ValueError('complete ordered mapped page references required')
            expected.add(ref['path'])
        if {p.name for p in entries(self.directory)}!=expected:
            raise ValueError('complete mapped inventory namespace required')
        self.expected=expected;self.directory_signature=signature(self.directory);self._validated=False;self._locations=None;self._original_store=None;self._control_paths=None

    def _metadata(self):
        if canonical(self.manifest)!=self._content:
            raise ValueError('mapped manifest changed in memory')
        if (signature(self.directory)!=self.directory_signature or
                {p.name for p in entries(self.directory)}!=self.expected):
            raise ValueError('mapped inventory namespace changed')
        for name,sig in self.metadata.items():
            if signature(Path(name))!=sig:raise ValueError('mapped inventory input changed')

    def _rows(self,guard):
        total=0
        limit=MAX_COMPACT_FULL_METADATA if self.manifest['schema']==COMPACT_PAGED_FULL_SCHEMA else MAX_METADATA
        for number,ref in enumerate(self.manifest['pages']):
            part=_read(dict(path=str(self.directory/ref['path']),sha256=ref['sha256']),self.metadata,guard)
            _identified(part,PAGE,'page_id');total+=signature(self.directory/ref['path'])[5]
            if (total>limit or signature(self.directory/ref['path'])[5]!=ref['bytes'] or
                    part['anchor_id']!=self.manifest['anchor_id'] or part['ordinal']!=number or
                    part['page_id']!=ref['page_id'] or len(part['objects'])!=ref['objects']):
                raise ValueError('same bounded identified mapped page required')
            yield from part['objects']

    def revalidate(self,*,guard=lambda:None):
        self._validated=False;self._locations=None;self._metadata();m=self.manifest
        paged=m['schema']in(PAGED_SCHEMA,PAGED_FULL_SCHEMA,COMPACT_PAGED_FULL_SCHEMA)
        index=_read_index(m['index'],self.metadata,guard,paged=paged)
        if index['store'] in m['roots'].values():raise ValueError('original store cannot be a private copy root')
        anchor=_read(m['provenance']['anchor'],self.metadata,guard)
        acquisition._identified(anchor,acquisition.PAGED_ANCHOR if paged else acquisition.ANCHOR,'anchor_id',acquisition.ANCHOR_FIELDS)
        if (anchor['anchor_id']!=m['anchor_id'] or anchor['anchored_at']!=m['anchored_at'] or
                anchor['source_index_id']!=index['index_id'] or anchor['source_index_sha256']!=m['index']['sha256'] or
                str(Path(anchor['destination'])/'archive')!=m['roots']['delta']):
            raise ValueError('same original mapped anchor required')
        if m['schema']in FULL_SCHEMAS:
            delta=_full_capture_delta(m['provenance']['full_delta'],index,anchor,self.metadata,guard,paged=paged)
            if (m['schema']==COMPACT_PAGED_FULL_SCHEMA)!=(delta['schema']==PAGED_FULL_COPY_PLAN):
                raise ValueError('same mapped full-copy plan and metadata contract required')
        elif m['schema']in(CONTINUED_SCHEMA,PAGED_SCHEMA):
            reuse=_read(m['provenance']['reuse'],self.metadata,guard)
            _identified(reuse,CONTINUED_REUSE,'proof_id')
            roots=_continued_reuse_roots(reuse,self.metadata,guard);roots['delta']=str(Path(anchor['destination'])/'archive')
            if (roots!=m['roots'] or reuse['current_index_id']!=index['index_id'] or
                    reuse['original_store']!=index['store']):
                raise ValueError('same continued mapped root provenance required')
        controls={r['path']:r for r in anchor['controls']}
        if (len(controls)!=len(anchor['controls']) or set(controls)!={r['path'] for r in index['files'] if r['bucket'] not in acquisition.BUCKETS}):
            raise ValueError('same complete anchored control set required')
        indexed={r['path']:r for r in index['files']};physical={};pins={};states=[];unresolved=[];edges=total=0;locations={};page_number=0;page_start=0
        rows=iter(self._rows(guard))
        for position,item in enumerate(index['files']):
            while position>=page_start+m['pages'][page_number]['objects']:
                page_start+=m['pages'][page_number]['objects'];page_number+=1
            try:value=next(rows)
            except StopIteration:raise ValueError('complete mapped rows required') from None
            name=_binding(value,indexed,m['roots']);row=value['retained_row']
            if name!=item['path'] or name in physical:raise ValueError('same complete original mapped ordering required')
            if name in controls and (value['root']!='delta' or row['bytes_sha256']!=controls[name]['bytes_sha256'] or
                    row['signature']!=controls[name]['copy_signature']):
                raise ValueError('same anchored mapped controls required')
            locations[name]=(page_number,position-page_start)
            physical[name]=(value['root'],row['signature']);pins[name]=row['bytes_sha256']
            missing=[p for p in row['required_paths'] if p not in indexed]
            if missing:
                unresolved.append(dict(path=name,missing_paths=missing,prior_disposition=row.get('custody_disposition'),disposition='unresolved_retained'))
                if len(canonical(unresolved))>MAX_FILE:raise ValueError('bounded unresolved mapped report required')
            if row['state_bytes_sha256'] is not None:
                states.append((row['state_bytes_sha256'],[p for p in row['required_paths'] if p.startswith('objects/')]))
            edges+=len(row['required_paths']);total+=row['bytes']
        if next(rows,None) is not None:raise ValueError('no extra mapped rows permitted')
        for pin,paths in states:
            if len(paths)!=1 or (paths[0] in pins and pins[paths[0]]!=pin):
                raise ValueError('same mapped original state-byte binding required')
        actual=dict(objects=len(indexed),archive_bytes=total,dependency_edges=edges,unresolved=unresolved,
            internal_paths_closed=not unresolved,file_inventory_complete=True,current_namespace_revalidated=False,
            consumer_roots_qualified=False,domain_replay_qualified=False,collection_authorized=False,
            execution_authorized=False,automatic_actuation=False)
        if actual!=m['summary'] or total!=index['total_bytes']:
            raise ValueError('same complete mapped summary required')
        guard();self._metadata();_close(index,m['roots'],physical,self.metadata,paged=paged)
        self._locations=MappingProxyType(locations);self._original_store=index['store'];self._control_paths=frozenset(controls);self._validated=True
        return True

    def iter_rows(self,*,guard=lambda:None):
        if not self._validated:raise ValueError('complete mapped inventory validation required')
        self._validated=False
        yield from self._rows(guard)
        self.revalidate(guard=guard)

    def lookup(self,paths,*,guard=lambda:None):
        """Return bounded explicit mapped records, never a single-root facade.

        Locations retain only page coordinates. Every request rechecks metadata,
        selected private copies and selected original immutable files. Missing
        paths stay absent, allowing callers to preserve unavailable root states.
        """
        if (not isinstance(paths,(list,tuple,set,frozenset)) or len(paths)>16384 or
                any(not isinstance(p,str) or len(p)>4096 or Path(p).is_absolute() or
                    '..' in Path(p).parts or Path(p).as_posix()!=p for p in paths)):
            raise ValueError('bounded literal mapped lookup paths required')
        if not self._validated or self._locations is None:
            raise ValueError('complete mapped inventory validation required')
        try:
            self._metadata();grouped={};result={};size=0
            for name in set(paths):
                if name in self._locations:
                    number,offset=self._locations[name]
                    grouped.setdefault(number,[]).append((name,offset))
            for number,selected in sorted(grouped.items()):
                guard();ref=self.manifest['pages'][number]
                value=_read(dict(path=str(self.directory/ref['path']),sha256=ref['sha256']),self.metadata,guard)
                for name,offset in selected:
                    item=value['objects'][offset]
                    if item['retained_row']['path']!=name:
                        raise ValueError('same mapped lookup location required')
                    size+=len(canonical(item))+len(name)+8
                    if size>MAX_FILE:raise ValueError('bounded mapped lookup response required')
                    result[name]=item
            guard();self._metadata()
            # No callbacks after the complete selected-files closing sweep.
            for name,item in result.items():
                private=Path(self.manifest['roots'][item['root']])/name
                if signature(private)!=item['retained_row']['signature']:
                    raise ValueError('selected mapped copy changed at lookup boundary')
                if name not in self._control_paths and signature(Path(self._original_store)/name)!=item['original_signature']:
                    raise ValueError('selected mapped original changed at lookup boundary')
            return result
        except BaseException:
            self._validated=False;self._locations=None
            raise

    def summary(self):
        if not self._validated:raise ValueError('complete mapped inventory validation required')
        self._metadata()
        return dict(inventory_id=self.manifest['inventory_id'],**loads(canonical(self.manifest['summary'])))

    def original_store(self):
        """The validated original namespace; private roots remain explicit."""
        if not self._validated:raise ValueError('complete mapped inventory validation required')
        self._metadata()
        return self._original_store


def open_mapped_inventory(directory,*,manifest_sha256,guard=lambda:None):
    view=MappedCaptureInventory(directory,manifest_sha256=manifest_sha256)
    view.revalidate(guard=guard)
    return view


def audit_mapped_preparations(inventory,*,guard=lambda:None):
    """Classify unresolved dated rows while retaining every required path."""
    from collections import Counter
    from .state_archive_catalog_pages import _held_preparation

    if type(inventory) is not MappedCaptureInventory:
        raise ValueError('validated mapped archive inventory required')
    summary=inventory.summary()
    unresolved={item['path']:item for item in summary['unresolved']}
    incoming=Counter();candidates={}
    for binding in inventory.iter_rows(guard=guard):
        guard()
        row=binding['retained_row']
        incoming.update(path for path in row['required_paths'] if path in unresolved)
        if row['path'] in unresolved:
            candidates[row['path']]=binding
    if set(candidates)!=set(unresolved):
        raise ValueError('complete unresolved mapped population required')
    original=Path(inventory.original_store());held=[];unclassified=[]
    for name,item in unresolved.items():
        guard();binding=candidates[name];row=binding['retained_row']
        original_item=dict(path=name,object_id=row['id'],bytes_sha256=row['bytes_sha256'],
                           schema=row['schema'],missing_paths=item['missing_paths'])
        def read_original():
            path=original/name
            before=signature(path);raw=read_private_file(path,MAX_FILE)[0]
            if (before!=binding['original_signature'] or signature(path)!=before or
                    sha256(raw).hexdigest()!=row['bytes_sha256']):
                raise ValueError('same mapped preparation original bytes required')
            return raw
        preparation=_held_preparation(original_item,row,incoming[name],read_original)
        if preparation is not None:
            held.append(preparation)
        else:
            unclassified.append(dict(original_item,incoming_reference_count=incoming[name],
                disposition='retain_unresolved_original',retain_until=None))
    result=dict(schema='earthship-mapped-preparation-custody/v1',inventory_id=summary['inventory_id'],
        anchor_id=inventory.manifest['anchor_id'],anchored_at=inventory.manifest['anchored_at'],
        held_preparations=held,unclassified_unresolved=unclassified,
        unresolved_objects=len(unresolved),
        unresolved_targets=len({target for item in unresolved.values() for target in item['missing_paths']}),
        internal_paths_closed=summary['internal_paths_closed'],file_inventory_complete=True,
        missing_state_bytes_recovered=False,global_consumer_roots_qualified=False,
        collection_authorized=False,execution_authorized=False,automatic_actuation=False)
    result['custody_id']=identity(result);raw=canonical(result)
    if len(raw)>MAX_FILE:
        raise ValueError('bounded unresolved mapped preparation custody required')
    guard();inventory.revalidate()
    if inventory.summary()!=summary:
        raise ValueError('same mapped preparation population required')
    return loads(raw)


def capture_mapped_ancestors(inventory,paths,*,guard=lambda:None):
    """Bound selected consumer-reference transport, preserving missing parents.

    This resolves literal captured dependency paths; it does not validate the
    consumer's numerical results or qualify a current root/lease transaction.
    """
    from .state_archive_catalog_pages import MAX_LOCAL_EDGES
    if type(inventory) is not MappedCaptureInventory or not inventory._validated:
        raise ValueError('fully validated mapped capture required')
    if (not isinstance(paths,(list,tuple,set,frozenset)) or len(paths)>16384 or
            any(not isinstance(p,str) for p in paths)):
        raise ValueError('bounded explicit mapped consumer paths required')
    roots=sorted(set(paths));pending=set(roots);rows={};missing=set();edges=0;size=0
    summary=inventory.summary()
    while pending:
        guard()
        if len(rows)+len(missing)+len(pending)>16384:
            raise ValueError('bounded complete mapped ancestor graph required')
        batch=sorted(pending)[:512];pending.difference_update(batch)
        found=inventory.lookup(batch,guard=guard);missing.update(set(batch)-set(found))
        for name,value in found.items():
            if name in rows:continue
            row=value['retained_row'];edges+=len(row['required_paths'])
            size+=len(canonical(value))+len(name)+8
            if edges>MAX_LOCAL_EDGES or size>MAX_FILE-65536:
                raise ValueError('bounded mapped ancestor metadata required')
            rows[name]=value
            pending.update(p for p in row['required_paths'] if p not in rows and p not in missing)
        pending.difference_update(rows)
    guard();inventory._metadata()
    if inventory.summary()!=summary:raise ValueError('same mapped ancestor discovery inventory required')
    for name,value in rows.items():
        if signature(Path(inventory.manifest['roots'][value['root']])/name)!=value['retained_row']['signature']:
            raise ValueError('mapped ancestor copy changed at discovery boundary')
        if name not in inventory._control_paths and signature(Path(inventory._original_store)/name)!=value['original_signature']:
            raise ValueError('mapped ancestor original changed at discovery boundary')
    result=dict(schema='earthship-shared-mapped-capture-ancestors/v1',
        inventory_id=summary['inventory_id'],anchor_id=inventory.manifest['anchor_id'],
        anchored_at=inventory.manifest['anchored_at'],root_paths=roots,rows=rows,
        copied_roots=loads(canonical(inventory.manifest['roots'])),missing_paths=sorted(missing),
        provided_roots_paths_closed=not missing,required_edges=edges,
        captured_inventory_internal_paths_closed=summary['internal_paths_closed'],
        current_namespace_revalidated=False,consumer_roots_qualified=False,
        domain_replay_qualified=False,collection_authorized=False,
        execution_authorized=False,automatic_actuation=False)
    result['ancestor_id']=identity(result)
    if len(canonical(result))>MAX_FILE:raise ValueError('bounded mapped ancestor proof required')
    return result
