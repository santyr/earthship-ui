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
from .state_archive_lifecycle import snapshot_policy,_original_assignment,_assessment

INDEX='earthship-household-lifecycle-index/v1'
SEGMENT='earthship-household-lifecycle-segment/v1'
MAX_SEGMENT_OBJECTS=64


def _eligible(catalog,policy,guard):
    rules={(r['bucket'],r['schema']):r for r in policy['rules']};found={}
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
        guard();row,rule=found[pin];assignments.append(_original_assignment(catalog,row,rule))
    _verify(index,catalog,guard)
    value=dict(schema=SEGMENT,index_id=index['index_id'],start=start,stop=stop,assignments=assignments)
    value['segment_id']=identity(value)
    return _snapshot(value,SEGMENT,'segment_id',set('schema segment_id index_id start stop assignments'.split()))


def finish_assessment(index,*,catalog,segments,guard=lambda:None):
    index=_index(index);catalog=snapshot_catalog(catalog)
    # Detach all supplied results before callbacks can rewrite caller objects.
    raw=canonical(dict(segments=segments))
    if len(raw)>MAX_FILE:raise ValueError('bounded lifecycle segment metadata required')
    parts=loads(raw)['segments']
    if not isinstance(parts,list) or len(parts)>MAX_CATALOG_OBJECTS:raise ValueError('bounded complete lifecycle segments required')
    checked=[]
    for value in parts:
        part=_snapshot(value,SEGMENT,'segment_id',set('schema segment_id index_id start stop assignments'.split()))
        if (part['index_id']!=index['index_id'] or type(part['start']) is not int or type(part['stop']) is not int or
                not 0<=part['start']<part['stop']<=len(index['eligible_ids']) or part['stop']-part['start']>MAX_SEGMENT_OBJECTS or
                not isinstance(part['assignments'],list) or len(part['assignments'])!=part['stop']-part['start']):
            raise ValueError('complete bounded same-index lifecycle segments required')
        checked.append(part)
    position=0
    for part in sorted(checked,key=lambda p:p['start']):
        if part['start']!=position:raise ValueError('complete nonoverlapping lifecycle segments required')
        position=part['stop']
    if position!=len(index['eligible_ids']):raise ValueError('complete lifecycle segment coverage required')
    found=_verify(index,catalog,guard);assignments=[]
    for part in sorted(checked,key=lambda p:p['start']):
        for pin,supplied in zip(index['eligible_ids'][part['start']:part['stop']],part['assignments']):
            guard();row,rule=found[pin]
            # Heavy original lineage validation ran under the pinned worker
            # sources. Rebind every assigned clock/deadline to actual bytes.
            expected=_original_assignment(catalog,row,rule,validate=False)
            if supplied!=expected:raise ValueError('exact original lifecycle clock assignment required')
            assignments.append(expected)
    _verify(index,catalog,guard)
    return _assessment(catalog,index['policy'],index['now'],assignments)
