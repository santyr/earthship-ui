"""Literal retained multiday candidate roots; no inference or collection."""
from pathlib import Path
from .codec import canonical,loads,identity
from .multiday_receipt import validate_retention,MAX_BYTES
from .state_archive_runtime import RuntimeFiles,_json,_pinned_bytes
from .state_retention import plan_retention
from household_observation import _directory

SCHEMA='earthship-multiday-candidate-root-binding/v1'


def bind_multiday_candidates(*,owner_store,markers,guard=lambda:None):
    """Bind 1–16 explicitly pinned originals, not an inferred namespace census."""
    owner=Path(owner_store)
    if not owner.is_absolute() or owner.resolve()!=owner:raise ValueError('resolved original multiday owner required')
    for path in (owner,owner/'forecasts',owner/'packages'):_directory(path)
    if not isinstance(markers,(list,tuple)) or not 1<=len(markers)<=16:raise ValueError('one to sixteen original candidate markers required')
    files=RuntimeFiles(guard);roots=[];resolved={};declared=[]
    for reference in markers:
        if not isinstance(reference,dict) or set(reference)!={'path','bytes_sha256'}:raise ValueError('closed pinned multiday marker required')
        path=Path(reference['path'])
        if path.parent!=owner/'forecasts' or path.resolve()!=path or str(path) in resolved:raise ValueError('unique original owner candidate marker required')
        marker_node=files.add(path,reference['bytes_sha256'],role='original_multiday_candidate_availability',maximum=32768,private=True)
        marker=_json(files,path)
        if marker.get('schema')=='earthship-retained-multiday-candidate/v2':expected=marker['receipt_id']+'.multiday-retention-v2.json'
        else:expected=reference['bytes_sha256']+'.multiday-retention-v1.json'
        if path.name!=expected:raise ValueError('original multiday marker filename differs')
        receipt_path=Path(marker['receipt_path']);source_path=Path(marker['runtime_source_path'])
        for child in (receipt_path,source_path):
            if child.resolve()!=child:raise ValueError('literal multiday original paths required')
        receipt_node=files.add(receipt_path,marker['receipt_bytes_sha256'],role='original_multiday_candidate_receipt',maximum=MAX_BYTES,private=True)
        source_node=files.add(source_path,marker['runtime_source_bytes_sha256'],role='original_multiday_numerical_sources',maximum=16*1024**2,private=True)
        receipt=_json(files,receipt_path);package=_pinned_bytes(files,source_path)
        validate_retention(marker,receipt=receipt,package=package,store=owner)
        marker_node['dependencies']=sorted({receipt_node['id'],source_node['id']})
        receipt_node['dependencies']=[source_node['id']]
        roots.append(marker_node['id']);declared.append(reference)
        resolved[str(path)]=dict(candidate_id=marker['candidate_id'],receipt_id=marker['receipt_id'],retention_id=marker['retention_id'],
            available_at=marker['available_at'],available_while_fresh=marker['available_while_fresh'],state_id=receipt['candidate']['state_id'],bundle_id=receipt['candidate']['bundle_id'])
    files.verify()
    result=dict(schema=SCHEMA,owner_store=str(owner),markers=declared,objects=list(files.rows.values()),roots={'pending_outcome':roots},resolved=resolved,
        total_bytes=files.total,original_bytes_verified=True,numerical_replay_executed=False,namespace_inventory_complete=False,
        original_parent_archive_inventory_qualified=False,live_consumer_inventory_qualified=False,lifecycle_qualified=False,execution_authorized=False,automatic_actuation=False)
    result['binding_id']=identity(result)
    if len(canonical(result))>16*1024**2:raise ValueError('bounded multiday binding required')
    return loads(canonical(result))


def protected_multiday_plan(binding,*,now,guard=lambda:None):
    if (not isinstance(binding,dict) or len(canonical(binding))>16*1024**2 or binding.get('schema')!=SCHEMA
            or binding.get('binding_id')!=identity({k:v for k,v in binding.items() if k!='binding_id'})):
        raise ValueError('original multiday root binding required')
    repeated=bind_multiday_candidates(owner_store=binding['owner_store'],markers=binding['markers'],guard=guard)
    if canonical(repeated)!=canonical(binding):raise ValueError('original multiday root binding differs')
    rows=[dict(id=n['id'],bytes=n['bytes'],dependencies=n['dependencies'],retain_until=None) for n in repeated['objects']]
    result=plan_retention(rows,roots=repeated['roots'],now=now)
    result.update(binding_id=binding['binding_id'],execution_authorized=False,live_consumer_inventory_qualified=False,lifecycle_qualified=False)
    result.pop('plan_id');result['plan_id']=identity(result);return result


def bind_multiday_score(*,owner_store,report_path,report_sha256,guard=lambda:None):
    """Bind one frozen report, original candidate and original scoring sources."""
    return _bind_multiday_score(owner_store=owner_store,report_path=report_path,report_sha256=report_sha256,
        guard=guard,bind_candidates=bind_multiday_candidates)


