"""Read-only inventory of shared and legacy sensitivity consumer dependencies.

Every preparation, original and confirmation counts, including unindexed and
interrupted work. Expired presentation does not expire evidence. This inventory
neither replays numerical models nor supplies global collection authority.
"""
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import os,re
from .codec import canonical,loads,identity
from .state_fields import clock,DIGEST
from .state_storage import read_private_file,require_private_directory
from .state_archive_catalog import signature,catalog_rows,revalidate as revalidate_catalog,MAX_FILE
from .state_archive_exclusion import inventory_owner_lock
from .state_reader_lease import publication_reader
from .state_confirmation import read_confirmed_state

SCHEMA='earthship-shared-sensitivity-retention-roots/v1'
MAX_FILES=10000
MAX_BYTES=256*1024**2
NAME=re.compile(r'(source|block|original|view|issue|preparation|shared-issue|shared-preparation|shared-acquisition)-([a-f0-9]{64})\.json')


def _packed_metadata(root, relative, index):
    if (index is not None and relative.parent==Path('weather-blobs')
            and relative.suffix=='.json' and DIGEST.fullmatch(relative.stem)
            and index.covers(root,relative.stem)):
        return index.original_metadata(root,relative.stem)
    return None


def _shared_original(root, name, index):
    relative=Path(name)
    path=root/relative
    metadata=_packed_metadata(root,relative,index)
    if metadata is None:
        before=signature(path)
        raw=read_private_file(path,MAX_FILE)[0]
        if signature(path)!=before:raise ValueError('shared sensitivity dependency changed')
        return raw,before
    raw=index.read_wrapper(root,relative.stem)
    try:loose=signature(path)
    except FileNotFoundError:loose=None
    if loose is not None and loose!=metadata['signature']:
        raise ValueError('loose and packed sensitivity custody differ')
    if (len(raw)!=metadata['signature'][5] or sha256(raw).hexdigest()!=metadata['bytes_sha256']
            or index.original_metadata(root,relative.stem)!=metadata):
        raise ValueError('packed sensitivity dependency changed')
    return raw,metadata['signature']


def capture_packed(owner_store, *, shared_store, journal, intent_sha256, now, guard=lambda:None):
    """Capture declared sensitivity roots under the committed packed generation."""
    from .packed_archive_rollover import paired_packed_access
    with paired_packed_access(shared_store,journal,intent_sha256=intent_sha256,guard=guard) as (index, verify):
        proof=capture(owner_store,shared_store=shared_store,now=now,guard=guard,_packed_index=index)
        verify()
        return proof


def revalidate_packed(proof, *, journal, intent_sha256, guard=lambda:None):
    """Reopen the same explicit archive selection before checking dated roots."""
    from .packed_archive_rollover import paired_packed_access
    with paired_packed_access(proof['shared_store'],journal,intent_sha256=intent_sha256,guard=guard) as (index, _):
        return revalidate(proof,guard=guard,_packed_index=index)


