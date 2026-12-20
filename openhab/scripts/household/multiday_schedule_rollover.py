"""Prepare a bounded, original-bound rollover batch from a scheduler checkpoint."""
from datetime import timedelta
from hashlib import sha256
from pathlib import Path

from household_observation import _private_file
from household_ac_load_store import _immutable
from weather_learning.worker import collector_lock

from .codec import canonical, identity
from .multiday_schedule import (
    ARCHIVED_SCHEMA,
    ARCHIVE_PAGE_SCHEMA,
    HORIZONS,
    INDEX_NAME,
    MARKER,
    MAX_INDEX_BYTES,
    MAX_ORIGINS,
    SCHEMA as ACTIVE_SCHEMA,
    _archive_page_path,
    _next_outcome_requirement,
    _parse_index,
    _read_archive_page,
    _read_scheduled_origin,
    _save_index,
    _sync_index_directory,
)
from .state_fields import clock

SCHEMA = 'earthship-multiday-schedule-rollover-plan/v1'
MAX_BATCH = 64


def prepare_rollover(*, owner_store, index_sha256, assessed_at, max_origins,
                     receipt_selection=None, guard=lambda: None):
    """Select oldest completed originals and bind them to the exact index."""
    if type(max_origins) is not int or not 1 <= max_origins <= MAX_BATCH:
        raise ValueError('bounded completed-origin batch required')
    owner = Path(owner_store)
    if not owner.is_absolute() or owner.resolve() != owner:
        raise ValueError('resolved original candidate owner required')
    now = clock(assessed_at)
    index_path = owner / 'outcomes' / INDEX_NAME
    guard()
    snapshot = _private_file(index_path, MAX_INDEX_BYTES)
    raw, _ = snapshot
    if sha256(raw).hexdigest() != index_sha256:
        raise ValueError('pinned original candidate index required')
    index = _parse_index(raw)
    if canonical(index) != raw:
        raise ValueError('canonical original candidate index required')

    completed = []
    for key, ref in index['origins'].items():
        marker, origin, previous = _read_scheduled_origin(owner, key, ref, now, guard, receipt_selection)
        last_assessed = None if previous is None else clock(previous['score']['inputs']['assessed_at'])
        mature_at = origin + timedelta(hours=HORIZONS[-1], minutes=5)
        if (last_assessed is None or last_assessed < mature_at
                or _next_outcome_requirement(marker, origin, previous) is not None):
            continue
        completed.append((origin, key, dict(
            origin=origin.isoformat(), available_at=marker['available_at'],
            final_assessed_at=last_assessed.isoformat(), report_id=previous['report_id'],
            reference=ref,
        )))

    batch = sorted(completed)[:max_origins]
    if receipt_selection is not None:
        receipt_selection.verify()
    guard()
    if _private_file(index_path, MAX_INDEX_BYTES) != snapshot:
        raise ValueError('candidate index changed during rollover preparation')
    plan = dict(schema=SCHEMA, owner_store=str(owner), assessed_at=now.isoformat(),
                index_sha256=index_sha256, cursor=index['cursor'], active_origins=len(index['origins']),
                receipt_selection_id=None if receipt_selection is None else receipt_selection.id,
                completed_origins=len(completed), max_origins=max_origins,
                origins=[dict(retention_id=key, **row) for _, key, row in batch])
    plan['plan_id'] = identity(plan)
    if len(canonical(plan)) > MAX_INDEX_BYTES:
        raise ValueError('bounded completed-origin plan required')
    return plan


def verify_rollover(plan, *, receipt_selection=None, guard=lambda: None):
    """Refuse a stale or edited plan before any later activation."""
    repeated = prepare_rollover(owner_store=plan['owner_store'], index_sha256=plan['index_sha256'],
                                assessed_at=plan['assessed_at'], max_origins=plan['max_origins'],
                                receipt_selection=receipt_selection, guard=guard)
    if canonical(repeated) != canonical(plan):
        raise ValueError('original completed-origin rollover plan differs')


def _planned_entries(plan):
    if (plan.get('schema') != SCHEMA
            or plan.get('plan_id') != identity({key: value for key, value in plan.items() if key != 'plan_id'})
            or not isinstance(plan.get('origins'), list) or not 1 <= len(plan['origins']) <= MAX_BATCH):
        raise ValueError('sealed nonempty schedule rollover plan required')
    owner = Path(plan['owner_store'])
    if not owner.is_absolute() or owner.resolve() != owner:
        raise ValueError('resolved original candidate owner required')
    grouped = {}
    keys = set()
    for row in plan['origins']:
        ref = row['reference']
        marker_path = Path(ref['marker_path'])
        name = marker_path.name
        key = row['retention_id']
        shard = grouped.setdefault(name[:2], {})
        if (marker_path.parent != owner / 'forecasts' or not MARKER.fullmatch(name)
                or name in shard or key in keys):
            raise ValueError('unique original candidate marker required')
        keys.add(key)
        shard[name] = dict(retention_id=key, report_id=row['report_id'], reference=ref)
    return owner, grouped


