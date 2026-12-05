import pytest

from household import state_history_catalog as catalog
from household.state_history import HistoryStore
from test_household_state_history import fact


def managers(tmp_path):
    root = tmp_path / 'catalog'
    root.mkdir(mode=0o700)
    old, active = HistoryStore(tmp_path / 'older'), HistoryStore(tmp_path / 'active')
    old.append_fact(fact())
    options = dict(max_segments=3, guard=lambda: None)
    initial = catalog.publish_history_catalog(root, active=old.directory, expected=None,
                                              previous_history=None, **options)
    transition = dict(active=active.directory, expected=initial, previous_history=old.references(), **options)
    return root, old, active, initial, options, transition


def test_membership_capacity_reports_actual_headroom_without_writes(tmp_path, monkeypatch):
    root, _, _, _, options, transition = managers(tmp_path)
    head = catalog.publish_history_catalog(root, **transition)
    with catalog.catalog_history_writer(root, **options) as writer:
        writer.append_facts([fact(at='2026-10-31T10:01:00Z')], guard=options['guard'])
        writer.references()
    membership = root / 'membership'
    page, = membership.iterdir()
    original = page.stat()
    monkeypatch.setattr(catalog, 'MAX_MEMBERSHIP_STORE_PAGES', 1)

    result = catalog.history_membership_capacity(root, **options)

    assert result['catalog_sha256'] == head
    assert result['membership'] == {
        'pages': 1, 'maximum_pages': 1, 'remaining_pages': 0,
        'bytes': original.st_size, 'maximum_bytes': catalog.MAX_MEMBERSHIP_STORE_BYTES,
        'remaining_bytes': catalog.MAX_MEMBERSHIP_STORE_BYTES - original.st_size,
    }
    assert result['filesystem']['reserve_bytes'] == catalog.HISTORY_DISK_RESERVE_BYTES
    assert page.stat() == original
    assert list(membership.iterdir()) == [page]


def test_membership_capacity_respects_the_writer_lock_and_rejects_foreign_entries(tmp_path):
    root, _, _, _, options, transition = managers(tmp_path)
    catalog.publish_history_catalog(root, **transition)
    with catalog.catalog_history_writer(root, **options) as writer:
        writer.references()
    with catalog._ledger_lock(root / 'checkpoints', exclusive=True, writable=False):
        with pytest.raises(ValueError, match='ledger busy'):
            catalog.history_membership_capacity(root, **options)
    foreign = root / 'membership' / 'foreign.json'
    foreign.write_bytes(b'foreign original')
    with pytest.raises(ValueError, match='unclassified'):
        catalog.history_membership_capacity(root, **options)
    assert foreign.read_bytes() == b'foreign original'
