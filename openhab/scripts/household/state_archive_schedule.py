"""Pinned optional-scorer schedule roots; read-only, no lifecycle authority."""
from pathlib import Path
from hashlib import sha256
from .codec import canonical,loads,identity
from .multiday_schedule import INDEX_NAME, MAX_INDEX_BYTES, _original, _parse_index, _read_archive_page
from .state_archive_multiday import bind_multiday_candidates,bind_multiday_score
from .state_archive_runtime import RuntimeFiles
from .state_archive_catalog import MAX_TOTAL
from .state_storage import MAX_OBJECTS
from component_household_capacity import reader_entry_limit
from .state_fields import clock
from .state_retention import plan_retention
from household_observation import _private_file


def bind_candidate_schedule(*,owner_store,index_sha256,now,guard=lambda:None):
    """Close exactly the pinned index, not all retained or live consumer roots."""
    at=clock(now);owner=Path(owner_store)
    if not owner.is_absolute() or owner.resolve()!=owner:raise ValueError('resolved original candidate owner required')
    path=owner/'outcomes'/INDEX_NAME;files=RuntimeFiles(guard)
    node=files.add(path,index_sha256,role='candidate_schedule_control',maximum=MAX_INDEX_BYTES,private=True)
    raw=_private_file(path,MAX_INDEX_BYTES)[0]
    if sha256(raw).hexdigest()!=index_sha256:raise ValueError('original schedule bytes differ')
    index=_parse_index(raw)
    if canonical(index)!=raw:
        raise ValueError('bounded original candidate schedule required')
    rows={node['id']:node};children=[];resolved={};total=node['bytes']
    def references():
        nonlocal total
        for key, ref in index['origins'].items():
            yield key, ref, None
        for shard, pin in index.get('archive', {}).items():
            guard()
            page, entries = _read_archive_page(owner, shard, pin)
            page_node = files.add(page,pin,role='candidate_schedule_archived_page',maximum=MAX_INDEX_BYTES,private=True)
            rows[page_node['id']] = page_node
            total += page_node['bytes']
            children.append(page_node['id'])
            for row in entries.values():
                yield row['retention_id'], row['reference'], row['report_id']

    for key,ref,archived_report in references():
        guard()
        if key in resolved:
            raise ValueError('duplicate active or archived candidate schedule root')
        marker,_,_,previous=_original(owner,ref,guard)
        if key!=marker['retention_id']:raise ValueError('original schedule retention identity differs')
        if previous is not None and clock(previous['score']['inputs']['assessed_at'])>at:raise ValueError('future candidate outcome refused')
        if archived_report is not None and (previous is None or previous['report_id'] != archived_report):
            raise ValueError('original archived candidate score differs')
        proof=(bind_multiday_candidates(owner_store=owner,markers=[dict(path=ref['marker_path'],bytes_sha256=ref['marker_sha256'])],guard=guard)
            if previous is None else bind_multiday_score(owner_store=owner,report_path=ref['report_path'],report_sha256=ref['report_sha256'],guard=guard))
        children.extend(x for roots in proof['roots'].values() for x in roots)
        for row in proof['objects']:
            if row['id'] in rows:
                if canonical(rows[row['id']])!=canonical(row):raise ValueError('shared schedule dependency differs')
            else:rows[row['id']]=row;total+=row['bytes']
        if total>MAX_TOTAL or len(rows)>MAX_OBJECTS:raise ValueError('schedule root budget exhausted')
        resolved[key]=dict(candidate_id=marker['candidate_id'],report_id=None if previous is None else previous['report_id'])
    _bounded_dependencies(rows,node,children);files.verify()
    # Recheck every original after the full traversal, including the mutable
    # schedule control, so concurrent replacement invalidates the entire proof.
    for row in rows.values():
        if 'path' not in row:continue
        files.add(row['path'],row['bytes_sha256'],role=row['roles'][0],maximum=row['bytes'],private=True)
        if files.rows[row['path']]['signature']!=row['signature']:raise ValueError('schedule dependency changed during binding')
    files.verify()
    result=dict(schema='earthship-candidate-schedule-root-binding/v1',owner_store=str(owner),index_sha256=index_sha256,
        objects=list(rows.values()),roots={'pending_outcome':[node['id']]},resolved=resolved,total_bytes=total,
        index_inventory_complete=True,namespace_inventory_complete=False,live_consumer_inventory_qualified=False,
        numerical_replay_executed=False,lifecycle_qualified=False,execution_authorized=False,automatic_actuation=False)
    result['binding_id']=identity(result)
    if len(canonical(result))>16*1024**2:raise ValueError('bounded schedule root proof required')
    return loads(canonical(result))


def protected_schedule_plan(binding,*,now,guard=lambda:None):
    if binding.get('binding_id')!=identity({k:v for k,v in binding.items() if k!='binding_id'}):raise ValueError('original schedule root proof required')
    repeated=bind_candidate_schedule(owner_store=binding['owner_store'],index_sha256=binding['index_sha256'],now=now,guard=guard)
    if canonical(repeated)!=canonical(binding):raise ValueError('original schedule root proof differs')
    rows=[dict(id=n['id'],bytes=n['bytes'],dependencies=n['dependencies'],retain_until=None) for n in repeated['objects']]
    result=plan_retention(rows,roots=repeated['roots'],now=now)
    result.update(binding_id=binding['binding_id'],execution_authorized=False,lifecycle_qualified=False,live_consumer_inventory_qualified=False)
    result.pop('plan_id');result['plan_id']=identity(result);return result


