"""Bounded original-namespace delta planning, without custody or collection.

An unchanged signature is only a candidate for reusing separately qualified
immutable evidence. This module neither reads data files nor promotes a dated
inventory to a current catalog. Callers still need the existing owner/reader
leases, original-byte binding, parser qualification and final namespace sweep.
"""
from hashlib import sha256
from .codec import canonical, identity
from .state_archive_scan import _index
from .state_archive_catalog import MAX_FILE, MAX_CATALOG_OBJECTS

PAGED_FULL_COPY_PLAN = 'earthship-shared-archive-paged-full-copy-plan/v1'
_NO_AUTHORITY = dict.fromkeys((
    'original_bytes_validated', 'reused_rows_qualified',
    'current_namespace_revalidated', 'consumer_roots_qualified',
    'missing_originals_retirement_authorized', 'collection_authorized',
    'execution_authorized', 'automatic_actuation'), False)


def _full_copy_fields(index):
    return dict(schema=PAGED_FULL_COPY_PLAN, store=index['store'],
                current_index_id=index['index_id'],
                current_sha256=index.manifest_sha256,
                current_declared_bytes=index['total_bytes'],
                first_position=0, stop_position=len(index['files']),
                **_NO_AUTHORITY)


def plan_full_paged_copy(index):
    """Select the complete pinned index by position without a reuse baseline."""
    from .state_archive_index_pages import validated_index
    fields = _full_copy_fields(validated_index(index))
    return dict(fields, plan_id=identity(fields))


def validate_full_copy_plan(delta, index, anchor, *, paged):
    if paged and delta.get('schema') == PAGED_FULL_COPY_PLAN:
        expected = _full_copy_fields(index)
        if (canonical(delta) != canonical(dict(expected, plan_id=identity(expected))) or
                expected['current_sha256'] != anchor['source_index_sha256']):
            raise ValueError('same pinned complete paged full-copy plan required')
        return
    schema = 'earthship-shared-archive-capture-delta-plan/v2' if paged else 'earthship-shared-archive-capture-delta-plan/v1'
    if (delta.get('schema') != schema or
            delta.get('plan_id') != identity({k:v for k,v in delta.items() if k!='plan_id'}) or
            delta['store'] != index['store'] or
            delta['current_index_id'] != index['index_id'] or
            delta['current_sha256'] != anchor['source_index_sha256'] or
            delta['current_declared_bytes'] != index['total_bytes'] or
            delta['reuse_candidate_paths'] != [] or
            delta['reread_paths'] != sorted(r['path'] for r in index['files']) or
            delta['reread_paths'] != sorted(set(delta['added_paths']) | set(delta['changed_paths'])) or
            any(delta[k] is not False for k in _NO_AUTHORITY)):
        raise ValueError('same pinned all-reread delta required')


def plan_capture_delta(baseline, *, baseline_sha256, current, current_sha256,
                       guard=lambda: None):
    """Compare complete original indexes; never compare copied inode identities."""
    return _plan_capture_delta(baseline,baseline_sha256=baseline_sha256,
        current=current,current_sha256=current_sha256,guard=guard)


def plan_paged_capture_delta(baseline,*,baseline_sha256,current,current_sha256,
                             guard=lambda:None):
    """Actual v2 index views keep their manifest identities, never legacy IDs."""
    from .state_archive_index_pages import validated_index
    validated_index(current)
    return _plan_capture_delta(baseline,baseline_sha256=baseline_sha256,
        current=current,current_sha256=current_sha256,guard=guard,paged=True)


def _plan_capture_delta(baseline,*,baseline_sha256,current,current_sha256,guard,paged=False):
    views=[]
    def frozen(value, pin):
        if paged:
            from .state_archive_index_pages import PagedCaptureIndex,validated_index
            if type(value)is PagedCaptureIndex:
                validated_index(value)
                if value.manifest_sha256!=pin:
                    raise ValueError('same pinned paged source index required')
                views.append(value)
                return value
        raw = canonical(value)
        if len(raw) > MAX_FILE or sha256(raw).hexdigest() != pin:
            raise ValueError('same pinned original archive index required')
        return _index(value, parser_root=value['parser_root'])
    try:
        before = frozen(baseline, baseline_sha256)
        after = frozen(current, current_sha256)
        if before['store'] != after['store']:
            raise ValueError('same literal ORIGINAL archive namespace required')
        old = {row['path']: row for row in before['files']}
        new = {row['path']: row for row in after['files']}
        reuse = []; changed = []; added = []; removed = []; unchanged_bytes = 0
        # Parser source paths/signatures are part of the declared source
        # authority. Identical module bytes in another namespace are not an
        # implicit permission to reuse decoder output across releases.
        same_parser = (before['parser_root'] == after['parser_root'] and
                       before['parser_sources'] == after['parser_sources'])
        for name, row in new.items():
            guard()
            if name not in old:
                added.append(name)
            elif row != old[name]:
                changed.append(name)
            elif same_parser:
                reuse.append(name); unchanged_bytes += row['signature'][5]
            else:
                changed.append(name)
        for name in old:
            guard()
            if name not in new: removed.append(name)
        if (len(reuse) + len(changed) + len(added) != len(new) or
                len(reuse) + len(changed) + len(removed) != len(old) or
                len(new) > MAX_CATALOG_OBJECTS):
            raise ValueError('exact complete original archive delta required')
        for view in views:view.revalidate_metadata()
        result = dict(schema='earthship-shared-archive-capture-delta-plan/v2'if paged else 'earthship-shared-archive-capture-delta-plan/v1',
            store=after['store'], baseline_index_id=before['index_id'],
            baseline_sha256=baseline_sha256, current_index_id=after['index_id'],
            current_sha256=current_sha256, same_parser_authority=same_parser,
            reuse_candidate_paths=sorted(reuse), reread_paths=sorted(changed + added),
            changed_paths=sorted(changed), added_paths=sorted(added),
            missing_original_paths=sorted(removed), unchanged_original_bytes=unchanged_bytes,
            current_declared_bytes=after['total_bytes'],
            directory_signatures_changed=before['directories'] != after['directories'],
            original_bytes_validated=False, reused_rows_qualified=False,
            current_namespace_revalidated=False, consumer_roots_qualified=False,
            missing_originals_retirement_authorized=False, collection_authorized=False,
            execution_authorized=False, automatic_actuation=False)
        result['plan_id'] = identity(result)
        if len(canonical(result)) > MAX_FILE:
            raise ValueError('bounded archive delta plan required')
        return result
    except (KeyError, TypeError, AttributeError, IndexError) as error:
        raise ValueError('malformed original archive delta indexes') from error
