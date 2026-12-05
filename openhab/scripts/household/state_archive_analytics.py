"""Bind retained database publication snapshots to the existing archive planner.

This reads an explicitly pinned snapshot and its literal originals, never the
current pointer as a substitute. It does not query a database, infer a lifetime,
authorize collection or assert that a dated snapshot is a complete live census.
"""
from pathlib import Path
from .codec import canonical,identity
from .state_fields import clock
from .state_analytics import analytics_projection,read_analytics_projection
from .state_archive_catalog import revalidate,protected_plan
from .state_archive_runtime import RuntimeFiles,_json
from household_observation import _directory

SCHEMA='earthship-analytics-consumer-root-binding/v1'
SNAPSHOT_FIELDS=set('schema snapshot_at read_only_repeatable_read rows roots complete_source_metric_at_snapshot forecast_models_executed original_bytes_preserved collection_authorized future_consumer_inventory_complete'.split())
ROW_FIELDS=set('database_locator published_at marker_target_at captured_at projection_id projection_wire_sha256 projection state_id snapshot_id bundle_id scenario_id original_path original_sha256 retained_copy retention_status'.split())
SOURCE='household_shared_state_projection_v1'
METRIC='household.shared_state.publication'


def bind_analytics_consumers(catalog,*,snapshot_path,snapshot_sha256,row_ids=None,guard=lambda:None):
    """One to sixteen database rows from a frozen snapshot of at most 256 rows."""
    from hashlib import sha256
    revalidate(catalog,guard=guard)
    store=Path(catalog['store']);path=Path(snapshot_path)
    if not path.is_absolute() or path.resolve()!=path:raise ValueError('literal retained analytics snapshot required')
    _directory(path.parent);files=RuntimeFiles(guard)
    snapshot_node=files.add(path,snapshot_sha256,role='original_analytics_database_snapshot',maximum=4*1024**2,private=True)
    snapshot=_json(files,path)
    if (set(snapshot)!=SNAPSHOT_FIELDS or snapshot['schema']!='earthship-analytics-database-root-snapshot/v1'
            or snapshot['read_only_repeatable_read'] is not True or snapshot['complete_source_metric_at_snapshot'] is not True
            or snapshot['forecast_models_executed'] is not False or snapshot['original_bytes_preserved'] is not True
            or snapshot['collection_authorized'] is not False or snapshot['future_consumer_inventory_complete'] is not False
            or type(snapshot['rows']) is not int or not 1<=snapshot['rows']<=256
            or not isinstance(snapshot['roots'],list) or len(snapshot['roots'])!=snapshot['rows']):
        raise ValueError('closed retained database snapshot required')
    at=clock(snapshot['snapshot_at']);declared={}
    for row in snapshot['roots']:
        if not isinstance(row,dict) or set(row)!=ROW_FIELDS:raise ValueError('closed original database publication reference required')
        locator=row['database_locator']
        if (not isinstance(locator,dict) or set(locator)!=set('table snapshot_id source metric'.split())
                or locator['table']!='energy_analytics.forecast_snapshots' or locator['source']!=SOURCE or locator['metric']!=METRIC
                or type(locator['snapshot_id']) is not int or not 1<=locator['snapshot_id']<2**63 or locator['snapshot_id'] in declared):
            raise ValueError('unique original shared-publication database key required')
        declared[locator['snapshot_id']]=row
    chosen=sorted(declared) if row_ids is None else list(row_ids) if isinstance(row_ids,(list,tuple)) else []
    if (not 1<=len(chosen)<=16 or any(type(i) is not int or i not in declared for i in chosen) or len(set(chosen))!=len(chosen)):
        raise ValueError('one to sixteen explicit retained publication keys required')
    by_path={row['path']:row for row in catalog['objects']};roots=[];resolved={}
    for key in sorted(chosen):
        guard();row=declared[key]
        raw_projection=row['projection']
        if (not isinstance(raw_projection,str) or len(raw_projection.encode())>8192
                or sha256(raw_projection.encode()).hexdigest()!=row['projection_wire_sha256']):
            raise ValueError('original canonical projection wire differs')
        projection=read_analytics_projection(raw_projection,now=snapshot['snapshot_at'])['projection']
        if any(row[k]!=projection[k] for k in ['projection_id','state_id','snapshot_id','bundle_id','scenario_id']):
            raise ValueError('database publication parent identities differ')
        if (clock(row['published_at'])!=clock(projection['published_at']) or clock(row['marker_target_at'])!=clock(row['published_at'])
                or not clock(row['published_at'])<=clock(row['captured_at'])<=at
                or row['retention_status']!='protected_actual_database_consumer_lifecycle_not_assigned'):
            raise ValueError('original publication/database clocks required')
        relative='objects/'+projection['state_id']+'.json';original=store/relative
        if row['original_path']!=str(original) or relative not in by_path:raise ValueError('named immutable state absent from supplied catalog')
        indexed=by_path[relative]
        if (row['original_sha256']!=indexed['bytes_sha256']
                or indexed['id']!=identity(dict(path=relative,bytes_sha256=row['original_sha256']))
                or indexed['schema']!='earthship-household-state/v1'):
            raise ValueError('original state identity/bytes differ from catalog')
        source=files.add(original,row['original_sha256'],role='analytics_publication_state_parent',maximum=512*1024,private=True)
        if source['signature']!=indexed['signature']:raise ValueError('original state signature differs from catalog')
        copy=Path(row['retained_copy'])
        if copy!=path.parent/'originals'/(row['original_sha256']+'.json'):raise ValueError('literal retained original-copy path required')
        _directory(copy.parent)
        files.add(copy,row['original_sha256'],role='retained_analytics_state_copy',maximum=512*1024,private=True)
        state=_json(files,original)
        if analytics_projection(state)!=projection or _json(files,copy)!=state:
            raise ValueError('analytics projection differs from its exact original state')
        roots.append(indexed['id']);resolved[str(key)]=dict(database_locator=row['database_locator'],state_id=projection['state_id'],
            bundle_id=projection['bundle_id'],projection_id=projection['projection_id'],state_node=indexed['id'],snapshot_node=snapshot_node['id'])
    files.verify();revalidate(catalog,guard=guard)
    result=dict(schema=SCHEMA,catalog_id=catalog['catalog_id'],snapshot_path=str(path),snapshot_sha256=snapshot_sha256,
        snapshot_at=snapshot['snapshot_at'],snapshot_rows=snapshot['rows'],selected_rows=sorted(chosen),
        snapshot_claims_complete=set(chosen)==set(declared),roots={'analytics_publication':sorted(set(roots))},resolved=resolved,
        files=list(files.rows.values()),live_database_inventory_qualified=False,future_consumer_inventory_complete=False,
        execution_authorized=False,automatic_actuation=False)
    result['binding_id']=identity(result);return result