def capture(owner_store,*,shared_store,now,guard=lambda:None,owner_exclusion=None,_packed_index=None):
    from weather_learning.scenario_retention import restore_compact,_unzip
    from weather_learning.shared_scenario_worker import _restore_preparation,ISSUE_SCHEMA
    from .state_archive_runtime import RuntimeFiles
    owner=Path(owner_store);shared=Path(shared_store);folder=owner/'scenario-reports';at=clock(now)
    if any(not p.is_absolute() or p.resolve()!=p for p in (owner,shared)):
        raise ValueError('literal original sensitivity owner and shared store required')
    require_private_directory(owner);require_private_directory(folder);require_private_directory(shared)
    files={};shared_files={};external=RuntimeFiles(guard);references={};frontier={};environments={}
    reports={};preparations={};issues={};views={};runtime_ids=set();prepared_runtime_ids=set();input_ids={};total=0
    acquisitions={};prepared_reference_ids=set()
    publish_lock=owner/'scenario-publish.lock'
    publish_lock_present=publish_lock.exists() or publish_lock.is_symlink()
    locks=[owner/'production-scenario-worker.lock',*([publish_lock] if publish_lock_present else [])]
    with ExitStack() as stack:
        held=[stack.enter_context(inventory_owner_lock(path,exclusion=owner_exclusion,shared_store=shared)) for path in locks]
        check=guard if owner_exclusion is None else owner_exclusion.verify
        if owner_exclusion is not None:owner_exclusion.require(shared/'publication.lock')
        directory_signature=signature(folder)
        names=[]
        with os.scandir(folder) as entries:
            for entry in entries:
                guard()
                if len(names)>=MAX_FILES or NAME.fullmatch(entry.name) is None:
                    raise ValueError('bounded classified sensitivity namespace required')
                names.append(entry.name)
        def read(path,maximum=MAX_FILE):
            nonlocal total
            guard();before=signature(path);raw=read_private_file(path,maximum)[0]
            if signature(path)!=before:raise ValueError('sensitivity original changed while reading')
            total+=len(raw)
            if total>MAX_BYTES:raise ValueError('sensitivity inventory byte bound exceeded')
            files[str(path.relative_to(owner))]=dict(bytes_sha256=sha256(raw).hexdigest(),bytes=len(raw),signature=before)
            value=loads(raw)
            if not isinstance(value,dict) or canonical(value)!=raw:raise ValueError('canonical sensitivity original required')
            return value,raw
        def producer(value):
            from weather_learning.retained_scenarios import producer_reference
            if isinstance(value,dict) and 'schema' in value:
                value=producer_reference(value)
                value={k:value[k] for k in ('stage','deployment_sha256','python_path','python_sha256') if k in value}
            if (not isinstance(value,dict) or set(value) not in ({'stage','deployment_sha256'},{'stage','deployment_sha256','python_path','python_sha256'}) or
                    not isinstance(value['stage'],str) or not Path(value['stage']).is_absolute() or
                    Path(value['stage']).resolve()!=Path(value['stage']) or not isinstance(value['deployment_sha256'],str)
                    or not DIGEST.fullmatch(value['deployment_sha256'])):
                raise ValueError('closed original sensitivity producer dependency required')
            claim=dict(kind='native_producer',reference=value);frontier[identity(claim)]=claim
        def original_shared(data):
            from .recorded_sensitivity_inputs import FIELDS,REF_FIELDS
            if (not isinstance(data,dict) or set(data)!=FIELDS or data['inputs_id']!=identity({k:v for k,v in data.items() if k!='inputs_id'})
                    or data['schema']!='earthship-shared-sensitivity-inputs/v1' or data['collection_authorized'] is not False
                    or data['automatic_actuation'] is not False):
                raise ValueError('closed original sensitivity input dependency required')
            ref=data['reference']
            if (not isinstance(ref,dict) or set(ref)!=REF_FIELDS or ref['schema']!='earthship-shared-sensitivity-input-reference/v1'
                    or ref['reference_id']!=identity({k:v for k,v in ref.items() if k!='reference_id'})
                    or ref['store']!=str(shared) or clock(ref['acquired_at'])>at or ref['automatic_actuation'] is not False):
                raise ValueError('same original sensitivity shared reference required')
            if ref['reference_id'] in references:
                if input_ids[ref['reference_id']]!=data['inputs_id']:
                    raise ValueError('same sensitivity reference has different copied inputs')
                return
            lease=publication_reader(shared,guard=guard) if owner_exclusion is None else owner_exclusion.borrow(shared/'publication.lock')
            with lease as shared_check:
                shared_check();marker,state=read_confirmed_state(shared,ref['state_id'],guard=shared_check)
                bundle=state['forecast'];prepared=data['preparation'];retention=prepared['input_retention']
                if (state!=data['state'] or marker!=data['confirmation'] or bundle is None
                        or ref['snapshot_id']!=state['snapshot']['snapshot_id'] or ref['confirmation_id']!=marker['confirmation_id']
                        or any(ref[k]!=bundle[k] for k in ('bundle_id','input_snapshot_id','origin','valid_until'))
                        or ref['preparation_blob']!=bundle['selection_id'] or ref['preparation_id']!=prepared['preparation_id']
                        or ref['inputs_id']!=prepared['inputs_id'] or ref['inputs_id']!=data['intake']['inputs_id']
                        or not clock(marker['confirmed_at'])<=clock(ref['acquired_at'])<clock(ref['valid_until'])):
                    raise ValueError('actual original sensitivity shared custody differs')
                expected={
                    'objects/'+ref['state_id']+'.json':canonical(state),
                    'state-emissions/'+ref['state_id']+'.json':canonical(marker),
                }
                originals={}
                for path,wanted in expected.items():
                    raw,before=_shared_original(shared,path,_packed_index)
                    if raw!=wanted:raise ValueError('shared sensitivity dependency changed')
                    originals[path]=(raw,before)
                for pin,value in ((ref['preparation_blob'],prepared),(retention['blob_sha256'],data['intake'])):
                    if not isinstance(pin,str) or not DIGEST.fullmatch(pin):raise ValueError('original sensitivity blob identity required')
                    path='weather-blobs/'+pin+'.json'
                    raw,before=_shared_original(shared,path,_packed_index);blob=loads(raw)
                    if (set(blob)!={'schema','bytes_sha256','uncompressed_bytes','gzip_base64'}
                            or blob['schema']!='earthship-weather-original-blob/v1' or canonical(blob)!=raw):
                        raise ValueError('original sensitivity blob transport differs')
                    encoded=canonical(value);restored=_unzip(blob['gzip_base64'],MAX_FILE)
                    if (restored!=encoded or len(restored)!=blob['uncompressed_bytes'] or sha256(restored).hexdigest()!=pin
                            or blob['bytes_sha256']!=pin):
                        raise ValueError('original sensitivity blob bytes differ')
                    originals[path]=(raw,before)
                for path,(raw,before) in originals.items():
                    record=dict(bytes_sha256=sha256(raw).hexdigest(),bytes=len(raw),signature=before)
                    if path in shared_files and shared_files[path]!=record:raise ValueError('shared dependency changed between originals')
                    shared_files[path]=record
                references[ref['reference_id']]=ref
                input_ids[ref['reference_id']]=data['inputs_id']
            producer(data['intake']['handoff']['producer'])
            thermal=prepared.get('thermal')
            if thermal is not None:
                from native_thermal_artifact import LIMITS
                for role,reference in thermal['capture']['candidate']['originals'].items():
                    external.add(reference['path'],reference['sha256'],role='sensitivity_native_'+role,maximum=LIMITS[role],private=True)
        def consume_report(pin,value):
            # Keep a single decoded original alive. In particular, a legacy
            # thermal context must not survive into the next reconstruction.
            report=restore_compact(owner,pin,guard=guard,owner=held[0] if owner_exclusion is None else None,
                owner_exclusion=owner_exclusion);record=report.to_dict()
            reports[pin]=dict(capsule_sha256=value['capsule_sha256'],schema=record['schema'])
            for reference in value['references']:
                if reference['kind']=='parent':
                    external.add(reference['file'],reference['bytes_sha256'],role='legacy_sensitivity_parent',maximum=2097152,private=True)
            if record['schema']=='earthship-original-shared-weather-scenario-report/v1':
                original_shared(record['inputs']['shared']);runtime_ids.add(record['runtime']['runtime_id'])
                env=record['runtime']['base']['environment'];environments[identity(env)]=env
            else:
                runtime_ids.add(identity(dict(source_package_sha256=record['runtime']['source_package_sha256'],
                    environment=record['runtime']['environment'])))
                context=record['inputs']['household_inputs']['thermal_context']
                if isinstance(context,dict) and 'producer' in context:
                    producer(context['producer'])
                    claim=dict(kind='numerical_environment',environment=context['native_environment'],binary_files=context['native_binary_files'])
                    frontier[identity(claim)]=claim
                env=record['runtime']['environment'];environments[identity(env)]=env
        for name in sorted(names):
            kind,pin=NAME.fullmatch(name).groups();value,raw=read(folder/name)
            if kind=='block':
                from weather_learning.sensitivity_byte_store import validate_block
                validate_block(value,expected_sha256=pin)
            elif kind=='source':
                if set(value)!={'schema','value_sha256','bytes','gzip_base64'} or value['schema']!='earthship-scenario-source-chunk/v1':
                    raise ValueError('closed sensitivity source chunk required')
                expanded=_unzip(value['gzip_base64'],MAX_FILE)
                if len(expanded)!=value['bytes'] or sha256(expanded).hexdigest()!=pin or value['value_sha256']!=pin:
                    raise ValueError('original sensitivity source chunk differs')
            elif kind=='original':
                consume_report(pin,value)
            elif kind=='shared-acquisition':
                from weather_learning.shared_scenario_worker import _validate_acquisition
                from .shared_sensitivity_inputs import read_registered_inputs
                _validate_acquisition(value)
                if identity(value['binding'])!=pin or clock(value['prepared_at'])>at:
                    raise ValueError('original sensitivity acquisition filename or clock differs')
                recorded=read_registered_inputs(value['reference'],store=shared,guard=guard,owner_exclusion=owner_exclusion,
                    owner=held[0] if owner_exclusion is None else None)
                original_shared(recorded.to_dict())
                prepared_runtime_ids.add(value['binding']['runtime_id'])
                acquisitions[pin]=value['reference']['reference_id']
            elif kind in ('preparation','shared-preparation'):
                binding=value['binding']
                if identity(binding)!=pin:raise ValueError('original sensitivity opportunity filename differs')
                if kind=='shared-preparation':
                    payload=_restore_preparation(value,binding,store=owner,guard=guard,
                        owner=held[0] if owner_exclusion is None else None,owner_exclusion=owner_exclusion)
                    original_shared(payload['shared'])
                    if value['schema']=='earthship-shared-sensitivity-worker-preparation/v3':
                        from weather_learning.sensitivity_reference_store import _runtime
                        runtime=_runtime(owner,value['runtime_reference'],binding=binding,guard=guard)
                        runtime_ids.add(runtime['runtime_id'])
                        env=runtime['base']['environment'];environments[identity(env)]=env
                    if not clock(payload['shared']['reference']['acquired_at'])<=clock(payload['prepared_at'])<=at:
                        raise ValueError('original durable sensitivity preparation clock differs')
                    prepared_runtime_ids.add(binding['runtime_id'])
                    prepared_reference_ids.add(payload['shared']['reference']['reference_id'])
                else:
                    if (set(value)!={'schema','binding','prepared_at'} or value['schema']!='earthship-production-scenario-preparation/v1'
                            or clock(value['prepared_at'])>at):raise ValueError('closed original legacy sensitivity preparation required')
                    producer(binding['producer']);prepared_runtime_ids.add(binding['runtime_sha256'])
                preparations[pin]=kind
            elif kind in ('issue','shared-issue'):
                if (set(value)!=({'schema','binding','preparation_sha256','original_report_sha256'} if kind=='shared-issue' else {'schema','binding','original_report_sha256'})
                        or value['schema']!=(ISSUE_SCHEMA if kind=='shared-issue' else 'earthship-production-scenario-issue/v1')
                        or identity(value['binding'])!=pin):raise ValueError('closed original sensitivity issue required')
                issues[pin]=value
            else:
                if (set(value)!=set('schema original_report_sha256 capsule_sha256 report_sha256 cache_bytes_sha256 origin generated_at valid_until published_at automatic_actuation receipt_sha256'.split())
                        or value['schema']!='earthship-confirmed-scenario-view/v1' or value['report_sha256']!=pin
                        or value['receipt_sha256']!=identity({k:v for k,v in value.items() if k!='receipt_sha256'})
                        or value['automatic_actuation'] is not False
                        or not clock(value['origin'])<=clock(value['generated_at'])<=clock(value['published_at'])<clock(value['valid_until'])
                        or clock(value['published_at'])>at):raise ValueError('closed original sensitivity confirmation required')
                views[pin]=value
        for pin,index in issues.items():
            if pin not in preparations or index['original_report_sha256'] not in reports:
                raise ValueError('indexed sensitivity original or first preparation missing')
            if 'preparation_sha256' in index:
                prepared=loads(read_private_file(folder/('shared-preparation-'+pin+'.json'),MAX_FILE)[0])
                if index['preparation_sha256']!=prepared['preparation_sha256']:
                    raise ValueError('indexed sensitivity first preparation differs')
        for view in views.values():
            report=reports.get(view['original_report_sha256'])
            if report is None or view['capsule_sha256']!=report['capsule_sha256']:
                raise ValueError('confirmed sensitivity original missing or changed')
        cache_path=owner/'scenario-advisory.json';cache_present=cache_path.exists() or cache_path.is_symlink()
        cache_confirmation_status='absent'
        if cache_present:
            cache,raw=read(cache_path,65536);receipt=views.get(cache['report_sha256'])
            if (cache.get('schema') not in ('earthship-production-weather-sensitivity/v1','earthship-production-weather-sensitivity/v2')
                    or cache['report_sha256']!=identity({k:v for k,v in cache.items() if k!='report_sha256'})
                    or cache['original_report_sha256'] not in reports or cache.get('automatic_actuation') is not False):
                raise ValueError('identified retained sensitivity cache required')
            if receipt is not None and (receipt['cache_bytes_sha256']!=sha256(raw).hexdigest()
                    or any(receipt[k]!=cache[k] for k in ('origin','generated_at','valid_until','original_report_sha256'))):
                raise ValueError('current sensitivity cache readback receipt differs')
            cache_confirmation_status='unconfirmed' if receipt is None else 'confirmed_original_bytes'
        for lock in held:lock.verify()
        check();external.verify()
        proof=dict(schema=SCHEMA,owner_store=str(owner),shared_store=str(shared),assessed_at=now,
            directory_signature=directory_signature,publish_lock_present=publish_lock_present,files=files,shared_files=shared_files,
            external_files=sorted(external.rows.values(),key=lambda r:r['path']),
            original_references=sorted(references.values(),key=lambda r:r['reference_id']),
            source_frontier=sorted(frontier.values(),key=identity),numerical_environments=sorted(environments.values(),key=identity),
            unresolved_preparation_runtime_ids=sorted(prepared_runtime_ids-runtime_ids),
            retained_reports=len(reports),indexed_reports=len(issues),preparations=len(preparations),
            pending_preparations=len(set(preparations)-set(issues)),confirmed_views=len(views),cache_present=cache_present,
            acquisitions=len(acquisitions),pending_acquisitions=len(set(acquisitions.values())-prepared_reference_ids),
            cache_confirmation_status=cache_confirmation_status,
            retained_bytes=total,consumer_inventory_complete=True,declared_runtime_frontier_resolved=False,
            numerical_replay_performed=False,global_consumer_roots_qualified=False,execution_authorized=False,automatic_actuation=False)
        proof['proof_id']=identity(proof)
        if len(canonical(proof))>MAX_FILE:raise ValueError('bounded sensitivity proof metadata required')
        revalidate(proof,guard=guard,_packed_index=_packed_index)
        return proof


