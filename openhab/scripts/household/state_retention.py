"""Dependency-aware immutable archive retention plan. No deletion or file access."""
from .state_fields import clock,DIGEST
from .codec import identity
from .state_storage import MAX_OBJECTS

ROOT_KINDS={'current_state','rollback','score','experiment','fit','explanation','pending_outcome','feature_store','cross_store_dependency','analytics_publication'}


def plan_retention(objects,*,roots,now):
    """Caller supplies a closed original inventory and all retained consumer roots.

    Expiry permits collection; it never overrides a dependency or consumer root.
    Unknown expiry is retained. Execution/complete live root discovery is separate.
    """
    at=clock(now)
    if not isinstance(objects,list) or len(objects)>MAX_OBJECTS or not isinstance(roots,dict) or set(roots)-ROOT_KINDS:
        raise ValueError('bounded original inventory and named consumer roots required')
    rows={};edges=0
    for row in objects:
        if not isinstance(row,dict) or set(row)!={'id','bytes','dependencies','retain_until'} or not isinstance(row['id'],str) or not DIGEST.fullmatch(row['id']) or row['id'] in rows:
            raise ValueError('unique closed original object required')
        deps=row['dependencies'];edges+=len(deps) if isinstance(deps,list) else 0
        if type(row['bytes']) is not int or row['bytes']<0 or not isinstance(deps,list) or len(deps)>64 or any(not isinstance(d,str) or not DIGEST.fullmatch(d) for d in deps) or len(set(deps))!=len(deps) or edges>65536:
            raise ValueError('bounded original dependency graph required')
        if row['retain_until'] is not None:clock(row['retain_until'])
        rows[row['id']]=row
    if any(d not in rows for r in rows.values() for d in r['dependencies']):
        raise ValueError('missing original dependency; collection refused')
    protected=set()
    for kind,values in roots.items():
        if not isinstance(values,list) or len(values)>MAX_OBJECTS or any(not isinstance(v,str) or v not in rows for v in values):
            raise ValueError('all named consumer roots must resolve')
        protected.update(values)
    # Unknown lifecycle and unexpired objects are roots too, including their
    # transitive inputs. An expired parent cannot disappear beneath a fresh fit.
    protected.update(r['id'] for r in rows.values() if r['retain_until'] is None or clock(r['retain_until'])>at)
    pending=list(protected)
    while pending:
        for dep in rows[pending.pop()]['dependencies']:
            if dep not in protected:protected.add(dep);pending.append(dep)
    candidates=sorted(set(rows)-protected)
    result=dict(schema='earthship-household-retention-plan/v1',assessed_at=now,inventory_id=identity(sorted(objects,key=lambda r:r['id'])),
        roots_id=identity({k:sorted(v) for k,v in roots.items()}),retained=sorted(protected),collection_candidates=candidates,
        retained_bytes=sum(rows[k]['bytes'] for k in protected),candidate_bytes=sum(rows[k]['bytes'] for k in candidates),
        execution_authorized=False,live_root_inventory_qualified=False,automatic_actuation=False)
    result['plan_id']=identity(result)
    return result
