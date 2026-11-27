"""Complete dated thermal custody; calculation evidence is not delivery."""
from pathlib import Path
from .codec import canonical,identity,loads
from .state_fields import clock
from .state_archive_catalog import snapshot_catalog,MAX_FILE,signature
from .state_original_parent_custody import OriginalParentCustody
from .state_original_parent_results import assemble_parent_custody,_worker,_payload
from .state_archive_scan import _snapshot

SCHEMA='earthship-complete-thermal-custody-assessment/v1'
PROOF='earthship-thermal-result-parent-custody/v1'
PROOF_FIELDS=set('schema binding_id catalog_id snapshot_id object_id original_bytes_sha256 payload_schema payload_bytes_sha256 '
    'thermal_id capture_sha256 issued_at computed_at original_input_captured_at input_capsule_sha256 parent_object_ids '
    'original_read_paths original_hash_mode original_clock_qualified original_signatures_substituted numerical_inference_executed '
    'retention_receipt_synthesized original_result_available_at original_result_availability_qualified publication_or_delivery_qualified '
    'complete_thermal_coverage_qualified lifecycle_assigned production_modified collection_authorized automatic_actuation proof_id'.split())


def assemble_thermal_custody(catalog,*,index,batches,worker_manifest_path,worker_manifest_sha256,now,guard=lambda:None):
    clock(now);catalog=snapshot_catalog(catalog)
    raw=canonical(index)
    if len(raw)>MAX_FILE:raise ValueError('bounded preparation index required')
    index=loads(raw);manifest_path=Path(worker_manifest_path)
    if not manifest_path.is_absolute() or manifest_path.resolve()!=manifest_path:
        raise ValueError('literal preparation worker manifest required')
    manifest_signature=signature(manifest_path)
    preparation=assemble_parent_custody(catalog,index=index,batches=batches,
        worker_manifest_path=worker_manifest_path,worker_manifest_sha256=worker_manifest_sha256,
        now=now,guard=guard,original_hash_mode='rwf_dontcache/v1')
    binding=preparation['verifier_binding']
    context=OriginalParentCustody(catalog,snapshot_path=binding['snapshot_path'],snapshot_sha256=binding['snapshot_sha256'],guard=guard)
    if context.binding!=binding:raise ValueError('unchanged complete preparation verifier binding required')
    targets=preparation['thermal_result_ids_without_preparation_proof']
    proofs=[];rows=[dict(row,independent_proof_id=None) for row in preparation['thermal_results']]
    parents={context.ids[pin] for pin in preparation['parent_object_ids']}
    for pin in targets:
        guard();proof=_snapshot(context.validate_thermal_result(pin),PROOF,'proof_id',PROOF_FIELDS)
        names=context._closure(pin);parents.update(names)
        name=context.ids[pin];value=_payload(context,name)
        data=loads(context._blob_payload('weather-blobs/'+value['input_capsule_sha256']+'.json',names))
        expected=dict(original_bytes_sha256=context.rows[name]['bytes_sha256'],payload_schema=value['schema'],
            payload_bytes_sha256=Path(name).stem,thermal_id=value['thermal_id'],capture_sha256=value['capture_sha256'],
            issued_at=value['issued_at'],computed_at=value['computed_at'],original_input_captured_at=data['captured_at'],
            input_capsule_sha256=value['input_capsule_sha256'])
        if (proof['object_id']!=pin or proof['binding_id']!=binding['binding_id'] or
                proof['catalog_id']!=preparation['catalog_id'] or proof['snapshot_id']!=preparation['snapshot_id'] or
                proof['proof_id']!=identity({k:v for k,v in proof.items() if k!='proof_id'}) or
                proof['original_clock_qualified'] is not True or proof['original_result_available_at'] is not None or
                proof['original_hash_mode']!='rwf_dontcache/v1' or any(proof[key]!=val for key,val in expected.items()) or
                proof['parent_object_ids']!=sorted(context.rows[name]['id'] for name in names) or
                not isinstance(proof['original_read_paths'],list) or proof['original_read_paths']!=sorted(set(proof['original_read_paths'])) or
                not set(proof['original_read_paths'])<=names or
                any(proof[key] is not False for key in ('original_result_availability_qualified','original_signatures_substituted',
                    'numerical_inference_executed','retention_receipt_synthesized','publication_or_delivery_qualified',
                    'complete_thermal_coverage_qualified','lifecycle_assigned','production_modified','collection_authorized','automatic_actuation'))):
            raise ValueError('same original independent thermal custody proof required')
        rows.append({**{key:proof[key] for key in ('object_id','original_bytes_sha256','payload_schema','payload_bytes_sha256','thermal_id','computed_at')},
            'preparation_ids':[],'independent_proof_id':proof['proof_id']})
        proofs.append(proof)
    ids=[row['object_id'] for row in rows]
    if len(ids)!=len(set(ids)) or len(ids)!=preparation['thermal_result_count']:
        raise ValueError('complete unique retained thermal result coverage required')
    # Recheck the whole combined parent set, not just newly restored records.
    context._check_bytes(parents,original_hash_mode='rwf_dontcache/v1');context._verify()
    _worker(index,manifest_path,worker_manifest_sha256,guard)
    context._terminal(parents)
    if signature(manifest_path)!=manifest_signature:raise ValueError('preparation worker manifest changed during assembly')
    result=dict(schema=SCHEMA,assessed_at=now,catalog_id=preparation['catalog_id'],snapshot_id=preparation['snapshot_id'],
        verifier_binding=binding,preparation_assessment=preparation,preparation_assessment_id=preparation['assessment_id'],
        thermal_result_count=len(rows),preparation_linked_thermal_results=len(preparation['thermal_results']),
        independent_thermal_results=len(proofs),thermal_results=sorted(rows,key=lambda row:row['object_id']),
        independent_result_proofs=proofs,thermal_result_ids_without_preparation_proof=list(targets),
        parent_object_ids=sorted(context.rows[name]['id'] for name in parents),
        complete_preparation_coverage_qualified=True,complete_thermal_custody_qualified=True,original_bytes_rechecked=True,
        original_hash_mode='rwf_dontcache/v1',original_signatures_substituted=False,numerical_inference_executed=False,
        result_availability_inferred=False,publication_or_delivery_qualified=False,complete_live_ownership_qualified=False,
        operational_policy_selected=False,lifecycle_assigned=False,production_modified=False,collection_authorized=False,automatic_actuation=False)
    result['assessment_id']=identity(result)
    if len(canonical(result))>MAX_FILE:raise ValueError('bounded complete thermal custody assessment required')
    return result


