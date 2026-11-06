"""Bounded observational health, separate from prediction/effect qualification."""
from .state_storage import MAX_ARCHIVE_BYTES
from .state_contracts import validate_household_state
from .state_fields import clock

def audit_household_state(state,*,now,resource_observations=None,previous_state=None):
    s=validate_household_state(state,now=now);t=clock(now);b=s['forecast']
    fields={}
    for key,f in s['snapshot']['fields'].items():
        age=None if f['observed_at'] is None else (t-clock(f['observed_at'])).total_seconds()
        reason=f['reason']
        if f['status']=='available':
            reason=('original_validity_expired' if t>=clock(f['valid_until']) else
                    'native_max_age_exceeded' if age>f['max_age_seconds'] else None)
        fields[key]=dict(age_seconds=age,available=reason is None,reason=reason,
            **{name:f[name] for name in ('source_ref','source_id','producer_id','source_epoch',
                'hardware_epoch','mapping_epoch','observed_at','received_at','available_at',
                'valid_until','max_age_seconds','kind','unit')})
    lineage=dict(status='baseline_not_supplied',previous_state_id=None,changes=None)
    if previous_state is not None:
        previous=validate_household_state(previous_state,now=now)
        if (s['previous_state_id']!=previous['state_id'] or
                s['generation_sequence']!=previous['generation_sequence']+1):
            raise ValueError('exact preceding state required for observation lineage')
        before=previous['snapshot']['fields'];after=s['snapshot']['fields'];changes=[]
        for key in sorted(set(before)|set(after)):
            if key not in before:changes.append(dict(key=key,change='field_added'))
            elif key not in after:changes.append(dict(key=key,change='field_removed'))
            else:
                for name in ('source_id','producer_id','source_epoch','hardware_epoch','mapping_epoch'):
                    if before[key][name]!=after[key][name]:
                        changes.append(dict(key=key,change=name,before=before[key][name],after=after[key][name]))
        lineage=dict(status='compared_adjacent_states',previous_state_id=previous['state_id'],changes=changes)
    available=sum(f['available'] for f in fields.values());total=len(fields)
    return dict(schema='earthship-household-state-health/v1',state_id=s['state_id'],snapshot_id=s['snapshot']['snapshot_id'],bundle_id=None if b is None else b['bundle_id'],
      evaluated_at=now,fields=fields,forecast_available=b is not None and t<clock(b['valid_until']),
      observation_lineage=lineage,field_availability=dict(total=total,available=available,unavailable=total-available,
          fraction=None if not total else available/total,scope='registered_current_fields_only',qualified_prediction_coverage=None),
      product_horizons_hours={} if b is None else {p['target']:(clock(p['horizon_end'])-clock(p['origin'])).total_seconds()/3600 for p in b['products']},
      resources=resource_observations or {'status':'not_measured'},scientific_performance='requires_matched_mature_outcomes',
      action_effect_qualification='separate_review_required',automatic_actuation=False)


def audit_state_archive(store,*,maximum_store_bytes,now):
    """Observe the common quota under a nonblocking shared publication lock.

    No recovery, deletion, model calls, directory creation or clock changes.
    An active writer is reported separately from archive exhaustion.
    """
    import os,fcntl,shutil
    from pathlib import Path
    from .weather_originals import archive_inventory
    from .state_storage import MAX_ARCHIVE_OBJECTS as MAX_OBJECTS
    from household_observation import _directory
    if type(maximum_store_bytes) is not int or not 1<=maximum_store_bytes<=MAX_ARCHIVE_BYTES:
        raise ValueError('bounded state retention budget required')
    clock(now);root=Path(store);_directory(root)
    fd=os.open(root/'publication.lock',os.O_RDONLY|os.O_NOFOLLOW)
    try:
        try:fcntl.flock(fd,fcntl.LOCK_SH|fcntl.LOCK_NB)
        except BlockingIOError:
            return dict(schema='earthship-household-archive-health/v1',evaluated_at=now,
                        status='writer_active',sample_available=False,automatic_actuation=False)
        inventory=archive_inventory(root);used=sum(size for _,size in inventory)
        buckets={}
        for path,size in inventory:
            bucket=buckets.setdefault(path.parent.name,dict(objects=0,bytes=0))
            bucket['objects']+=1;bucket['bytes']+=size
        free=shutil.disk_usage(root).free
        return dict(schema='earthship-household-archive-health/v1',evaluated_at=now,
                    status='quota_exhausted' if used>=maximum_store_bytes or len(inventory)>=MAX_OBJECTS else 'within_quota',
                    sample_available=True,used_bytes=used,maximum_bytes=maximum_store_bytes,
                    remaining_bytes=max(0,maximum_store_bytes-used),used_objects=len(inventory),
                    maximum_objects=MAX_OBJECTS,remaining_objects=MAX_OBJECTS-len(inventory),
                    disk_free_bytes=free,disk_reserve_bytes=32*1024**2,
                    disk_reserve_available=free>=32*1024**2,buckets=buckets,
                    retention_qualification='dependency_aware_lifecycle_not_established',
                    automatic_actuation=False)
    finally:os.close(fd)


EXECUTION_REPORT_MAX_BYTES = 8 * 1024
EXECUTION_REPORT_MAX_NODES = 32


def attach_worker_execution(result, owner):
    """Observe the actual opportunity without changing its publication result.

    No acquisition, eligibility refresh, model calls or new persistence owner.
    The existing last-result writer supplies its own actual checked_at clock.
    """
    try:
        from .codec import canonical, identity
        from .forecast_graph import ForecastOpportunity
        if not isinstance(owner, ForecastOpportunity):
            raise ValueError('actual forecast opportunity required')
        references = {}
        for name in ('state_id', 'forecast_bundle_id', 'handoff_id', 'receipt_sha256', 'emission_sha256'):
            value = result.get(name)
            if value is not None:
                from .state_fields import DIGEST
                if not isinstance(value, str) or not DIGEST.fullmatch(value):
                    raise ValueError('original publication reference required')
                references[name] = value
        opportunity = owner.observations(maximum_nodes=EXECUTION_REPORT_MAX_NODES)
        report = dict(schema='earthship-worker-execution-observation/v1', status='observed',
            references=references, opportunity=opportunity, automatic_actuation=False)
        numerical = opportunity['numerical']
        # Label lengths are bounded by characters; account for encoded bytes too.
        # Keep all aggregate counts and explicitly reduce only node detail.
        while len(canonical(report)) + 96 > EXECUTION_REPORT_MAX_BYTES:
            if not numerical['nodes']:
                raise ValueError('bounded execution observation required')
            numerical['nodes'].pop()
            numerical['node_records_included'] = len(numerical['nodes'])
            numerical['node_details_truncated'] = True
        report['report_id'] = identity(report)
    except Exception as error:
        report = dict(schema='earthship-worker-execution-observation/v1',
            status='inspection_unavailable', reason=type(error).__name__[:128], automatic_actuation=False)
    return {**result, 'shared_execution_health': report}
