"""Bounded observational health, separate from prediction/effect qualification."""
from .state_storage import MAX_ARCHIVE_BYTES
from .state_contracts import validate_household_state
from .state_fields import clock

def audit_household_state(state,*,now,resource_observations=None):
    s=validate_household_state(state,now=now);t=clock(now);b=s['forecast']
    fields={k:{'age_seconds':None if f['observed_at'] is None else max(0,(t-clock(f['observed_at'])).total_seconds()),'available':f['status']=='available' and t<clock(f['valid_until']) and (t-clock(f['observed_at'])).total_seconds()<=f['max_age_seconds'],'source_ref':f['source_ref'],'hardware_epoch':f['hardware_epoch']} for k,f in s['snapshot']['fields'].items()}
    return dict(schema='earthship-household-state-health/v1',state_id=s['state_id'],snapshot_id=s['snapshot']['snapshot_id'],bundle_id=None if b is None else b['bundle_id'],
      evaluated_at=now,fields=fields,forecast_available=b is not None and t<clock(b['valid_until']),
      product_horizons_hours={} if b is None else {p['target']:(clock(p['horizon_end'])-clock(p['origin'])).total_seconds()/3600 for p in b['products']},
      resources=resource_observations or {'status':'not_measured'},scientific_performance='requires_matched_mature_outcomes',
      action_effect_qualification='separate_review_required',automatic_actuation=False)


def audit_state_archive(store, *, maximum_store_bytes, now, summarize_buckets=False, guard=lambda:None):
    """Observe the common quota under a nonblocking shared publication lock.

    No recovery, deletion, model calls, directory creation or clock changes.
    An active writer is reported separately from archive exhaustion.
    The worker can request fixed archive groups for its bounded checkpoint.
    The operator audit still reports each charged directory as before.
    """
    import os,fcntl,shutil
    from pathlib import Path
    from .weather_originals import _archive_entries,_ordinary_archive_metadata,archive_monitoring_scope,archive_monitoring_packed_groups
    from .state_archive_catalog import BUCKETS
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
        accounting_scope=archive_monitoring_scope(root)
        used=0;objects=0
        buckets={}
        if summarize_buckets:
            entries=((parent,size) for parent,_,size in _ordinary_archive_metadata(root,0,guard=guard))
        else:
            entries=((path.parent,size) for path,size in _archive_entries(root,0,guard=guard))
        for parent,size in entries:
            guard()
            used+=size;objects+=1
            name = parent.name
            if summarize_buckets:
                if parent == root:
                    name = 'root-checkpoints'
                elif not (parent.parent == root and name in BUCKETS) and name != 'standby-weather-blobs':
                    name = 'archive-custody'
            bucket = buckets.setdefault(name, dict(objects=0, bytes=0))
            bucket['objects'] += 1
            bucket['bytes'] += size
        if summarize_buckets:
            packed_groups=archive_monitoring_packed_groups(root,ordinary_objects=objects,guard=guard)
            buckets.update(packed_groups)
            objects+=sum(group['objects'] for group in packed_groups.values())
            used+=sum(group['bytes'] for group in packed_groups.values())
        bucket_scope = {'bucket_scope': 'archive_groups'} if summarize_buckets else {}
        free=shutil.disk_usage(root).free
        guard()
        return dict(schema='earthship-household-archive-health/v1',evaluated_at=now,
                    status='quota_exhausted' if used>=maximum_store_bytes or objects>=MAX_OBJECTS else 'within_quota',
                    sample_available=True,accounting_scope=accounting_scope,used_bytes=used,maximum_bytes=maximum_store_bytes,
                    remaining_bytes=max(0,maximum_store_bytes-used),used_objects=objects,
                    maximum_objects=MAX_OBJECTS,remaining_objects=MAX_OBJECTS-objects,
                    disk_free_bytes=free,disk_reserve_bytes=32*1024**2,
                    disk_reserve_available=free>=32*1024**2,buckets=buckets,
                    retention_qualification='dependency_aware_lifecycle_not_established',
                    automatic_actuation=False, **bucket_scope)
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


def worker_result_checkpoint(result, *, checked_at, maximum_bytes):
    """Keep the completion record within its existing metadata reservation."""
    from .codec import canonical, identity

    checkpoint = dict(result, checked_at=checked_at)
    if len(canonical(checkpoint)) <= maximum_bytes:
        return checkpoint

    original = checkpoint.get('shared_execution_health')
    if original is None or original.get('status') != 'observed':
        raise ValueError('bounded worker result required')
    opportunity = dict(original['opportunity'])
    numerical = dict(opportunity['numerical'])
    nodes = list(numerical['nodes'])
    numerical['nodes'] = nodes
    opportunity['numerical'] = numerical
    report = dict(original, opportunity=opportunity, source_report_id=original['report_id'])
    checkpoint['shared_execution_health'] = report

    # Drop only detailed node records. Keep the original aggregate, source
    # clocks and publication identities, and seal the resulting report.
    while nodes:
        nodes.pop()
        numerical['node_records_included'] = len(nodes)
        numerical['node_details_truncated'] = True
        report.pop('report_id')
        report['report_id'] = identity(report)
        if len(canonical(checkpoint)) <= maximum_bytes:
            return checkpoint
    raise ValueError('bounded worker result required')
