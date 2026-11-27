"""Explicit original-clock retention proposals; no collection or policy selection.

Publication expiry, file age and an archive filename never establish a lifetime.
Unregistered records retain unknown lifetimes. Approval and complete live reader
coverage remain operational requirements, separate from this metadata plan.
"""
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from .codec import canonical,loads,identity
from .state_fields import clock

SCHEMA='earthship-household-archive-lifecycle-policy/v1'
SCHEMA_V2='earthship-household-archive-lifecycle-policy/v2'
SCHEMA_V3='earthship-household-archive-lifecycle-policy/v3'
ASSESSMENT='earthship-household-archive-lifecycle-assessment/v1'
MAX_POLICY_BYTES=8192
MAX_RETENTION_SECONDS=10*366*24*60*60
# Only registered original clocks can anchor a configured minimum lifetime.
ANCHORS={('objects','earthship-household-state/v1'):'published_at',
         ('state-emissions','earthship-confirmed-shared-state/v1'):'confirmed_at',
         ('weather-emissions','earthship-confirmed-shared-weather-emission/v1'):'confirmed_at',
         ('weather-emissions','earthship-confirmed-shared-weather-emission/v2'):'confirmed_at'}


def snapshot_policy(policy,*,now):
    from .state_blob_lifecycle import ANCHORS as BLOB_ANCHORS,DERIVED_ANCHORS,BLOB_SCHEMA
    at=clock(now);raw=canonical(policy)
    if len(raw)>MAX_POLICY_BYTES:raise ValueError('bounded explicit lifecycle policy required')
    value=loads(raw)
    blob_anchors={**BLOB_ANCHORS,**(DERIVED_ANCHORS if value.get('schema')==SCHEMA_V3 else {})}
    if (set(value)!=set('schema policy_id created_at rules'.split()) or value['schema'] not in (SCHEMA,SCHEMA_V2,SCHEMA_V3) or
            value['policy_id']!=identity({k:v for k,v in value.items() if k!='policy_id'}) or
            clock(value['created_at'])>at or not isinstance(value['rules'],list) or len(value['rules'])>len(ANCHORS)+(len(blob_anchors) if value['schema']!=SCHEMA else 0)):
        raise ValueError('closed original lifecycle policy required')
    seen=set()
    for rule in value['rules']:
        payload=isinstance(rule,dict) and 'payload_schema' in rule
        fields=set('bucket schema minimum_retention_seconds'.split())|({'payload_schema'} if payload and value['schema'] in (SCHEMA_V2,SCHEMA_V3) else set())
        if not isinstance(rule,dict) or set(rule)!=fields:
            raise ValueError('closed registered lifecycle rule required')
        if not isinstance(rule['bucket'],str) or not isinstance(rule['schema'],str):raise ValueError('registered lifecycle rule required')
        key=(rule['bucket'],rule['schema']);seconds=rule['minimum_retention_seconds']
        registered=(key==('weather-blobs',BLOB_SCHEMA) and isinstance(rule['payload_schema'],str) and rule['payload_schema'] in blob_anchors) if payload else key in ANCHORS
        unique=(*key,rule.get('payload_schema'))
        if not registered or unique in seen or type(seconds) is not int or not 1<=seconds<=MAX_RETENTION_SECONDS:
            raise ValueError('unique bounded registered lifecycle rule required')
        seen.add(unique)
    return value


def assess_lifecycle(catalog,*,policy,now,guard=lambda:None,derived_custody=None):
    """Bind explicit proposed durations to byte-verified original clocks.

    This produces assignments, never deletion authority. Other custody buckets
    cannot inherit these rules through similarly named fields or timestamps.
    """
    from .state_archive_catalog import snapshot_catalog,revalidate,catalog_rows
    catalog=snapshot_catalog(catalog);policy=snapshot_policy(policy,now=now)
    if policy['schema']==SCHEMA_V3:
        from .state_derived_lifecycle import _prepare_assessment
        return _prepare_assessment(catalog,policy=policy,now=now,derived_custody=derived_custody,guard=guard)[0]
    if derived_custody is not None:raise ValueError('derived custody requires an explicit v3 lifecycle policy')
    revalidate(catalog,guard=guard)
    rules=group_rules(policy);assignments=[]
    for row in catalog_rows(catalog,guard=guard):
        guard();relative=Path(row['path']);key=(relative.parent.as_posix(),row['schema'])
        candidates=rules.get(key)
        if candidates is None:continue
        assignment=assignment_for_rules(catalog,row,candidates)
        if assignment is not None:assignments.append(assignment)
    revalidate(catalog,guard=guard)
    return _assessment(catalog,policy,now,assignments)


def group_rules(policy):
    rules={}
    for rule in policy['rules']:rules.setdefault((rule['bucket'],rule['schema']),[]).append(rule)
    return rules


def assignment_for_rules(catalog,row,rules,*,validate=True):
    if 'payload_schema' in rules[0]:
        from .state_blob_lifecycle import assignment
        return assignment(catalog,row,rules,validate=validate)
    return _original_assignment(catalog,row,rules[0],validate=validate)


def _original_assignment(catalog,row,rule,*,validate=True,read=None,validation_store=None):
    """Read exact original clocks; workers additionally validate full lineage.

    Assembly rechecks these same bytes and clocks after source-bound workers
    have validated every eligible original. It never accepts a supplied clock.
    """
    from .state_archive_catalog import signature,MAX_FILE
    from household_observation import _private_file
    root=Path(catalog['store']);relative=Path(row['path']);key=(relative.parent.as_posix(),row['schema']);path=root/relative
    if signature(path)!=row['signature']:raise ValueError('lifecycle original changed before read')
    raw=_private_file(path,MAX_FILE)[0] if read is None else read(path)
    if signature(path)!=row['signature'] or sha256(raw).hexdigest()!=row['bytes_sha256']:
        raise ValueError('same byte-bound lifecycle original required')
    value=loads(raw)
    if canonical(value)!=raw or value['schema']!=row['schema']:raise ValueError('canonical registered lifecycle original required')
    if validate:
        if key[0]=='objects':
            from .state_contracts import validate_household_state
            validate_household_state(value,now=value['published_at'])
        elif key[0]=='state-emissions':
            from .state_confirmation import validate_marker
            validate_marker(value)
        else:
            from .shared_weather_emissions import read_shared_weather_emission
            receipt,_,_=read_shared_weather_emission(root if validation_store is None else validation_store,path.stem)
            if canonical(receipt)!=raw:raise ValueError('same original weather confirmation required')
    anchor=ANCHORS[key];original_at=value[anchor]
    try:until=(clock(original_at)+timedelta(seconds=rule['minimum_retention_seconds'])).isoformat()
    except OverflowError:raise ValueError('representable original lifecycle deadline required') from None
    return dict(object_id=row['id'],original_bytes_sha256=row['bytes_sha256'],rule_id=identity(rule),
        anchor_field=anchor,anchor_at=original_at,retain_until=until)


def _assessment(catalog,policy,now,assignments):
    from .state_archive_catalog import MAX_FILE
    result=dict(schema=ASSESSMENT,catalog_id=catalog['catalog_id'],policy_id=policy['policy_id'],assessed_at=now,
        assignments=sorted(assignments,key=lambda r:r['object_id']),unknown_lifecycle_objects=len(catalog['objects'])-len(assignments),
        policy_operationally_selected=False,live_consumer_inventory_qualified=False,lifecycle_qualified=False,
        execution_authorized=False,automatic_actuation=False)
    result['assessment_id']=identity(result)
    if len(canonical(result))>MAX_FILE:raise ValueError('bounded lifecycle assessment required')
    return result
