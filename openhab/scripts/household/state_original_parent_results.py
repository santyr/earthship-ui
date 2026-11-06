"""Complete dated preparation-worker results, with original identity rebinding.

Worker and verifier namespaces remain distinct. No proof grants a lifetime,
complete live ownership, numerical/physical skill or collection authority.
"""
from pathlib import Path
from hashlib import sha256
from math import isfinite
import re
from .codec import canonical,loads,identity
from .state_fields import DIGEST,clock
from .state_storage import read_private_file
from .state_archive_catalog import signature,MAX_FILE,MAX_CATALOG_OBJECTS
from .state_archive_scan import _sources,_snapshot
from .state_archive_snapshot import _read_copy
from .state_original_parent_custody import OriginalParentCustody,SCHEMA as PROOF,SCHEMAS
from .weather_blob_storage import _unpack

INDEX='earthship-preparation-parent-custody-index/v1'
BATCH='earthship-preparation-parent-custody-batch/v1'
ASSESSMENT='earthship-complete-preparation-custody-assessment/v1'
INDEX_FIELDS=set('schema binding inventory_id source_manifest_sha256 targets collection_authorized production_modified index_id'.split())
BATCH_FIELDS=set('schema at status index_id start stop proofs initialization_seconds record_seconds elapsed_seconds script_sha256 source_revision source_count all_source_hashes_rechecked rusage_maxrss_kib production_modified collection_authorized resources batch_id'.split())
PROOF_FIELDS=set('schema binding_id catalog_id snapshot_id object_id original_bytes_sha256 payload_schema payload_bytes_sha256 preparation_id original_input_captured_at prepared_at bundle_id parent_object_ids original_read_paths thermal_result original_clock_qualified original_signatures_substituted numerical_inference_executed complete_derived_coverage_qualified lifecycle_assigned production_modified collection_authorized automatic_actuation proof_id'.split())
THERMAL={f'earthship-thermal-result-original/v{v}' for v in (1,2)}


def _pin(value):return isinstance(value,str) and DIGEST.fullmatch(value) is not None


def _payload(context,name):
    row=context.rows[name];path=context.copied/name
    if signature(path)!=row['signature']:raise ValueError('copied original changed before result rebinding')
    raw=_read_copy(path);outer=loads(raw)
    if (signature(path)!=row['signature'] or sha256(raw).hexdigest()!=row['bytes_sha256'] or canonical(outer)!=raw or
            set(outer)!=set('schema bytes_sha256 uncompressed_bytes gzip_base64'.split()) or
            outer['schema']!='earthship-weather-original-blob/v1'):
        raise ValueError('same canonical result blob required')
    payload=_unpack(outer['gzip_base64']);pin=sha256(payload).hexdigest()
    if type(outer['uncompressed_bytes']) is not int or len(payload)!=outer['uncompressed_bytes'] or pin!=outer['bytes_sha256'] or pin!=Path(name).stem:
        raise ValueError('same original result payload bytes required')
    try:value=loads(payload)
    except ValueError:return None
    if isinstance(value.get('schema'),str) and value['schema'] in SCHEMAS|THERMAL and canonical(value)!=payload:
        raise ValueError('canonical original derived result required')
    return value


def _bundle_id(value,inputs):
    # Rebind the existing wire composition, without repeating heavy original
    # thermal/query validation or running a numerical forecast in the verifier.
    from .energy_source_snapshot import bind_independent_energy_snapshot
    from .energy_configuration import PreparedEnergyConfiguration
    from .state_cycle import bundle_from_independent_energy
    from .forecast_originals import STATUS,original_pin
    from .forecast_contracts import seal_bundle
    source=inputs['handoff']['sources']
    private=bind_independent_energy_snapshot(source_receipt=source['power_receipt'],
        energy_configuration=PreparedEnergyConfiguration(canonical(source['energy_configuration'])),issue=source['issue'],
        created_at=value['energy_snapshot']['created_at'],code_revision=inputs['input_snapshot']['code_revision'])
    if private.to_dict()!=value['energy_snapshot']:raise ValueError('original energy interpretation differs during result rebinding')
    bundle=bundle_from_independent_energy(snapshot=inputs['input_snapshot'],energy_snapshot=private,energy=value['energy'],
        available_at=value['prepared_at'],weather_view=value['weather'],thermal=value.get('thermal'),thermal_status=value.get('thermal_status'),
        extended_pv=value.get('extended_pv'),extended_pv_status=value.get('extended_pv_status'),projection_contract=value.get('projection_contract'))
    bundle.pop('bundle_id');bundle['selection_id']=original_pin(value);bundle['component_status'][STATUS]=dict(available=True,reason=None)
    return seal_bundle(bundle)['bundle_id']


