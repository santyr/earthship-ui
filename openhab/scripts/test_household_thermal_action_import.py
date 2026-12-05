import pytest

from household import action_history, state_history_catalog as catalog
from household.codec import identity
from household.state_history import HistoryStore


EFFECTIVE = '2026-10-31T10:02:00+00:00'
RECEIVED = '2026-10-31T10:03:00+00:00'
CREATED = '2026-10-31T10:03:01+00:00'
CAPTURED = '2026-11-01T12:00:00+00:00'


def original(**changes):
    return dict(dict(event_id='original', idempotency_key='private-receipt',
                     effective_at=EFFECTIVE, received_at=RECEIVED, action='vent',
                     state='open', source='nostr_confirmed', confidence=1.0, interval_id=None,
                     note='private original text', supersedes=None, receipt_payload_digest='a' * 64,
                     receipt_received_at=RECEIVED, receipt_created_at=CREATED), **changes)


def ingest(row, store, **options):
    return action_history.import_thermal_journal_action(
        row, source_ref=identity(row), known_at=CAPTURED, store=store, guard=lambda: None, **options)


def test_confirmed_message_enters_history_only_as_an_operator_report(tmp_path):
    store = HistoryStore(tmp_path / 'ledger')
    row = original()
    event = ingest(row, store)
    assert ingest(row, store) == event
    assert store.count() == 1
    keys = ['thermal_journal/vent']
    assert store.read_as_known(keys=keys, as_of=EFFECTIVE, known_at=CREATED) == []
    retained, = store.read_as_known(keys=keys, as_of=EFFECTIVE, known_at=CAPTURED)
    assert retained['event_id'] == event
    assert retained['source_ref'] == identity(row)
    assert retained['source_sequence'] == row['event_id']
    assert retained['event_kind'] == 'operator_reported'
    assert retained['evidence_class'] == 'operator_report'
    assert retained['event_at'] == EFFECTIVE and retained['received_at'] == RECEIVED
    assert retained['available_at'] == CAPTURED
    assert retained['confirmed_value'] is None and retained['requested_value'] is None
    assert retained['episode_id'] is None and retained['request_id'] is None
    assert not {'note', 'idempotency_key', 'state'} & set(retained)


@pytest.mark.parametrize('changes', [
    {'source': 'model_inferred'}, {'source': 'historical_reconstruction'},
    {'source': 'photosensor'},
    {'receipt_received_at': EFFECTIVE}, {'receipt_created_at': EFFECTIVE},
    {'effective_at': CREATED},
    {'supersedes': 'missing-original'},
])
def test_unqualified_source_and_unbound_ordering_refuse_before_append(tmp_path, changes):
    store = HistoryStore(tmp_path / 'ledger')
    with pytest.raises(ValueError):
        ingest(original(**changes), store)
    assert store.count() == 0


def test_correction_requires_original_and_retains_both_rows(tmp_path):
    store = HistoryStore(tmp_path / 'ledger')
    row = original()
    parent_id = ingest(row, store)
    keys = ['thermal_journal/vent']
    parent, = store.read_as_known(keys=keys, as_of=EFFECTIVE, known_at=CAPTURED)
    row = original(event_id='corrected', state='closed', supersedes='original', source='manual_dm')
    with pytest.raises(ValueError, match='original journal action'):
        ingest(row, store, predecessor=dict(parent, source_sequence='other'))
    corrected_id = ingest(row, store, predecessor=parent)
    retained = store.read_as_known(keys=keys, as_of=EFFECTIVE, known_at=CAPTURED)
    assert len(retained) == 2
    assert next(event for event in retained if event['event_id'] == parent_id) == parent
    assert next(event for event in retained if event['event_id'] == corrected_id)['supersedes_event_id'] == parent_id


def test_exact_source_digest_and_confirmed_capture_clock_are_required(tmp_path):
    store = HistoryStore(tmp_path / 'ledger')
    row = original()
    with pytest.raises(ValueError, match='source identity'):
        action_history.import_thermal_journal_action(row, source_ref='0' * 64, known_at=CAPTURED,
                                                      store=store, guard=lambda: None)
    with pytest.raises(ValueError, match='clock'):
        action_history.import_thermal_journal_action(
            row, source_ref=identity(row), known_at=RECEIVED,
            store=store, guard=lambda: None)
    assert store.count() == 0


def test_catalog_preserves_report_and_correction_across_rollover(tmp_path):
    root = tmp_path / 'catalog'
    root.mkdir(mode=0o700)
    old, active = HistoryStore(tmp_path / 'older'), HistoryStore(tmp_path / 'active')
    options = dict(max_segments=3, guard=lambda: None)
    initial = catalog.publish_history_catalog(root, active=old.directory, expected=None,
                                              previous_history=None, **options)
    row = original()
    with catalog.catalog_history_writer(root, **options) as writer:
        parent_id = ingest(row, writer)
        assert writer.references() == old.references()
    with pytest.raises(ValueError, match='lease expired'):
        ingest(row, writer)

    keys = ['thermal_journal/vent']
    parent, = old.read_as_known(keys=keys, as_of=EFFECTIVE, known_at=CAPTURED)
    catalog.publish_history_catalog(root, active=active.directory, expected=initial,
                                    previous_history=old.references(), **options)
    correction = original(event_id='corrected', state='closed', supersedes='original')
    wrong_entity = dict(correction, action='kiva')
    with catalog.catalog_history_writer(root, **options) as writer:
        with pytest.raises(ValueError, match='correction must preserve'):
            ingest(wrong_entity, writer, predecessor=parent)
        assert ingest(row, writer) == parent_id
        checkpoint = writer.references()
        corrected_id = ingest(correction, writer, predecessor=parent)
        assert ingest(correction, writer, predecessor=parent) == corrected_id
        updated = writer.references()

    assert checkpoint['event_count'] == 1
    assert updated['event_count'] == 2
    assert old.count() == active.count() == 1
    query = dict(keys=keys, as_of=EFFECTIVE, known_at=CAPTURED, **options)
    assert catalog.read_history_checkpoint_as_known(root, checkpoint['event_watermark'], **query) == [parent]
    current = catalog.read_history_checkpoint_as_known(root, updated['event_watermark'], **query)
    assert {event['event_id'] for event in current} == {parent_id, corrected_id}