def revalidate(proof,*,guard=lambda:None,_packed_index=None):
    if (proof.get('schema')!=SCHEMA or proof.get('proof_id')!=identity({k:v for k,v in proof.items() if k!='proof_id'})):
        raise ValueError('same original sensitivity consumer proof required')
    owner=Path(proof['owner_store']);shared=Path(proof['shared_store']);folder=owner/'scenario-reports'
    require_private_directory(owner);require_private_directory(folder);require_private_directory(shared)
    if ((owner/'scenario-publish.lock').exists() or (owner/'scenario-publish.lock').is_symlink())!=proof['publish_lock_present']:
        raise ValueError('sensitivity publisher lock appeared or disappeared after inventory')
    if signature(folder)!=proof['directory_signature']:raise ValueError('sensitivity namespace changed after inventory')
    for root,records,index in ((owner,proof['files'],None),(shared,proof['shared_files'],_packed_index)):
        for name,record in records.items():
            guard();relative=Path(name)
            if relative.is_absolute() or '..' in relative.parts:
                raise ValueError('sensitivity original changed after inventory')
            metadata=_packed_metadata(root,relative,index)
            current=signature(root/relative) if metadata is None else metadata['signature']
            if current!=record['signature'] or metadata is not None and metadata['bytes_sha256']!=record['bytes_sha256']:
                raise ValueError('sensitivity original changed after inventory')
    for row in proof['external_files']:
        guard()
        if signature(Path(row['path']))!=row['signature']:raise ValueError('external sensitivity dependency changed')
    if not proof['cache_present'] and ((owner/'scenario-advisory.json').exists() or (owner/'scenario-advisory.json').is_symlink()):
        raise ValueError('sensitivity cache appeared after inventory')
    if signature(folder)!=proof['directory_signature']:raise ValueError('sensitivity namespace changed during revalidation')
    return True


