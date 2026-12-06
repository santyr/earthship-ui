"""Bounded original-clock validation over one complete, source-pinned catalog.

Every eligible original is validated in exactly one complete segment. Assembly
rereads its original bytes/clocks and refuses gaps, altered policy, source drift
or namespace drift. These private audit records never authorize collection.
"""
from pathlib import Path
from .codec import canonical,loads,identity
from .state_fields import DIGEST
from .state_archive_catalog import snapshot_catalog,revalidate,catalog_rows,MAX_CATALOG_OBJECTS,MAX_FILE
from .state_archive_scan import _snapshot,_sources,PARSER_ROOT
from .state_archive_lifecycle import snapshot_policy,assignment_for_rules,group_rules,_assessment,SCHEMA_V2,SCHEMA_V3

INDEX='earthship-household-lifecycle-index/v1'
SEGMENT='earthship-household-lifecycle-segment/v1'
SEGMENT_V2='earthship-household-lifecycle-segment/v2'
MAX_SEGMENT_OBJECTS=64


def _eligible(catalog,policy,guard):
    rules=group_rules(policy);found={}
    for row in catalog_rows(catalog,guard=guard):
        guard();key=(Path(row['path']).parent.as_posix(),row['schema'])
        if key in rules:found[row['id']]=(row,rules[key])
    return found


def _index(value):
    value=_snapshot(value,INDEX,'index_id',set('schema index_id catalog_id policy now eligible_ids parser_root parser_sources'.split()))
    ids=value['eligible_ids']
    if (not isinstance(value['catalog_id'],str) or not DIGEST.fullmatch(value['catalog_id']) or
            value['parser_root']!=str(PARSER_ROOT) or not isinstance(value['parser_sources'],dict) or
            not isinstance(ids,list) or len(ids)>MAX_CATALOG_OBJECTS or
            any(not isinstance(v,str) or not DIGEST.fullmatch(v) for v in ids) or ids!=sorted(set(ids))):
        raise ValueError('complete bounded original lifecycle index required')
    snapshot_policy(value['policy'],now=value['now'])
    if value['policy']['schema']==SCHEMA_V3:raise ValueError('v3 lifecycle requires complete original custody, not legacy segments')
    return value


def _verify(index,catalog,guard):
    if catalog['catalog_id']!=index['catalog_id']:raise ValueError('same original lifecycle catalog required')
    if _sources(guard)!=index['parser_sources']:raise ValueError('lifecycle validation sources changed between segments')
    revalidate(catalog,guard=guard)
    found=_eligible(catalog,index['policy'],guard)
    if sorted(found)!=index['eligible_ids']:raise ValueError('complete policy-matched original inventory required')
    return found


def begin_assessment(catalog,*,policy,now,guard=lambda:None):
    catalog=snapshot_catalog(catalog);policy=snapshot_policy(policy,now=now)
    if policy['schema']==SCHEMA_V3:raise ValueError('v3 lifecycle requires complete original custody, not legacy segments')
    sources=_sources(guard);revalidate(catalog,guard=guard)
    value=dict(schema=INDEX,catalog_id=catalog['catalog_id'],policy=policy,now=now,
        eligible_ids=sorted(_eligible(catalog,policy,guard)),parser_root=str(PARSER_ROOT),parser_sources=sources)
    value['index_id']=identity(value);value=_index(value);_verify(value,catalog,guard)
    return value


def assess_segment(index,*,catalog,start,stop,guard=lambda:None):
    index=_index(index)
    if (type(start) is not int or type(stop) is not int or not 0<=start<stop<=len(index['eligible_ids']) or
            stop-start>MAX_SEGMENT_OBJECTS):raise ValueError('bounded explicit lifecycle segment required')
    catalog=snapshot_catalog(catalog);found=_verify(index,catalog,guard);assignments=[]
    for pin in index['eligible_ids'][start:stop]:
        guard();row,rules=found[pin];assignment=assignment_for_rules(catalog,row,rules)
        if assignment is not None:assignments.append(assignment)
    _verify(index,catalog,guard)
    value=dict(schema=SEGMENT,index_id=index['index_id'],start=start,stop=stop,assignments=assignments)
    if index['policy']['schema']==SCHEMA_V2:value.update(schema=SEGMENT_V2,inspected_object_ids=index['eligible_ids'][start:stop])
    value['segment_id']=identity(value)
    return _snapshot(value,value['schema'],'segment_id',set('schema segment_id index_id start stop assignments'.split())|({'inspected_object_ids'} if value['schema']==SEGMENT_V2 else set()))


def finish_assessment(index,*,catalog,segments,guard=lambda:None):
    index=_index(index);catalog=snapshot_catalog(catalog)
    # Detach all supplied results before callbacks can rewrite caller objects.
    raw=canonical(dict(segments=segments))
    if len(raw)>MAX_FILE:raise ValueError('bounded lifecycle segment metadata required')
    parts=loads(raw)['segments']
    if not isinstance(parts,list) or len(parts)>MAX_CATALOG_OBJECTS:raise ValueError('bounded complete lifecycle segments required')
    checked=[]
    for value in parts:
        v2=index['policy']['schema']==SCHEMA_V2
        part=_snapshot(value,SEGMENT_V2 if v2 else SEGMENT,'segment_id',set('schema segment_id index_id start stop assignments'.split())|({'inspected_object_ids'} if v2 else set()))
        if (part['index_id']!=index['index_id'] or type(part['start']) is not int or type(part['stop']) is not int or
                not 0<=part['start']<part['stop']<=len(index['eligible_ids']) or part['stop']-part['start']>MAX_SEGMENT_OBJECTS or
                not isinstance(part['assignments'],list) or
                (len(part['assignments'])>part['stop']-part['start'] if v2 else len(part['assignments'])!=part['stop']-part['start'])):
            raise ValueError('complete bounded same-index lifecycle segments required')
        if v2 and part['inspected_object_ids']!=index['eligible_ids'][part['start']:part['stop']]:
            raise ValueError('complete original payload inspection required')
        checked.append(part)
    position=0
    for part in sorted(checked,key=lambda p:p['start']):
        if part['start']!=position:raise ValueError('complete nonoverlapping lifecycle segments required')
        position=part['stop']
    if position!=len(index['eligible_ids']):raise ValueError('complete lifecycle segment coverage required')
    found=_verify(index,catalog,guard);assignments=[]
    for part in sorted(checked,key=lambda p:p['start']):
        supplied={r['object_id']:r for r in part['assignments'] if isinstance(r,dict) and isinstance(r.get('object_id'),str)}
        if len(supplied)!=len(part['assignments']):raise ValueError('unique original lifecycle assignments required')
        for pin in index['eligible_ids'][part['start']:part['stop']]:
            guard();row,rules=found[pin]
            # Heavy original lineage validation ran under the pinned worker
            # sources. Rebind every assigned clock/deadline to actual bytes.
            expected=assignment_for_rules(catalog,row,rules,validate=False)
            if expected is None:
                if pin in supplied:raise ValueError('unregistered payload must retain unknown lifetime')
            else:
                if supplied.pop(pin,None)!=expected:raise ValueError('exact original lifecycle clock assignment required')
                assignments.append(expected)
        if supplied:raise ValueError('all lifecycle assignments must belong to their original segment')
    _verify(index,catalog,guard)
    return _assessment(catalog,index['policy'],index['now'],assignments)