def _bind_multiday_score(*,owner_store,report_path,report_sha256,guard,bind_candidates,verified_sources=None):
    from hashlib import sha256
    from io import BytesIO
    import gzip
    from household_observation import _private_file
    owner=Path(owner_store);path=Path(report_path)
    if path.parent!=owner/'outcomes' or path.name!=report_sha256+'.multiday-outcomes-v1.json.gz' or path.resolve()!=path:
        raise ValueError('literal original candidate outcome required')
    files=RuntimeFiles(guard);node=files.add(path,report_sha256,role='original_multiday_outcome',maximum=8*1024**2+327680,private=True)
    raw=_private_file(path,8*1024**2+327680)[0]
    with gzip.GzipFile(fileobj=BytesIO(raw)) as stream:expanded=stream.read(8*1024**2+262145)
    if len(expanded)>8*1024**2+262144:raise ValueError('bounded original candidate score required')
    report=loads(expanded);score=report['score'];inputs=report['inputs']
    if (report.get('schema')!='earthship-retained-multiday-outcomes/v1'
            or report.get('report_id')!=identity({k:v for k,v in report.items() if k!='report_id'})
            or score.get('score_id')!=identity({k:v for k,v in score.items() if k!='score_id'})
            or inputs['owner_store']!=str(owner) or report.get('promotion_allowed') is not False or report.get('automatic_actuation') is not False):
        raise ValueError('original retained candidate score binding required')
    candidate=bind_candidates(owner_store=owner,markers=[dict(path=inputs['marker_path'],bytes_sha256=inputs['marker_sha256'])],guard=guard)
    original=candidate['resolved'][inputs['marker_path']]
    if (report['retention_id']!=original['retention_id'] or score['inputs']['candidate_id']!=original['candidate_id']
            or score['inputs']['state_id']!=original['state_id'] or score['inputs']['availability']['source_ref']!=inputs['marker_sha256']):
        raise ValueError('original candidate score parent differs')
    manifest=report['dispatch_runtime_manifest'];source_path=owner/'packages'/(identity(manifest)+'.multiday-outcome-source-v1.json')
    source_raw=_private_file(source_path,16*1024**2)[0]
    source_pin=sha256(source_raw).hexdigest()
    # Always reopen the original. Only skip parsing and validating identical
    # source text against an identical manifest within this schedule walk.
    key=(source_pin,identity(manifest))
    if verified_sources is None or key not in verified_sources:
        _verify_score_source(source_raw,manifest)
        if verified_sources is not None and len(verified_sources)<128:
            verified_sources.add(key)
    source=files.add(source_path,source_pin,role='original_multiday_outcome_sources',maximum=16*1024**2,private=True)
    node['dependencies']=sorted({source['id'],*candidate['roots']['pending_outcome']});files.verify()
    objects=[*candidate['objects'],*files.rows.values()]
    result=dict(schema='earthship-multiday-outcome-root-binding/v1',owner_store=str(owner),report_path=str(path),report_sha256=report_sha256,
        report_id=report['report_id'],objects=objects,roots={'score':[node['id']]},total_bytes=sum(row['bytes'] for row in objects),
        numerical_replay_executed=False,namespace_inventory_complete=False,lifecycle_qualified=False,execution_authorized=False,automatic_actuation=False)
    result['binding_id']=identity(result);return loads(canonical(result))


def _verify_score_source(source_raw,manifest):
    from hashlib import sha256
    package=loads(source_raw)
    if (set(package)!={'schema','runtime_manifest','sources'} or package['schema'] not in ('earthship-multiday-outcome-runtime/v1','earthship-multiday-outcome-runtime/v2')
            or canonical(package)!=source_raw or package['runtime_manifest']!=manifest or len(package['sources'])>1000
            or not {name for name in manifest if not name.startswith('runtime/')}<=set(package['sources'])):
        raise ValueError('original candidate scoring source package differs')
    for name,text in package['sources'].items():
        if not isinstance(text,str) or len(text.encode())>1048576 or Path(name).is_absolute() or '..' in Path(name).parts:raise ValueError('bounded literal scoring sources required')
        if name in manifest and sha256(text.encode()).hexdigest()!=manifest[name]:raise ValueError('original scoring source bytes differ')
    pins={name:sha256(text.encode()).hexdigest() for name,text in package['sources'].items()}
    if package['schema']=='earthship-multiday-outcome-runtime/v2':
        if identity(pins)!=manifest.get('runtime/execution-source-bundle'):raise ValueError('complete score execution source differs')
    elif set(pins)!={name for name in manifest if not name.startswith('runtime/')} or len(pins)>128:raise ValueError('original v1 score source closure differs')


def protected_multiday_score_plan(binding,*,now,guard=lambda:None):
    if binding.get('binding_id')!=identity({k:v for k,v in binding.items() if k!='binding_id'}):raise ValueError('original candidate score root proof required')
    repeated=bind_multiday_score(owner_store=binding['owner_store'],report_path=binding['report_path'],report_sha256=binding['report_sha256'],guard=guard)
    if canonical(repeated)!=canonical(binding):raise ValueError('original candidate score root proof differs')
    rows=[dict(id=n['id'],bytes=n['bytes'],dependencies=n['dependencies'],retain_until=None) for n in binding['objects']]
    result=plan_retention(rows,roots=binding['roots'],now=now);result.update(binding_id=binding['binding_id'],execution_authorized=False)
    result.pop('plan_id');result['plan_id']=identity(result);return result
