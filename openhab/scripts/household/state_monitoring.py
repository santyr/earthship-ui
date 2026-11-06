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
