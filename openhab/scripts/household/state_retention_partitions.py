"""Bounded custody partitions and exact cross-partition retention reachability.

Pure metadata operations. Custody authority is not filesystem collection authority.
No original node, byte identity, dependency, lifecycle or resource limit is erased.
"""
from collections import deque
import re
from .codec import canonical,loads,identity
from .state_fields import clock,DIGEST
from .state_retention import plan_retention,ROOT_KINDS
from .state_storage import (MAX_OBJECTS, MAX_ARCHIVE_FILE as MAX_FILE,
                            MAX_ARCHIVE_BYTES as MAX_TOTAL, MAX_CATALOG_OBJECTS)

MAX_PARTITIONED_METADATA=4*MAX_FILE
MAX_PARTITIONS=64
MAX_LOCAL_EDGES=65536

FIELDS=('id','bytes','dependencies','retain_until')


def _row(row):
    if not isinstance(row,dict) or not set(FIELDS)<=set(row):raise ValueError('original custody node required')
    node={k:row[k] for k in FIELDS};deps=node['dependencies']
    if (not isinstance(node['id'],str) or not DIGEST.fullmatch(node['id']) or type(node['bytes']) is not int or node['bytes']<0
            or not isinstance(deps,list) or len(deps)>64 or any(not isinstance(d,str) or not DIGEST.fullmatch(d) for d in deps) or len(set(deps))!=len(deps)):
        raise ValueError('bounded literal custody node required')
    if node['retain_until'] is not None:clock(node['retain_until'])
    return node


