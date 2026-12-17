"""Bounded observational health, separate from prediction/effect qualification."""
from .state_storage import MAX_ARCHIVE_BYTES
from .state_contracts import validate_household_state
from .state_fields import clock

def audit_household_state(state,*,now,resource_observations=None):
    s=validate_household_state(state,now=now);t=clock(now);b=s['forecast']
    fields = {}
    for key, field in s['snapshot']['fields'].items():
        observed = field['observed_at']
        fields[key] = dict(age_seconds=None if observed is None else max(0,(t-clock(observed)).total_seconds()),
                           available=_field_status(field,t)=='available',source_ref=field['source_ref'],
                           hardware_epoch=field['hardware_epoch'])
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


def _product_health(bundle, evaluated, *, applicability):
    """Preserve the complete semantic key, even when targets repeat."""
    if bundle is None:
        return []
    keys = ('product_id', 'target', 'entity_id', 'physical_scope', 'unit',
            'scenario_id', 'model_id', 'feature_set_id', 'configuration_id',
            'input_snapshot_id', 'origin', 'available_at', 'valid_until',
            'horizon_end', 'quality', 'reason')
    rows = []
    for product in bundle['products']:
        row = {key: product[key] for key in keys}
        rule = applicability.get(product['target'], {'available':True, 'reason':None})
        if type(rule.get('available')) is not bool:
            raise ValueError('explicit product applicability required')
        row['applicable'] = rule['available']
        row['applicability_reason'] = rule.get('reason')
        row['available'] = (row['applicable'] and product['quality'] != 'unavailable'
                            and clock(product['available_at']) <= evaluated
                            < min(clock(product['valid_until']), clock(bundle['valid_until'])))
        row['horizon_hours'] = (clock(product['horizon_end']) - clock(product['origin'])).total_seconds()/3600
        rows.append(row)
    return rows


def _changes(previous, current):
    """Distinguish missing sources and withdrawn products from identity changes."""
    left, right = (s['snapshot']['fields'] for s in (previous, current))
    def indexed(state):
        return {tuple(p[k] for k in ('target','entity_id','physical_scope','unit')):p
                for p in (state['forecast'] or {}).get('products', [])}
    before, after = indexed(previous), indexed(current)
    changes = []
    for key in sorted(before.keys() & after.keys(), key=repr):
        changed = [k for k in ('model_id','feature_set_id','configuration_id','quality','scenario_id')
                   if before[key][k] != after[key][k]]
        if changed:
            changes.append(dict(previous=before[key]['product_id'], current=after[key]['product_id'],
                                changed=changed))
    return dict(fields_removed=sorted(left.keys()-right.keys()), fields_added=sorted(right.keys()-left.keys()),
                epoch_changes={k:diff for k in sorted(left.keys() & right.keys())
                               if (diff := [e for e in ('source_epoch','hardware_epoch','mapping_epoch')
                                            if left[k][e] != right[k][e]])},
                products_removed=sorted(before[k]['product_id'] for k in before.keys()-after.keys()),
                products_added=sorted(after[k]['product_id'] for k in after.keys()-before.keys()),
                product_changes=changes)


def confirmed_health(store, *, now, guard, retained_id=None):
    """Verify at most two adjacent publications. Never repair or emit a marker."""
    from pathlib import Path
    from .state_confirmation import read_confirmed_state
    from .state_storage import read_private_file
    from .state_contracts import MAX_STATE_BYTES
    from .codec import loads, canonical
    root = Path(store)
    pointer = root/'current.json'
    original = None
    state_id = retained_id
    if retained_id is None:
        original = read_private_file(pointer, MAX_STATE_BYTES)
        state_id = loads(original[0])['state_id']
    marker, state = read_confirmed_state(root, state_id, guard=guard)
    evaluated = clock(now)
    if (original is not None and canonical(state) != original[0]) or clock(marker['confirmed_at']) > evaluated:
        raise ValueError('current confirmation bytes or time differ')
    report = audit_household_state(state, now=now)
    published = clock(state['published_at'])
    for key, field in state['snapshot']['fields'].items():
        details = report['fields'][key]
        details.update({k:field[k] for k in ('observed_at','received_at','available_at','valid_until',
                                             'max_age_seconds','source_epoch','mapping_epoch','reason')})
        details.update(at_publication=_field_status(field,published), at_evaluation=_field_status(field,evaluated))
    products = _product_health(state['forecast'], evaluated,
                               applicability=state['applicability'].get('products', {}))
    previous_id = state['previous_state_id']
    comparison = None
    if previous_id is not None:
        prior_marker, prior = read_confirmed_state(root, previous_id, guard=guard)
        if (prior['generation_sequence']+1 != state['generation_sequence']
                or clock(prior_marker['confirmed_at']) > clock(state['published_at'])):
            raise ValueError('publication sequence or clock differs')
        comparison = _changes(prior, state)
    elif state['generation_sequence'] != 1:
        raise ValueError('missing predecessor identity')
    guard()
    if original is not None and read_private_file(pointer, MAX_STATE_BYTES) != original:
        raise ValueError('selected state changed during health inspection')
    # Horizon summaries keyed by target lose distinct entities. Use the full rows.
    del report['product_horizons_hours']
    return dict(report, schema='earthship-confirmed-publication-health/v1',
                selection='current' if original is not None else 'retained',
                original_forecast_deadline=None if state['forecast'] is None else state['forecast']['valid_until'],
                previous_state_id=previous_id, confirmation_id=marker['confirmation_id'],
                producer_revision=state['producer_revision'], generation=state['generation_sequence'],
                published_at=state['published_at'], confirmed_at=marker['confirmed_at'],
                products=products, changes=comparison, current_products=sum(p['available'] for p in products),
                unavailable_fields=sum(not f['available'] for f in report['fields'].values()),
                model_actuation_authority='none')


def _field_status(field, when):
    if field['status'] != 'available':
        return 'unavailable'
    if when < clock(field['available_at']):
        return 'not_yet_available'
    if when >= clock(field['valid_until']):
        return 'expired'
    if (when-clock(field['observed_at'])).total_seconds() > field['max_age_seconds']:
        return 'age_exceeded'
    return 'available'
