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
    assert retained['source_ref'] == identity(dict(schema='earthship-thermal-action-original/v1',
                                                   record=row, record_sha256=identity(row),
                                                   captured_at=CAPTURED))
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


def test_original_bytes_and_capture_clock_survive_with_the_ledger(tmp_path):
    root = tmp_path / 'catalog'
    root.mkdir(mode=0o700)
    store = HistoryStore(tmp_path / 'ledger')
    options = dict(max_segments=3, guard=lambda: None)
    catalog.publish_history_catalog(root, active=store.directory, expected=None,
                                    previous_history=None, **options)
    source = original()
    with catalog.catalog_history_writer(root, **options) as writer:
        event_id = ingest(source, writer)

    from household.codec import loads
    from household.state_history_retention import capture_history_retention
    event = loads((store.originals / (event_id + '.json')).read_bytes())
    path = store.directory / 'action-originals' / (event['source_ref'] + '.json')
    raw = path.read_bytes()
    capsule = loads(raw)
    assert capsule['record'] == source
    assert capsule['record_sha256'] == identity(source)
    assert capsule['captured_at'] == CAPTURED
    assert identity(capsule) == event['source_ref']
    assert path.stat().st_mode & 0o777 == 0o600
    assert capture_history_retention(root, watermarks=set(), **options)['action_originals'] == [
        dict(ledger=str(store.directory), event_id=event_id, source_ref=event['source_ref']),
    ]
    assert store.capacity_status(guard=lambda: None)['originals']['bytes'] == (
        len(raw) + (store.originals / (event_id + '.json')).stat().st_size
    )
    path.write_bytes(raw.replace(b'private original text', b'altered original text'))
    with pytest.raises(ValueError, match='action original'):
        capture_history_retention(root, watermarks=set(), **options)
    with pytest.raises(ValueError, match='action original'):
        ingest(source, store)
    assert path.read_bytes() != raw


def test_source_survives_interruption_before_the_action_link(tmp_path, monkeypatch):
    store = HistoryStore(tmp_path / 'ledger')
    retained = store._retain_original
    source = original()

    def interrupted(path, raw):
        if path.parent == store.originals:
            raise TimeoutError('action link interrupted')
        retained(path, raw)

    monkeypatch.setattr(store, '_retain_original', interrupted)
    with pytest.raises(TimeoutError, match='action link interrupted'):
        ingest(source, store)
    paths = list((store.directory / 'action-originals').glob('*.json'))
    assert len(paths) == 1 and store.count() == 0
    before = paths[0].read_bytes(), paths[0].stat().st_ino
    monkeypatch.setattr(store, '_retain_original', retained)
    ingest(source, store)
    assert store.count() == 1
    assert before == (paths[0].read_bytes(), paths[0].stat().st_ino)


def test_catalog_original_batch_validates_before_writing_and_replays(tmp_path):
    root = tmp_path/'catalog'
    root.mkdir(mode=0o700)
    active = HistoryStore(tmp_path/'active')
    options = dict(max_segments=3, guard=lambda: None)
    catalog.publish_history_catalog(root, active=active.directory, expected=None,
                                    previous_history=None, **options)

    def pair(row):
        source = dict(schema='earthship-thermal-action-original/v1', record=row,
                      record_sha256=identity(row), captured_at=CAPTURED)
        return action_history._thermal_journal_event(source, None), source

    first = pair(original())
    second = pair(original(event_id='another', idempotency_key='another-receipt'))
    with catalog.catalog_history_writer(root, **options) as writer:
        with pytest.raises(ValueError, match='retained thermal action original'):
            writer.append_action_originals([first, (second[0], {})], guard=options['guard'])
        assert active.count() == 0
        with pytest.raises(ValueError, match='unique action event'):
            writer.append_action_originals([first, first], guard=options['guard'])
        assert active.count() == 0
        expected = (first[0]['event_id'], second[0]['event_id'])
        assert writer.append_action_originals([first, second], guard=options['guard']) == expected
        checkpoint = writer.references()
        assert writer.append_action_originals([first, second], guard=options['guard']) == expected
        assert writer.references() == checkpoint and active.count() == 2
