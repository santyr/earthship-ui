"""Read-only custody of history referenced by retained household states."""

from .codec import identity
from .state_history import HistoryStore, _digest
from .state_history_catalog import (
    CHECKPOINT_SCHEMA, MAX_MEMBERSHIP_STORE_PAGES, _checkpoint_generation, _checkpoint_segments, _directory,
    _membership_page, _read_selection, open_history_catalog,
)
from .state_storage import MAX_OBJECTS


MAX_PROTECTED_LEDGERS = 32


def capture_history_retention(root, *, watermarks, max_segments, guard, membership_pack=None):
    """Bind retained states and the current catalog to their external dependencies."""
    if (not isinstance(watermarks, (set, frozenset))
            or len(watermarks) > MAX_OBJECTS or any(not _digest(pin) for pin in watermarks)):
        raise ValueError('bounded history checkpoint roots required')
    root = _directory(root)
    generations, ledgers, page_counts, fenced = {}, {}, {}, set()
    action_originals = []

    def ledger(directory):
        if directory not in ledgers:
            if len(ledgers) >= MAX_PROTECTED_LEDGERS:
                raise ValueError('history retention ledger bound exhausted')
            reader = HistoryStore(directory, read_only=True)
            refs, ids = reader.checkpoint_membership(guard=guard)
            actions = reader.action_original_references(expected_history=refs, guard=guard)
            if len(action_originals) + len(actions) > MAX_OBJECTS:
                raise ValueError('history retention action original bound exhausted')
            action_originals.extend(actions)
            ledgers[directory] = refs, frozenset(ids)
        return ledgers[directory]

    def generation(digest, value=None):
        while digest is not None and digest not in generations:
            guard()
            if len(generations) >= MAX_OBJECTS:
                raise ValueError('history retention generation bound exhausted')
            saved = _read_selection(root, digest, max_segments) if value is None else value
            generations[digest] = saved
            ledger(saved['active'])
            for row in saved['retained']:
                if ledger(row['directory'])[0] != row['history']:
                    raise ValueError('retained history reference differs during retention')
            if _checkpoint_generation(root, digest):
                fenced.add(digest)
            parent = saved['previous']
            if parent is None:
                if saved['retained']:
                    raise ValueError('history generation ancestry differs during retention')
                break
            parent_value = generations.get(parent)
            if parent_value is None:
                parent_value = _read_selection(root, parent, max_segments)
            if (not saved['retained'] or saved['retained'][:-1] != parent_value['retained']
                    or saved['retained'][-1]['directory'] != parent_value['active']):
                raise ValueError('history generation ancestry differs during retention')
            digest, value = parent, parent_value

    with open_history_catalog(root, max_segments=max_segments, guard=guard) as (head, current):
        generation(head, current)
        for watermark in sorted(watermarks):
            guard()
            checkpoint, segments = _checkpoint_segments(root, watermark, max_segments, guard)
            digest = checkpoint['catalog_sha256']
            generation(digest)
            active = segments[-1]['directory']
            current_refs, current_members = ledger(active)
            expected = checkpoint['active_history']
            if checkpoint['schema'] != CHECKPOINT_SCHEMA:
                if current_refs != expected:
                    raise ValueError('legacy history checkpoint differs during retention')
                continue
            if digest not in fenced:
                raise ValueError('history checkpoint generation evidence required')
            directory = _directory(root / 'membership')
            count = 0
            pages = checkpoint['pages'].items()
            if membership_pack is not None:
                pages = sorted(pages, key=lambda item: item[1])
            for prefix, page in pages:
                key = active, prefix, page
                if key not in page_counts:
                    guard()
                    if len(page_counts) >= MAX_MEMBERSHIP_STORE_PAGES:
                        raise ValueError('history retention membership page bound exhausted')
                    members = _membership_page(directory, prefix, page, membership_pack=membership_pack)
                    if any(member not in current_members for member in members):
                        raise ValueError('history checkpoint original missing during retention')
                    page_counts[key] = len(members)
                count += page_counts[key]
            if count != expected['event_count']:
                raise ValueError('history checkpoint membership count differs during retention')
        guard()
        proof = dict(schema='earthship-household-history-retention/v1', history_catalog=str(root),
                     active_generation=head, generations=sorted(generations),
                     checkpoint_generations=sorted(fenced), checkpoints=sorted(watermarks),
                     membership_pages=sorted({page for _, _, page in page_counts}),
                     ledger_directories=sorted(ledgers), collection_authorized=False,
                     automatic_actuation=False)
        if action_originals:
            proof['action_originals'] = sorted(action_originals, key=lambda ref: (ref['ledger'], ref['event_id']))
        return dict(proof, proof_id=identity(proof))
