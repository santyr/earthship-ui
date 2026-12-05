"""The exchange never erases a page, including after an interrupted return."""
import pytest

from household import state_history_catalog as history
from household import state_history_membership_rollover as rollover
from household.state_history import HistoryStore
from household.state_history_membership_pack import HistoryMembershipPack, write_membership_archive
from test_household_state_history import fact


def fixture(root):
    catalog = root/'catalog'
    catalog.mkdir(mode=0o700)
    older = HistoryStore(root/'older')
    older.append_fact(fact())
    active = HistoryStore(root/'active')
    guard = lambda: None
    options = dict(max_segments=3, guard=guard)
    previous = history.publish_history_catalog(
        catalog, active=older.directory, expected=None, previous_history=None, **options,
    )
    history.publish_history_catalog(
        catalog, active=active.directory, expected=previous, previous_history=older.references(), **options,
    )
    with history.catalog_history_writer(catalog, **options) as writer:
        writer.append_facts([fact(at='2026-10-31T10:01:00Z')], guard=guard)
        first = writer.references()['event_watermark']
    output = root/'archive'
    result = write_membership_archive(catalog, output=output, guard=guard)
    archive = HistoryMembershipPack(output, catalog=catalog, manifest_sha256=result['manifest_sha256'])
    journal = root/'journal'
    journal.mkdir(mode=0o700)
    return catalog, journal, archive, dict(verify_owner=guard, guard=guard), options, first


def test_packed_rollover_and_interrupted_return_preserve_both_originals(tmp_path):
    catalog, journal, archive, transaction, writer_options, first = fixture(tmp_path)
    active = catalog/'membership'
    (old_page,) = active.iterdir()
    original_bytes = old_page.read_bytes()
    archive_bytes = archive.storage_bytes(active, guard=transaction['guard'])
    intent = rollover.prepare(catalog, journal, archive, **transaction)
    assert rollover.activate(catalog, journal, archive, intent_sha256=intent, **transaction) == 'packed'
    assert not list(active.iterdir())
    assert archive.storage_bytes(active, guard=transaction['guard']) == archive_bytes + len(original_bytes)
    later = fact(at='2026-10-31T10:02:00Z')
    with history.catalog_history_writer(catalog, membership_pack=archive, **writer_options) as writer:
        assert writer.references()['event_watermark'] == first
        writer.append_facts([later], guard=transaction['guard'])
        second = writer.references()['event_watermark']
    later_pages = {p.name: p.read_bytes() for p in active.iterdir()}
    assert later_pages and second != first

    def interrupted(_phase):
        raise RuntimeError('stopped after exchange')

    with pytest.raises(RuntimeError, match='stopped'):
        rollover.return_to_loose(catalog, journal, archive, intent_sha256=intent, hook=interrupted, **transaction)
    assert rollover.return_to_loose(catalog, journal, archive, intent_sha256=intent, **transaction) == 'loose'
    assert (active/old_page.name).read_bytes() == original_bytes
    assert all((active/name).read_bytes() == body for name, body in later_pages.items())
    assert all((catalog/'standby-membership'/name).read_bytes() == body for name, body in later_pages.items())
    with history.catalog_history_writer(catalog, **writer_options) as writer:
        assert writer.references()['event_watermark'] == second


def test_interrupted_activation_can_return_without_discarding_standby(tmp_path):
    catalog, journal, archive, transaction, writer_options, first = fixture(tmp_path)

    def interrupted(_phase):
        raise RuntimeError('stopped after exchange')

    intent = rollover.prepare(catalog, journal, archive, **transaction)
    with pytest.raises(RuntimeError, match='stopped'):
        rollover.activate(catalog, journal, archive, intent_sha256=intent, hook=interrupted, **transaction)
    assert not (journal/'packed.json').exists()
    assert rollover.return_to_loose(catalog, journal, archive, intent_sha256=intent, **transaction) == 'loose'
    with history.catalog_history_writer(catalog, **writer_options) as writer:
        assert writer.references()['event_watermark'] == first


def test_refuses_exchange_when_the_live_writer_advanced_after_preparation(tmp_path):
    catalog, journal, archive, transaction, writer_options, _ = fixture(tmp_path)
    intent = rollover.prepare(catalog, journal, archive, **transaction)
    with history.catalog_history_writer(catalog, **writer_options) as writer:
        writer.append_facts([fact(at='2026-10-31T10:02:00Z')], guard=transaction['guard'])
        writer.references()
    with pytest.raises(ValueError, match='preimages changed'):
        rollover.activate(catalog, journal, archive, intent_sha256=intent, **transaction)
    assert list((catalog/'membership').iterdir())
    assert not (journal/'packed.json').exists()