def bind_catalog(proof,*,catalog,guard=lambda:None):
    """Resolve declared shared paths into existing catalog custody identities."""
    if proof['shared_store']!=catalog['store']:raise ValueError('same original sensitivity shared catalog required')
    revalidate(proof,guard=guard);revalidate_catalog(catalog,guard=guard)
    found={}
    for row in catalog_rows(catalog,guard=guard):
        guard()
        if row['path'] in proof['shared_files']:
            record=proof['shared_files'][row['path']]
            if any(row[k]!=record[k] for k in ('bytes','bytes_sha256','signature')):
                raise ValueError('sensitivity shared catalog bytes differ')
            found[row['path']]=row['id']
    if set(found)!=set(proof['shared_files']):raise ValueError('sensitivity original missing from shared catalog')
    result=dict(schema='earthship-bound-sensitivity-consumer-roots/v1',proof_id=proof['proof_id'],catalog_id=catalog['catalog_id'],
        roots=dict(cross_store_dependency=sorted(found.values())),consumer_inventory_complete=True,
        global_consumer_roots_qualified=False,execution_authorized=False,automatic_actuation=False)
    result['binding_id']=identity(result);revalidate(proof,guard=guard);revalidate_catalog(catalog,guard=guard)
    return result


def bind_packed_inventory(proof, *, inventory, inventory_sha256, journal, intent_sha256, guard=lambda:None):
    """Resolve declared sensitivity roots through the existing paged packed inventory."""
    from .packed_archive_rollover import paired_packed_access
    from .packed_archive_inventory_pages import _inventory_rows, _open_inventory, _unchanged

    shared=proof['shared_store']
    with paired_packed_access(shared,journal,intent_sha256=intent_sha256,guard=guard) as (index, verify):
        revalidate(proof,guard=guard,_packed_index=index)
        metadata={}
        manifest,pages,size=_open_inventory(inventory,inventory_sha256,metadata,guard)
        if manifest['store']!=shared or manifest['intent_sha256']!=intent_sha256:
            raise ValueError('same original sensitivity packed inventory required')
        records=proof['shared_files'];found=set()
        for row in _inventory_rows(manifest,pages,size,metadata,guard):
            if row['role'] not in ('ordinary','member') or row['path'] not in records:
                continue
            record=records[row['path']]
            if (row['signature']!=record['signature']
                    or row['role']=='member' and row['bytes_sha256']!=record['bytes_sha256']):
                raise ValueError('sensitivity packed inventory bytes differ')
            found.add(row['path'])
        if found!=set(records):
            raise ValueError('sensitivity original missing from packed inventory')
        roots=[identity(dict(path=path,bytes_sha256=records[path]['bytes_sha256'])) for path in sorted(found)]
        result=dict(schema='earthship-packed-sensitivity-consumer-roots/v1',proof_id=proof['proof_id'],
            inventory_id=manifest['inventory_id'],intent_sha256=intent_sha256,
            roots=dict(cross_store_dependency=sorted(roots)),consumer_inventory_complete=True,
            global_consumer_roots_qualified=False,execution_authorized=False,
            collection_authorized=False,automatic_actuation=False)
        revalidate(proof,guard=guard,_packed_index=index)
        verify()
        if not _unchanged(metadata):
            raise ValueError('sensitivity packed inventory changed during binding')
        result['binding_id']=identity(result)
        return result