def compose_custody_partitions(proofs,*,guard=lambda:None,partitioned_metadata=False):
    if type(partitioned_metadata) is not bool:raise ValueError('explicit partitioned metadata mode required')
    metadata_limit=MAX_PARTITIONED_METADATA if partitioned_metadata else MAX_FILE
    if not isinstance(proofs,list) or not 1<=len(proofs)<=64:raise ValueError('bounded explicit custody proofs required')
    if any(not isinstance(p,dict) or not isinstance(p.get('authority'),str) for p in proofs):raise ValueError('named original custody proof required')
    nodes={};memberships={};authorities=set();descriptors=[];named={};metadata_bytes=0
    for proof in sorted(proofs,key=lambda p:p.get('authority','')):
        guard()
        if not isinstance(proof,dict) or set(proof)!={'authority','artifact','artifact_sha256'}:raise ValueError('closed pinned custody proof required')
        authority=proof['authority'];artifact=proof['artifact']
        if not isinstance(artifact,dict) or 'objects' not in artifact:raise ValueError('original custody artifact required')
        if not isinstance(authority,str) or not re.fullmatch('[a-z][a-z0-9_-]{0,63}',authority) or authority in authorities:raise ValueError('unique bounded custody authority required')
        authorities.add(authority);raw=canonical(artifact);metadata_bytes+=len(raw)
        if metadata_bytes>metadata_limit or (partitioned_metadata and len(raw)>MAX_FILE) or identity(artifact)!=proof['artifact_sha256']:raise ValueError('bounded original custody proof identity required')
        artifact=loads(raw);objects=artifact['objects'];groups=artifact.get('groups',[])
        if not isinstance(objects,list) or not isinstance(groups,list) or len(objects)+len(groups)>MAX_OBJECTS:raise ValueError('original custody partition exceeds node bound')
        seen=set()
        for original in [*objects,*groups]:
            guard();row=_row(original);node_id=row['id']
            if node_id in seen:raise ValueError('duplicate original custody node')
            seen.add(node_id);memberships.setdefault(node_id,{})[authority]=identity(original)
            if node_id not in nodes:nodes[node_id]=original;continue
            existing=nodes[node_id]
            for key,value in original.items():
                if key not in existing:existing[key]=value
                elif key in ('dependencies','roles'):
                    if not isinstance(value,list) or not isinstance(existing[key],list):raise ValueError('original custody metadata type differs')
                    if key=='dependencies' and 'path' not in existing and set(existing[key])!=set(value):raise ValueError('virtual custody identity differs')
                    existing[key]=sorted(set(existing[key])|set(value))
                elif key=='binding' and isinstance(value,dict) and isinstance(existing[key],dict):
                    if any(k in existing[key] and existing[key][k]!=v for k,v in value.items()):raise ValueError('original custody semantic binding differs')
                    existing[key].update(value)
                elif existing[key]!=value:raise ValueError('shared original custody metadata differs')
            _row(existing)
        roots=artifact.get('roots',{})
        if isinstance(roots,list):roots={'cross_store_dependency':roots}
        if not isinstance(roots,dict) or set(roots)-ROOT_KINDS:raise ValueError('known original consumer root kinds required')
        for kind,values in roots.items():
            if not isinstance(values,list) or len(values)>MAX_OBJECTS or any(not isinstance(v,str) or v not in seen for v in values):raise ValueError('original proof roots must resolve inside their proof')
            named.setdefault(kind,set()).update(values)
        descriptors.append(dict(authority=authority,artifact_sha256=proof['artifact_sha256'],schema=artifact.get('schema'),
            unresolved_runtime_dependencies=artifact.get('unresolved_runtime_dependencies',[])))
    if (sum(r['bytes'] for r in nodes.values())>MAX_TOTAL or
            sum(len(r['dependencies']) for r in nodes.values())>(MAX_PARTITIONS*MAX_LOCAL_EDGES if partitioned_metadata else MAX_LOCAL_EDGES) or
            (partitioned_metadata and len(nodes)>MAX_CATALOG_OBJECTS)):raise ValueError('composed custody byte/edge budget exhausted')
    if any(dep not in nodes for row in nodes.values() for dep in row['dependencies']):raise ValueError('unresolved cross-partition original dependency')
    owners={node_id:min(memberships[node_id]) for node_id in nodes};partitions={a:dict(authority=a,nodes=[],imports={},roots={}) for a in sorted(authorities)}
    for node_id in sorted(nodes):
        guard();row=nodes[node_id];owner=owners[node_id];row['custody_provenance']=memberships[node_id];partitions[owner]['nodes'].append(row)
        for dep in row['dependencies']:
            if owners[dep]!=owner:partitions[owner]['imports'][dep]=owners[dep]
    for kind,values in named.items():
        for node_id in sorted(values):partitions[owners[node_id]]['roots'].setdefault(kind,[]).append(node_id)
    for p in partitions.values():
        if (len(p['nodes'])+len(p['imports'])>MAX_OBJECTS or
                (partitioned_metadata and sum(len(r['dependencies']) for r in p['nodes'])>MAX_LOCAL_EDGES)):
            raise ValueError('custody partition and imports exceed original planner bound')
    result=dict(schema=('earthship-custody-partition-composition/v2' if partitioned_metadata else 'earthship-custody-partition-composition/v1'),proofs=descriptors,partitions=list(partitions.values()),object_count=len(nodes),
        physical_bytes=sum(r['bytes'] for r in nodes.values()),dependency_edges=sum(len(r['dependencies']) for r in nodes.values()),input_metadata_bytes=metadata_bytes,
        max_local_plan_nodes=max(len(p['nodes'])+len(p['imports']) for p in partitions.values()),filesystem_ownership_qualified=False,
        global_consumer_roots_qualified=False,execution_authorized=False,automatic_actuation=False)
    result['composition_id']=identity(result);raw=canonical(result)
    if len(raw)>metadata_limit:raise ValueError('composed custody metadata budget exhausted')
    return loads(raw)


