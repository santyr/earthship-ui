"""Read-only retention for the marker population captured at scan start."""
from pathlib import Path

from .codec import identity
from .state_archive_schedule import _candidate_batches, _candidate_names, _open_receipt_selection
from .state_retention_partitions import (
    FIELDS, MAX_PARTITIONS, compose_custody_partitions, plan_partitioned_retention,
)
from .state_storage import signature

# The largest reader allows 32,768 names. Leave room for a final partial batch.
PAGE_MARKERS = 1024


def inspect_candidate_inventory(*, owner_store, now, archive_policy=None,
                                receipt_selection=None, guard=lambda: None):
    """Freeze membership without locking out a concurrent forecast publisher.

    Later arrivals are counted separately. Any changed or lost member or
    dependency invalidates this walk. No raw receipts survive between batches.
    """
    owner = Path(owner_store)
    names, before, limit = _candidate_names(owner, archive_policy, guard)
    initial = {}
    for name in names:
        guard()
        path = owner / 'forecasts' / name
        initial[str(path)] = signature(path)
    if signature(owner / 'forecasts') != before:
        raise ValueError('candidate namespace changed while capturing membership')
    selection = None
    if receipt_selection is not None:
        _, selection = _open_receipt_selection(receipt_selection, owner)

    pages, physical, seen, fingerprints = [], {}, set(), {}
    rows, roots, pins = {}, [], []

    def flush():
        if len(pages) >= MAX_PARTITIONS:
            raise ValueError('candidate inventory partition budget exhausted')
        artifact = dict(schema='earthship-candidate-inventory-page/v1',
                        objects=list(rows.values()), roots={'pending_outcome': list(roots)},
                        original_bindings=list(pins))
        pages.append(dict(authority=f'candidates_{len(pages):03d}', artifact=artifact,
                          artifact_sha256=identity(artifact)))
        rows.clear()
        roots.clear()
        pins.clear()

    for proof in _candidate_batches(owner, names, selection, guard):
        guard()
        members = proof['resolved'].keys()
        batch_roots = proof['roots']['pending_outcome']
        if not members or len(members) != len(batch_roots) or seen.intersection(members):
            raise ValueError('unique candidate inventory members required')
        if roots and len(roots) + len(batch_roots) > PAGE_MARKERS:
            flush()
        seen.update(members)
        roots.extend(batch_roots)
        pins.append(proof['binding_id'])
        for node in proof['objects']:
            key = node['id']
            fingerprint = identity(node)
            if fingerprints.setdefault(key, fingerprint) != fingerprint:
                raise ValueError('shared inventory dependency differs')
            if 'path' in node:
                path = node['path']
                if physical.setdefault(path, (key, node['signature'])) != (key, node['signature']):
                    raise ValueError('candidate inventory file changed')
            rows[key] = {field: node[field] for field in FIELDS}
    if roots or not pages:
        flush()
    if seen != initial.keys() or any(physical[path][1] != sig for path, sig in initial.items()):
        raise ValueError('original candidate membership differs')

    composition = compose_custody_partitions(pages, guard=guard, partitioned_metadata=True)
    plan = plan_partitioned_retention(composition, now=now, guard=guard, partitioned_metadata=True)
    if (plan['collection_candidates'] or len(plan['retained']) != len(fingerprints)
            or plan['retained_bytes'] != composition['physical_bytes']):
        raise ValueError('incomplete candidate retention coverage')
    for path, (_, sig) in physical.items():
        guard()
        if signature(Path(path)) != sig:
            raise ValueError('candidate inventory dependency changed during inspection')
    if selection is not None:
        selection.verify()
    after, final, _ = _candidate_names(owner, archive_policy, guard)
    if before[:4] != final[:4] or not set(names).issubset(after):
        raise ValueError('candidate inventory lost original markers')
    arrivals = sorted(set(after).difference(names))
    packed = 0 if selection is None else len(selection._routes)
    report = dict(schema='earthship-candidate-inventory-retention/v1', assessed_at=now,
                  original_membership_id=identity(initial), markers=len(names),
                  receipt_selection_id=None if selection is None else selection.id,
                  packed=packed, loose=len(names)-packed, entry_limit=limit,
                  later_markers=len(arrivals), later_names_id=identity(arrivals),
                  partitions=len(pages), physical_files=len(physical),
                  composition_id=composition['composition_id'], plan_id=plan['plan_id'],
                  retained=len(plan['retained']), retained_bytes=plan['retained_bytes'],
                  collection_candidates=[], initial_membership_complete=True,
                  namespace_unchanged=before==final, global_consumer_roots_qualified=False,
                  numerical_replay_executed=False, execution_authorized=False, automatic_actuation=False)
    report['report_id'] = identity(report)
    guard()
    return report