def _worker(index,path,pin,guard):
    path=Path(path)
    if not path.is_absolute() or path.resolve()!=path or not _pin(pin) or pin!=index['source_manifest_sha256']:
        raise ValueError('explicit pinned literal worker manifest required')
    before=signature(path);raw=read_private_file(path,MAX_FILE)[0];manifest=loads(raw)
    if (signature(path)!=before or sha256(raw).hexdigest()!=pin or set(manifest)!=set('source_count source_revision sources'.split()) or
            type(manifest['source_count']) is not int or not 1<=manifest['source_count']<=1024 or
            not isinstance(manifest['source_revision'],str) or not re.fullmatch('[0-9a-f]{40}',manifest['source_revision'])):
        raise ValueError('same closed worker source manifest required')
    root=Path(index['binding']['validator_root']);sources=_sources(guard,root=root)
    actual={'openhab/scripts/'+name:row['bytes_sha256'] for name,row in sources.items()}
    package=manifest['sources']
    if (not isinstance(package,dict) or manifest['source_count']!=len(package) or
            any(package.get(name)!=pin for name,pin in actual.items()) or
            identity(sources)!=index['binding']['validator_sources_id']):
        raise ValueError('unchanged complete worker validation sources required')
    # A closed delivery package also retains policies, Java helpers and fixture
    # inputs outside the runtime Python namespace. Verify all package bytes;
    # its count is intentionally distinct from the namespace signature map.
    base=root.parent.parent;checked={}
    for name,pin in sorted(package.items()):
        guard();relative=Path(name)
        if (not isinstance(name,str) or relative.is_absolute() or '..' in relative.parts or relative.as_posix()!=name or not _pin(pin)):
            raise ValueError('literal byte-bound worker package source required')
        path=base/relative
        if path.resolve()!=path:raise ValueError('literal worker package file required')
        before_file=signature(path);raw=path.read_bytes()
        if len(raw)>MAX_FILE or len(raw)!=before_file[5] or signature(path)!=before_file or sha256(raw).hexdigest()!=pin:
            raise ValueError('unchanged complete worker package bytes required')
        checked[path]=before_file
    for name,row in sources.items():
        if signature(root/name)!=row['signature']:raise ValueError('worker source changed at closing boundary')
    for path,before_file in checked.items():
        if signature(path)!=before_file:raise ValueError('worker package changed at closing boundary')
    return manifest,before