def plan_partitioned_retention(composition,*,now,guard=lambda:None,partitioned_metadata=False):
    if type(partitioned_metadata) is not bool:raise ValueError('explicit partitioned metadata mode required')
    metadata_limit=MAX_PARTITIONED_METADATA if partitioned_metadata else MAX_FILE
    schema='earthship-custody-partition-composition/v2' if partitioned_metadata else 'earthship-custody-partition-composition/v1'
    at=clock(now)
    raw=canonical(composition)
    if len(raw)>metadata_limit or composition.get('schema')!=schema or composition.get('composition_id')!=identity({k:v for k,v in composition.items() if k!='composition_id'}):raise ValueError('original custody composition identity required')
    composition=loads(raw)
    parts=composition['partitions']
    if not isinstance(parts,list) or not 1<=len(parts)<=64:raise ValueError('bounded original custody partitions required')
    rows={};owner={};by_authority={};protected={};pending={};incoming={};ready=deque();queued=set()
    for p in parts:
        guard();authority=p['authority']
        if authority in by_authority or len(p['nodes'])+len(p['imports'])>MAX_OBJECTS:raise ValueError('unique bounded custody partition required')
        by_authority[authority]=p;rows[authority]={};protected[authority]=set();pending[authority]=[];incoming[authority]=set()
        for original in p['nodes']:
            row=_row(original)
            if row['id'] in owner:raise ValueError('one custody authority per original node required')
            owner[row['id']]=authority;rows[authority][row['id']]=row
    if (sum(r['bytes'] for values in rows.values() for r in values.values())>MAX_TOTAL or
            sum(len(r['dependencies']) for values in rows.values() for r in values.values())>(MAX_PARTITIONS*MAX_LOCAL_EDGES if partitioned_metadata else MAX_LOCAL_EDGES) or
            (partitioned_metadata and (len(owner)>MAX_CATALOG_OBJECTS or any(sum(len(r['dependencies']) for r in values.values())>MAX_LOCAL_EDGES for values in rows.values())))):
        raise ValueError('partitioned custody byte/edge budget exhausted')
    def retain(authority,node_id):
        if node_id not in rows[authority]:raise ValueError('missing original cross-partition target')
        if node_id in protected[authority]:return
        protected[authority].add(node_id);pending[authority].append(node_id)
        if authority not in queued:ready.append(authority);queued.add(authority)
    for authority,p in by_authority.items():
        if not isinstance(p['roots'],dict) or set(p['roots'])-ROOT_KINDS:raise ValueError('known original roots required')
        actual_imports={d:owner.get(d) for r in rows[authority].values() for d in r['dependencies'] if owner.get(d)!=authority}
        if actual_imports!=p['imports'] or any(target not in by_authority for target in actual_imports.values()):raise ValueError('exact closed custody imports required')
        for values in p['roots'].values():
            if not isinstance(values,list):raise ValueError('original root list required')
            for node_id in values:retain(authority,node_id)
        for row in rows[authority].values():
            if row['retain_until'] is None or clock(row['retain_until'])>at:retain(authority,row['id'])
    while ready:
        guard();authority=ready.popleft();queued.remove(authority)
        while pending[authority]:
            guard();node_id=pending[authority].pop()
            for dep in rows[authority][node_id]['dependencies']:
                target=owner[dep]
                if target!=authority:incoming[target].add(dep)
                retain(target,dep)
    plans=[];retained=[];candidates=[]
    for authority,p in by_authority.items():
        guard();roots={k:list(v) for k,v in p['roots'].items()};roots['cross_store_dependency']=sorted(set(roots.get('cross_store_dependency',[]))|incoming[authority])
        # Import placeholders have no physical bytes or evidence lifecycle. Using
        # the assessment instant only disables their automatic-root rule. They
        # never appear as owned collection candidates or alter the target TTL.
        proxies=[dict(id=node_id,bytes=0,dependencies=[],retain_until=now) for node_id in sorted(p['imports'])]
        local=plan_retention([*rows[authority].values(),*proxies],roots=roots,now=now)
        kept=set(local['retained'])&rows[authority].keys();collect=set(local['collection_candidates'])&rows[authority].keys()
        if kept!=protected[authority]:raise ValueError('partitioned/local reachability mismatch')
        retained.extend(sorted(kept));candidates.extend(sorted(collect));plans.append(dict(authority=authority,local_plan_id=local['plan_id'],
            local_plan_nodes=len(rows[authority])+len(proxies),retained=sorted(kept),collection_candidates=sorted(collect),incoming_dependency_roots=sorted(incoming[authority]),
            retained_bytes=sum(rows[authority][n]['bytes'] for n in kept),candidate_bytes=sum(rows[authority][n]['bytes'] for n in collect)))
    result=dict(schema=('earthship-partitioned-retention-plan/v2' if partitioned_metadata else 'earthship-partitioned-retention-plan/v1'),composition_id=composition['composition_id'],assessed_at=now,plans=plans,retained=sorted(retained),collection_candidates=sorted(candidates),
        object_count=len(owner),retained_bytes=sum(p['retained_bytes'] for p in plans),candidate_bytes=sum(p['candidate_bytes'] for p in plans),
        dependency_closure_qualified=True,qualification_scope='provided_original_custody_graphs',filesystem_ownership_qualified=False,
        global_consumer_roots_qualified=False,live_root_inventory_qualified=False,execution_authorized=False,automatic_actuation=False)
    result['plan_id']=identity(result);raw=canonical(result)
    if partitioned_metadata and len(raw)>metadata_limit:raise ValueError('partitioned retention result metadata budget exhausted')
    return loads(raw)
