"""Original generation-clock minimum proposals after complete dated custody.

Unknown availability remains unknown. These metadata assignments do not select
retention policy, establish delivery/live ownership or authorize collection.
"""
from pathlib import Path
from datetime import timedelta
from .codec import canonical,loads,identity
from .state_fields import clock
from .state_archive_catalog import MAX_FILE,signature
from .state_archive_snapshot import _read_copy
from .state_original_parent_custody import OriginalParentCustody
from .state_original_parent_results import _worker
from .state_thermal_custody_results import assemble_thermal_custody
from .state_blob_lifecycle import DERIVED_ANCHORS,payload_assignment
from .state_archive_lifecycle import SCHEMA_V3,snapshot_policy,group_rules,_original_assignment,_assessment

SCHEMA='earthship-household-archive-lifecycle-assessment/v2'
REQUEST_FIELDS={'index','batches','worker_manifest_path','worker_manifest_sha256'}


def _request(value):
    if not isinstance(value,dict) or set(value)!=REQUEST_FIELDS:
        raise ValueError('complete original derived custody request required')
    value=dict(value);value['worker_manifest_path']=str(value['worker_manifest_path'])
    raw=canonical(value)
    if len(raw)>MAX_FILE:raise ValueError('bounded complete derived custody request required')
    result=loads(raw);path=Path(result['worker_manifest_path'])
    if not path.is_absolute() or path.resolve()!=path:
        raise ValueError('literal original worker manifest required')
    return result


def _prepare_assessment(catalog,*,policy,now,derived_custody,guard):
    """Return an assessment and its reusable closing check for the outer plan."""
    policy=snapshot_policy(policy,now=now)
    if policy['schema']!=SCHEMA_V3:raise ValueError('explicit v3 generation-clock lifecycle policy required')
    request=_request(derived_custody);manifest=Path(request['worker_manifest_path']);before=signature(manifest)
    custody=assemble_thermal_custody(catalog,**request,now=now,guard=guard)
    binding=custody['verifier_binding']
    context=OriginalParentCustody(catalog,snapshot_path=binding['snapshot_path'],snapshot_sha256=binding['snapshot_sha256'],guard=guard)
    if context.binding!=binding:raise ValueError('unchanged complete derived custody verifier required')
    targets={row['object_id']:row for row in request['index']['targets']}
    derived={row['object_id']:{**row,'payload_schema':targets[row['object_id']]['payload_schema'],
        'original_bytes_sha256':targets[row['object_id']]['bytes_sha256']} for row in custody['preparation_assessment']['preparations']}
    derived.update({row['object_id']:row for row in custody['thermal_results']})
    rules=group_rules(policy);assignments=[];derived_count=0
    parents={context.ids[pin] for pin in custody['parent_object_ids']};opened=set()
    from . import weather_originals as storage
    for name,row in context.rows.items():
        guard();candidates=rules.get((Path(name).parent.as_posix(),row['schema']))
        if candidates is None:continue
        names=context._closure(row['id']);parents.update(names)
        if 'payload_schema' in candidates[0]:
            payload=context._blob_payload(name,names)
            try:value=loads(payload)
            except ValueError:continue
            schema=value.get('schema');rule=next((r for r in candidates if r['payload_schema']==schema),None)
            if rule is None:continue
            if schema in DERIVED_ANCHORS:
                proof=derived.get(row['id']);anchor=DERIVED_ANCHORS[schema]
                if (proof is None or proof['payload_schema']!=schema or proof['original_bytes_sha256']!=row['bytes_sha256'] or
                        proof['payload_bytes_sha256']!=Path(name).stem or canonical(value)!=payload or
                        proof[anchor]!=value[anchor]):
                    raise ValueError('exact qualified original derived clock and bytes required')
                try:until=(clock(value[anchor])+timedelta(seconds=rule['minimum_retention_seconds'])).isoformat()
                except OverflowError:raise ValueError('representable original derived retention minimum required') from None
                assignment=dict(object_id=row['id'],original_bytes_sha256=row['bytes_sha256'],rule_id=identity(rule),
                    payload_schema=schema,payload_bytes_sha256=Path(name).stem,anchor_field='payload.'+anchor,
                    anchor_at=value[anchor],retain_until=until)
                derived_count+=1
            else:assignment=payload_assignment(row,candidates,payload,validate=True)
        else:
            def checked(path):
                guard()
                if not path.is_absolute() or path.resolve()!=path or not path.is_relative_to(context.live):
                    raise ValueError('literal original lifecycle parent read required')
                relative=path.relative_to(context.live).as_posix()
                if relative not in names or signature(path)!=context.originals[relative]['signature']:
                    raise ValueError('unchanged declared original lifecycle parent required')
                opened.add(relative)
            with storage.original_read_guard(checked),storage.retained_input_reads():
                assignment=_original_assignment(catalog,row,candidates[0],read=_read_copy,validation_store=context.live)
        if assignment is not None:assignments.append(assignment)
    context._check_bytes(parents,original_hash_mode='rwf_dontcache/v1')
    result=_assessment(catalog,policy,now,assignments)
    result.update(schema=SCHEMA,derived_custody_assessment_id=custody['assessment_id'],verifier_binding=binding,
        preparation_count=custody['preparation_assessment']['preparation_count'],thermal_result_count=custody['thermal_result_count'],
        derived_clock_assignments=derived_count,derived_clock_basis='original_generation_not_availability',
        original_hash_mode='rwf_dontcache/v1',original_read_paths=sorted(opened),
        original_bytes_rechecked=True,parent_object_ids=sorted(context.rows[name]['id'] for name in parents),
        result_availability_inferred=False,publication_or_delivery_qualified=False,complete_live_ownership_qualified=False,
        numerical_inference_executed=False,original_signatures_substituted=False)
    result.pop('assessment_id');result['assessment_id']=identity(result)
    if len(canonical(result))>MAX_FILE:raise ValueError('bounded original derived lifecycle assessment required')
    def close():
        context._verify();_worker(request['index'],manifest,request['worker_manifest_sha256'],guard)
        context._terminal(parents)
        if signature(manifest)!=before:raise ValueError('original lifecycle worker manifest changed during assessment')
    close()
    return result,close