def bind_mapped(proof,*,inventory,guard=lambda:None):
    """Bind the dated consumer to explicit captured roots, without collection."""
    from .state_archive_mapped_inventory import MappedCaptureInventory
    if type(inventory) is not MappedCaptureInventory:
        raise ValueError('validated explicit mapped sensitivity inventory required')
    revalidate(proof,guard=guard)
    if proof.get('consumer_inventory_complete') is not True:
        raise ValueError('complete provided sensitivity consumer census required')
    summary=inventory.summary()
    if proof['shared_store']!=inventory._original_store:
        raise ValueError('same original sensitivity shared store required')
    found=inventory.lookup(sorted(proof['shared_files']),guard=guard)
    if set(found)!=set(proof['shared_files']):
        raise ValueError('sensitivity original missing from mapped capture')
    resolved=[]
    for name,item in sorted(found.items()):
        guard();record=proof['shared_files'][name];row=item['retained_row']
        if (any(row[k]!=record[k] for k in ('bytes','bytes_sha256')) or
                item['original_signature']!=record['signature']):
            raise ValueError('sensitivity mapped original bytes differ')
        resolved.append(dict(path=name,node=row['id'],copied_root=item['root'],
            original_signature=item['original_signature']))
    guard()
    # No user callbacks after this boundary: close both independent stores and
    # every selected private copy after the final potentially mutating guard.
    revalidate(proof)
    if inventory.summary()!=summary:
        raise ValueError('same mapped sensitivity inventory required')
    for name,item in found.items():
        if signature(Path(inventory.manifest['roots'][item['root']])/name)!=item['retained_row']['signature']:
            raise ValueError('sensitivity mapped private copy changed')
    result=dict(schema='earthship-mapped-sensitivity-consumer-roots/v1',
        proof_id=proof['proof_id'],inventory_id=summary['inventory_id'],
        archive_anchored_at=inventory.manifest['anchored_at'],resolved=resolved,
        roots=dict(cross_store_dependency=sorted({row['node'] for row in resolved})),
        consumer_inventory_complete=True,
        captured_inventory_internal_paths_closed=summary['internal_paths_closed'],
        declared_runtime_frontier_resolved=False,current_owner_selection_qualified=False,
        global_consumer_roots_qualified=False,collection_authorized=False,
        execution_authorized=False,automatic_actuation=False)
    result['binding_id']=identity(result)
    if len(canonical(result))>MAX_FILE:raise ValueError('bounded mapped sensitivity binding required')
    return result