def bind_candidate_namespace(*,owner_store,guard=lambda:None):
    """Inventory all current candidate markers, including unsampled originals.

    An optimistic directory signature closes this particular namespace snapshot;
    it does not cover other owner files, consumers, leases or parent archives.
    """
    import os,re
    from .state_archive_catalog import signature
    from household_observation import _directory
    owner=Path(owner_store);folder=owner/'forecasts'
    if not owner.is_absolute() or owner.resolve()!=owner:raise ValueError('resolved original candidate owner required')
    _directory(owner);_directory(folder);before=signature(folder);names=[]
    entry_limit=reader_entry_limit('forecasts')
    with os.scandir(folder) as entries:
        for n,entry in enumerate(entries):
            guard()
            if n>=entry_limit:raise ValueError('candidate namespace entry budget exhausted')
            if '.multiday-retention-' in entry.name:
                if not re.fullmatch(r'[a-f0-9]{64}\.multiday-retention-v[12]\.json',entry.name):raise ValueError('unrecognized candidate marker namespace')
                names.append(entry.name)
    names.sort();rows={};roots=[];resolved={};total=0
    for start in range(0,len(names),16):
        refs=[]
        for name in names[start:start+16]:
            guard();path=folder/name;raw=_private_file(path,32768)[0]
            refs.append(dict(path=str(path),bytes_sha256=sha256(raw).hexdigest()))
        proof=bind_multiday_candidates(owner_store=owner,markers=refs,guard=guard)
        roots.extend(proof['roots']['pending_outcome']);resolved.update(proof['resolved'])
        for row in proof['objects']:
            if row['id'] in rows:
                if canonical(rows[row['id']])!=canonical(row):raise ValueError('shared namespace dependency differs')
            else:rows[row['id']]=row;total+=row['bytes']
        if len(rows)>MAX_OBJECTS or total>MAX_TOTAL:raise ValueError('candidate namespace graph budget exhausted')
    files=RuntimeFiles(guard)
    for row in rows.values():
        files.add(row['path'],row['bytes_sha256'],role=row['roles'][0],maximum=row['bytes'],private=True)
        if files.rows[row['path']]['signature']!=row['signature']:raise ValueError('candidate original changed during inventory')
    files.verify();guard()
    if signature(folder)!=before:raise ValueError('candidate namespace changed during inventory')
    result=dict(schema='earthship-candidate-namespace-root-binding/v1',owner_store=str(owner),directory_signature=before,
        marker_names=names,objects=list(rows.values()),roots={'pending_outcome':sorted(set(roots))},resolved=resolved,total_bytes=total,
        candidate_marker_namespace_inventory_complete=True,owner_namespace_inventory_complete=False,
        live_consumer_inventory_qualified=False,original_parent_archive_inventory_qualified=False,
        numerical_replay_executed=False,lifecycle_qualified=False,execution_authorized=False,automatic_actuation=False)
    result['binding_id']=identity(result)
    if len(canonical(result))>16*1024**2:raise ValueError('bounded candidate namespace proof required')
    return loads(canonical(result))


def protected_candidate_namespace_plan(binding,*,now,guard=lambda:None):
    if binding.get('binding_id')!=identity({k:v for k,v in binding.items() if k!='binding_id'}):raise ValueError('original candidate namespace proof required')
    repeated=bind_candidate_namespace(owner_store=binding['owner_store'],guard=guard)
    if canonical(repeated)!=canonical(binding):raise ValueError('original candidate namespace proof differs')
    rows=[dict(id=n['id'],bytes=n['bytes'],dependencies=n['dependencies'],retain_until=None) for n in repeated['objects']]
    result=plan_retention(rows,roots=repeated['roots'],now=now)
    result.update(binding_id=binding['binding_id'],execution_authorized=False,lifecycle_qualified=False,live_consumer_inventory_qualified=False)
    result.pop('plan_id');result['plan_id']=identity(result);return result


def _bounded_dependencies(rows,node,children):
    """Keep the existing 64-edge bound for controls covering many origins."""
    children=sorted(set(children));level=0
    while len(children)>64:
        parents=[]
        for start in range(0,len(children),64):
            deps=children[start:start+64]
            label=dict(kind='candidate_schedule_dependencies',control_id=node['id'],level=level,dependencies=deps)
            group=dict(id=identity(label),bytes=0,dependencies=deps,retain_until=None,kind='candidate_schedule_dependencies')
            if group['id'] in rows and canonical(rows[group['id']])!=canonical(group):raise ValueError('schedule dependency group differs')
            rows[group['id']]=group;parents.append(group['id'])
        children=parents;level+=1
    node['dependencies']=children
    if len(rows)>MAX_OBJECTS:raise ValueError('schedule root object budget exhausted')