def _switch_rollover(plan, *, reserve, guard, receipt_selection=None, restoring=False):
    owner, grouped = _planned_entries(plan)
    path = owner / 'outcomes' / INDEX_NAME
    guard()
    snapshot = _private_file(path, MAX_INDEX_BYTES)
    predecessor = sha256(snapshot[0]).hexdigest() == plan['index_sha256']
    selection_id = None if receipt_selection is None else receipt_selection.id
    if plan['receipt_selection_id'] != selection_id:
        raise ValueError('original rollover receipt selection differs')
    if not restoring and predecessor:
        # Reopen the originals before entering the scoring owner's critical
        # section. The locked read below must match this same checkpoint.
        verify_rollover(plan, receipt_selection=receipt_selection, guard=guard)
    if restoring:
        seen_at = clock(plan['assessed_at'])
        for row in plan['origins']:
            _, _, report = _read_scheduled_origin(owner, row['retention_id'], row['reference'],
                                                  seen_at, guard, receipt_selection)
            if report is None or report['report_id'] != row['report_id']:
                raise ValueError('original rollover return report differs')
    if receipt_selection is not None:
        receipt_selection.verify()

    guard()
    # Both existing owners can consume aggregate file and byte capacity.
    # Original verification above deliberately runs outside these locks.
    with collector_lock(owner / 'worker.lock'), collector_lock(path.parent / 'worker.lock'):
        if _private_file(path, MAX_INDEX_BYTES) != snapshot:
            raise ValueError('candidate index changed before rollover switch')
        index = _parse_index(snapshot[0])
        archive = index.get('archive', {})
        active = index['origins']
        pages = {}
        before, after = 0, 0
        for shard, rows in grouped.items():
            guard()
            pin = archive.get(shard)
            entries = {} if pin is None else _read_archive_page(owner, shard, pin)[1]
            pages[shard] = entries
            for name, row in rows.items():
                key, ref = row['retention_id'], row['reference']
                if active.get(key) == ref and name not in entries:
                    before += 1
                elif key not in active and entries.get(name) == row:
                    after += 1
                else:
                    raise ValueError('active and archived candidate ownership differs')

        count = len(plan['origins'])
        action = 'restored' if restoring else 'archived'
        if (restoring and before == count) or (not restoring and after == count):
            _sync_index_directory(path)
            return dict(status='already_' + action, origins=count)
        if (restoring and (after != count or len(active) + count > MAX_ORIGINS)
                or not restoring and (before != count or not predecessor)):
            raise ValueError('original rollover selection or active slot capacity changed')

        staged_pages = []
        for shard, rows in grouped.items():
            entries = pages[shard]
            for name, row in rows.items():
                key = row['retention_id']
                if restoring:
                    del entries[name]
                    active[key] = row['reference']
                else:
                    entries[name] = row
                    del active[key]
            if not entries:
                archive.pop(shard, None)
                continue
            raw = canonical(dict(schema=ARCHIVE_PAGE_SCHEMA, shard=shard, entries=entries))
            if len(raw) > MAX_INDEX_BYTES or len(entries) > MAX_ORIGINS:
                raise ValueError('bounded candidate archive page required')
            pin = sha256(raw).hexdigest()
            archive[shard] = pin
            staged_pages.append((shard, pin, raw))

        successor = dict(schema=ARCHIVED_SCHEMA if archive else ACTIVE_SCHEMA,
                         cursor=index['cursor'], origins=active)
        if archive:
            successor['archive'] = archive
        wire = canonical(successor)
        if len(wire) > MAX_INDEX_BYTES:
            raise ValueError('bounded candidate successor index required')
        guard()
        reserve(sum(len(page) for _, _, page in staged_pages) + len(wire) + 16384,
                entries=len(staged_pages) + 4)
        for shard, pin, raw in staged_pages:
            guard()
            _immutable(_archive_page_path(owner, pin), raw)
            _read_archive_page(owner, shard, pin)
        if _private_file(path, MAX_INDEX_BYTES) != snapshot:
            raise ValueError('candidate index changed during rollover switch')
        _save_index(path, successor, reserve=lambda size: reserve(size, entries=4), guard=guard)
        return dict(status=action, origins=count, index_sha256=sha256(wire).hexdigest())


def commit_rollover(plan, *, reserve, guard, receipt_selection=None):
    """Publish archived pages, then atomically select the successor index."""
    return _switch_rollover(plan, reserve=reserve, guard=guard, receipt_selection=receipt_selection)


def restore_rollover(plan, *, reserve, guard, receipt_selection=None):
    """Restore exactly this batch into the current checkpoint."""
    return _switch_rollover(plan, reserve=reserve, guard=guard,
                            receipt_selection=receipt_selection, restoring=True)