def protected_analytics_plan(catalog,binding,*,now,consumer_roots=None,guard=lambda:None,history_catalog=None,history_max_segments=None,history_membership_pack=None):
    """Revalidate the pinned binding, then use the existing retention planner."""
    if not isinstance(binding,dict) or binding.get('binding_id')!=identity({k:v for k,v in binding.items() if k!='binding_id'}):
        raise ValueError('identified original analytics root binding required')
    expected=bind_analytics_consumers(catalog,snapshot_path=binding['snapshot_path'],snapshot_sha256=binding['snapshot_sha256'],
        row_ids=binding['selected_rows'],guard=guard)
    if canonical(expected)!=canonical(binding):raise ValueError('detached analytics root binding refused')
    roots={} if consumer_roots is None else {k:list(v) for k,v in consumer_roots.items()}
    roots['analytics_publication']=sorted(set(roots.get('analytics_publication',[]))|set(binding['roots']['analytics_publication']))
    plan=protected_plan(catalog,now=now,consumer_roots=roots,guard=guard,history_catalog=history_catalog,history_max_segments=history_max_segments,history_membership_pack=history_membership_pack)
    plan.update(analytics_binding_id=binding['binding_id'],analytics_snapshot_sha256=binding['snapshot_sha256'],live_database_inventory_qualified=False)
    plan.pop('plan_id');plan['plan_id']=identity(plan);return plan