ASSESSMENT_FIELDS=set('schema assessed_at catalog_id snapshot_id verifier_binding preparation_assessment preparation_assessment_id '
    'thermal_result_count preparation_linked_thermal_results independent_thermal_results thermal_results independent_result_proofs '
    'thermal_result_ids_without_preparation_proof parent_object_ids complete_preparation_coverage_qualified complete_thermal_custody_qualified '
    'original_bytes_rechecked original_hash_mode original_signatures_substituted numerical_inference_executed result_availability_inferred '
    'publication_or_delivery_qualified complete_live_ownership_qualified operational_policy_selected lifecycle_assigned production_modified '
    'collection_authorized automatic_actuation assessment_id'.split())


def replay_thermal_custody(catalog,*,assessment_path,assessment_sha256,index,batches,
        worker_manifest_path,worker_manifest_sha256,guard=lambda:None):
    """Reproduce a pinned private assessment with its original runtime and time.

    Run from the retained verifier namespace. A newer source binding cannot
    silently replace it. Return the unchanged original assessment, never a new
    availability time, retention decision or numerical forecast.
    """
    from hashlib import sha256
    from .state_fields import DIGEST
    from .state_storage import read_private_file
    path=Path(assessment_path)
    if (not path.is_absolute() or path.resolve()!=path or not isinstance(assessment_sha256,str) or
            DIGEST.fullmatch(assessment_sha256) is None):
        raise ValueError('literal pinned original thermal assessment required')
    before=signature(path);raw=read_private_file(path,MAX_FILE)[0]
    if signature(path)!=before or sha256(raw).hexdigest()!=assessment_sha256:
        raise ValueError('same original thermal assessment bytes required')
    recorded=_snapshot(loads(raw),SCHEMA,'assessment_id',ASSESSMENT_FIELDS)
    if canonical(recorded)!=raw:raise ValueError('canonical original thermal assessment required')
    fresh=assemble_thermal_custody(catalog,index=index,batches=batches,worker_manifest_path=worker_manifest_path,
        worker_manifest_sha256=worker_manifest_sha256,now=recorded['assessed_at'],guard=guard)
    if fresh!=recorded:raise ValueError('exact original thermal assessment replay required')
    if signature(path)!=before:raise ValueError('original thermal assessment changed during replay')
    return fresh