def test_capacity_audit_matches_packed_writer_and_refuses_unbound_standby(tmp_path):
    catalog, journal, archive, transaction, options, _ = fixture(tmp_path)
    initial = history.history_membership_capacity(catalog, **options)['membership']
    assert initial['pages'] == 1 and initial['packed_bytes'] == initial['standby_bytes'] == 0
    intent = rollover.prepare(catalog, journal, archive, **transaction)
    assert rollover.activate(catalog, journal, archive, intent_sha256=intent, **transaction) == 'packed'
    with pytest.raises(ValueError, match='requires the pinned'):
        history.history_membership_capacity(catalog, **options)
    charged = archive.storage_bytes(catalog/'membership', guard=options['guard'])
    report = history.history_membership_capacity(catalog, **options, membership_pack=archive)['membership']
    assert report['pages'] == 0
    assert report['standby_bytes'] == initial['loose_bytes']
    assert report['charged_bytes'] == charged == report['packed_bytes'] + report['standby_bytes']
    assert report['remaining_bytes'] + charged == report['maximum_bytes']


def test_return_recovery_preserves_new_loose_pages_after_the_exchange(tmp_path):
    catalog, journal, archive, transaction, options, _ = fixture(tmp_path)
    intent = rollover.prepare(catalog, journal, archive, **transaction)
    rollover.activate(catalog, journal, archive, intent_sha256=intent, **transaction)

    def interrupt(_phase):
        raise OSError('return journal interrupted')

    with pytest.raises(OSError, match='interrupted'):
        rollover.return_to_loose(catalog, journal, archive, intent_sha256=intent, hook=interrupt, **transaction)
    with history.catalog_history_writer(catalog, **options) as writer:
        writer.append_facts([fact(at='2026-10-31T10:03:00Z')], guard=options['guard'])
        newest = writer.references()
    pages = {path.name: path.read_bytes() for path in (catalog/'membership').iterdir()}
    assert rollover.return_to_loose(catalog, journal, archive, intent_sha256=intent, **transaction) == 'loose'
    assert {path.name: path.read_bytes() for path in (catalog/'membership').iterdir()} == pages
    with history.catalog_history_writer(catalog, **options) as writer:
        assert writer.references() == newest


def test_interrupted_prepare_reuses_verified_partial_standby(tmp_path, monkeypatch):
    catalog, journal, archive, transaction, options, _ = fixture(tmp_path)
    with history.catalog_history_writer(catalog, **options) as writer:
        writer.append_facts([fact(at='2026-10-31T10:02:00Z'), fact(at='2026-10-31T10:03:00Z')],
                            guard=options['guard'])
        checkpoint = writer.references()
    active = catalog/'membership'
    standby = catalog/'standby-membership'
    before = {path.name: path.read_bytes() for path in active.iterdir()}
    original_write = rollover._write_new

    def refuse_second(path, raw):
        if path.parent == standby and any(standby.iterdir()):
            raise OSError('partial standby copy stopped')
        return original_write(path, raw)

    with monkeypatch.context() as injected:
        injected.setattr(rollover, '_write_new', refuse_second)
        with pytest.raises(OSError, match='partial standby'):
            rollover.prepare(catalog, journal, archive, **transaction)
    assert not (journal/'intent.json').exists()
    (saved,) = standby.iterdir()
    exact = saved.stat()
    assert {path.name: path.read_bytes() for path in active.iterdir()} == before
    intent = rollover.prepare(catalog, journal, archive, **transaction)
    assert saved.stat() == exact
    assert rollover.activate(catalog, journal, archive, intent_sha256=intent, **transaction) == 'packed'
    with history.catalog_history_writer(catalog, membership_pack=archive, **options) as writer:
        assert writer.references() == checkpoint


def test_standby_charges_every_file_with_batched_guard_checks(tmp_path):
    catalog = tmp_path/'catalog'
    standby = catalog/'standby-membership'
    catalog.mkdir(mode=0o700)
    standby.mkdir(mode=0o700)
    total = 0
    for index in range(70):
        raw = str(index).encode()
        rollover._write_new(standby/(rollover.sha256(raw).hexdigest()+'.json'), raw)
        total += len(raw)
    calls = []

    assert rollover.standby_bytes(catalog, guard=lambda: calls.append(True)) == total
    assert len(calls) == 4

    def change_at_final_check():
        calls.append(True)
        if len(calls) == 8:
            raw = b'late'
            rollover._write_new(standby/(rollover.sha256(raw).hexdigest()+'.json'), raw)

    with pytest.raises(ValueError, match='standby changed'):
        rollover.standby_bytes(catalog, guard=change_at_final_check)