def assemble_parent_custody(catalog,*,index,batches,worker_manifest_path,worker_manifest_sha256,now,guard=lambda:None,original_hash_mode='buffered/v1'):
    if original_hash_mode not in ('buffered/v1','rwf_dontcache/v1'):
        raise ValueError('explicit supported original hash mode required')
    at=clock(now);index=_snapshot(index,INDEX,'index_id',INDEX_FIELDS)
    raw=canonical(dict(batches=batches))
    if len(raw)>MAX_FILE:raise ValueError('bounded complete original custody batches required')
    batches=loads(raw)['batches'];targets=index['targets']
    if (not isinstance(targets,list) or len(targets)>MAX_CATALOG_OBJECTS or not isinstance(batches,list) or len(batches)>MAX_CATALOG_OBJECTS or
            index['collection_authorized'] is not False or index['production_modified'] is not False or not _pin(index['inventory_id'])):
        raise ValueError('closed non-authoritative preparation index required')
    fields=set('object_id path bytes_sha256 payload_schema'.split())
    if any(not isinstance(r,dict) or set(r)!=fields or not _pin(r['object_id']) or not _pin(r['bytes_sha256']) or
            not isinstance(r['payload_schema'],str) or r['payload_schema'] not in SCHEMAS for r in targets):
        raise ValueError('registered byte-bound preparation targets required')
    ids=[r['object_id'] for r in targets]
    if ids!=sorted(set(ids)):raise ValueError('complete unique ordered preparation targets required')
    binding=index['binding'];manifest,manifest_signature=_worker(index,worker_manifest_path,worker_manifest_sha256,guard)
    context=OriginalParentCustody(catalog,snapshot_path=binding['snapshot_path'],snapshot_sha256=binding['snapshot_sha256'],guard=guard)
    excluded={'binding_id','validator_root','validator_sources_id'}
    if (binding.get('binding_id')!=identity({k:v for k,v in binding.items() if k!='binding_id'}) or
            {k:v for k,v in binding.items() if k not in excluded}!={k:v for k,v in context.binding.items() if k not in excluded}):
        raise ValueError('same original/copy custody with explicit separate verifier provenance required')
    checked=[]
    for supplied in batches:
        guard();batch=_snapshot(supplied,BATCH,'batch_id',BATCH_FIELDS)
        if (batch['status']!='success' or batch['index_id']!=index['index_id'] or type(batch['start']) is not int or type(batch['stop']) is not int or
                not 0<=batch['start']<batch['stop']<=len(ids) or batch['stop']-batch['start']>4 or not isinstance(batch['proofs'],list) or
                len(batch['proofs'])!=batch['stop']-batch['start'] or batch['all_source_hashes_rechecked'] is not True or
                batch['source_revision']!=manifest['source_revision'] or batch['source_count']!=manifest['source_count'] or
                batch['production_modified'] is not False or batch['collection_authorized'] is not False or clock(batch['at'])>at or
                not _pin(batch['script_sha256']) or type(batch['elapsed_seconds']) not in (int,float) or not isfinite(batch['elapsed_seconds']) or
                not 0<=batch['elapsed_seconds']<=150):raise ValueError('successful same-worker bounded custody batch required')
        resources=batch['resources']
        try:
            events={key:dict(line.split() for line in resources[key].splitlines()) for key in ('memory.events','pids.events')}
            valid=(set(resources)==set('memory.peak memory.max memory.events pids.events'.split()) and
                {'low','high','max','oom','oom_kill','oom_group_kill'}<=set(events['memory.events']) and set(events['pids.events'])=={'max'} and
                0<int(resources['memory.peak'])<int(resources['memory.max']) and all(int(n)==0 for rows in events.values() for n in rows.values()))
        except (KeyError,ValueError,TypeError,IndexError):valid=False
        if not valid:raise ValueError('resource-qualified original custody batch required')
        checked.append(batch)
    position=0;proofs=[]
    for batch in sorted(checked,key=lambda r:r['start']):
        if batch['start']!=position:raise ValueError('complete nonoverlapping custody batch coverage required')
        for ordinal,supplied in enumerate(batch['proofs'],batch['start']):
            proof=_snapshot(supplied,PROOF,'proof_id',PROOF_FIELDS)
            if (proof['object_id']!=ids[ordinal] or proof['binding_id']!=binding['binding_id'] or
                    proof['catalog_id']!=binding['catalog_id'] or proof['snapshot_id']!=binding['snapshot_id'] or
                    proof['original_clock_qualified'] is not True or any(proof[k] is not False for k in (
                        'original_signatures_substituted','numerical_inference_executed','complete_derived_coverage_qualified',
                        'lifecycle_assigned','production_modified','collection_authorized','automatic_actuation'))):
                raise ValueError('exact original same-binding preparation proof required')
            proofs.append(proof)
        position=batch['stop']
    if position!=len(ids):raise ValueError('complete original preparation coverage required')
    expected={};thermal={}
    for name,row in context.rows.items():
        guard()
        if Path(name).parent.as_posix()!='weather-blobs':continue
        value=_payload(context,name);schema=None if value is None else value.get('schema')
        if not isinstance(schema,str):continue
        if schema in SCHEMAS:
            inputs=_payload(context,'weather-blobs/'+value['input_retention']['blob_sha256']+'.json')
            clock(inputs['captured_at']);clock(value['prepared_at'])
            expected[row['id']]=dict(path=name,payload_schema=schema,payload_bytes_sha256=Path(name).stem,
                preparation_id=value['preparation_id'],prepared_at=value['prepared_at'],original_input_captured_at=inputs['captured_at'],
                original_bytes_sha256=row['bytes_sha256'],bundle_id=_bundle_id(value,inputs),
                thermal_pin=None if value.get('thermal') is None else (value['thermal'].get('handoff') or {}).get('blob_sha256'))
        elif schema in THERMAL:
            clock(value['computed_at']);thermal[row['id']]=dict(object_id=row['id'],original_bytes_sha256=row['bytes_sha256'],
                payload_schema=schema,payload_bytes_sha256=Path(name).stem,thermal_id=value['thermal_id'],computed_at=value['computed_at'])
        elif schema.startswith(('earthship-independent-forecast-preparation/','earthship-thermal-result-original/')):
            raise ValueError('unsupported derived schema cannot disappear from complete coverage')
    if set(expected)!=set(ids):raise ValueError('complete retained preparation payload inventory required')
    parents=set();covered={}
    for target,proof in zip(targets,proofs):
        guard();data=expected[proof['object_id']];names=context._closure(proof['object_id']);parents.update(names)
        if (target['path']!=data['path'] or target['bytes_sha256']!=data['original_bytes_sha256'] or target['payload_schema']!=data['payload_schema'] or
                any(proof[k]!=v for k,v in data.items() if k not in ('path','thermal_pin')) or
                proof['parent_object_ids']!=sorted(context.rows[n]['id'] for n in names) or
                not isinstance(proof['original_read_paths'],list) or proof['original_read_paths']!=sorted(set(proof['original_read_paths'])) or
                not set(proof['original_read_paths'])<=names or data['path'] not in proof['original_read_paths']):
            raise ValueError('exact original clock, bundle and parent closure rebinding required')
        result=proof['thermal_result']
        if data['thermal_pin'] is None:
            if result is not None:raise ValueError('no invented original thermal handoff allowed')
        else:
            name='weather-blobs/'+data['thermal_pin']+'.json';pin=context.rows[name]['id']
            if pin not in thermal or result!=thermal[pin]:raise ValueError('exact original thermal handoff rebinding required')
            covered.setdefault(pin,[]).append(proof['object_id'])
    if original_hash_mode=='buffered/v1':context._check_bytes(parents)
    else:context._check_bytes(parents,original_hash_mode=original_hash_mode)
    context._verify()
    _worker(index,worker_manifest_path,worker_manifest_sha256,guard)
    if signature(Path(worker_manifest_path))!=manifest_signature:raise ValueError('worker manifest changed at closing boundary')
    context._terminal(parents)
    result=dict(schema=ASSESSMENT,assessed_at=now,index_id=index['index_id'],catalog_id=binding['catalog_id'],snapshot_id=binding['snapshot_id'],
        worker_binding_id=binding['binding_id'],verifier_binding=context.binding,preparation_count=len(proofs),
        preparation_proof_ids=[p['proof_id'] for p in proofs],preparations=[dict(object_id=p['object_id'],
            preparation_id=p['preparation_id'],prepared_at=p['prepared_at'],payload_bytes_sha256=p['payload_bytes_sha256'],
            bundle_id=p['bundle_id'],original_input_captured_at=p['original_input_captured_at']) for p in proofs],
        thermal_result_count=len(thermal),thermal_results=[dict(thermal[pin],preparation_ids=sorted(covered[pin])) for pin in sorted(covered)],
        thermal_result_ids_without_preparation_proof=sorted(set(thermal)-set(covered)),parent_object_ids=sorted(context.rows[n]['id'] for n in parents),
        complete_preparation_coverage_qualified=True,complete_thermal_result_coverage_qualified=set(thermal)==set(covered),
        original_bytes_rechecked=True,original_signatures_substituted=False,numerical_inference_executed=False,
        complete_live_ownership_qualified=False,operational_policy_selected=False,lifecycle_assigned=False,
        production_modified=False,collection_authorized=False,automatic_actuation=False)
    if original_hash_mode!='buffered/v1':
        result.update(schema='earthship-complete-preparation-custody-assessment/v2',original_hash_mode=original_hash_mode)
    result['assessment_id']=identity(result)
    if len(canonical(result))>MAX_FILE:raise ValueError('bounded complete custody assessment required')
    return result
