from datetime import datetime, timezone

import pytest

from household.codec import canonical
from household.night_load_action_history import SCHEMA, import_night_load_owner_receipt, replay_night_load_owner_receipt
from household.state_history import HistoryStore
from household.weather_originals import encode_input_blob
from household.codec import loads


def receipt(conflicting=False):
    accepted = '2026-11-01T02:00:01+00:00'
    complete = '2026-11-01T02:00:03+00:00'
    request_id = 'override-switch:OFF:50:60'
    stamp = datetime.fromisoformat(complete).timestamp()

    def point(payload):
        return dict(persisted_at_ms=int(stamp*1000)+500, blob=loads(encode_input_blob(canonical(payload))))

    initial = dict(requestId=request_id, at=accepted, status='accepted', reason='legacy_override_switch',
                   identity='["2026-11-01T02:00:00+00:00",null,"OFF"]')
    final = {**initial, 'status': 'completed', 'updatedAt': complete}
    running = dict(requestId=request_id, status='running', reason='legacy_override_switch', command='OFF',
                   at='2026-11-01T02:00:02+00:00')
    terminal = {**running, 'status': 'completed', 'at': complete}
    if conflicting:
        terminal['requestId'] = 'override-switch:OFF:51:61'
    return dict(schema=SCHEMA, owner_source_sha256='1'*64,
                captured_at=datetime(2026, 11, 1, 2, 0, 4, tzinfo=timezone.utc).isoformat(), points={
                    'accepted': point(dict(version='night-load-request-ledger/v1', entries=[initial])),
                    'completed_request': point(dict(version='night-load-request-ledger/v1', entries=[final])),
                    'running': point(running), 'completed_result': point(terminal),
                })


def test_owner_report_keeps_physical_feedback_unqualified_and_recovers_partial_append(tmp_path, monkeypatch):
    store = HistoryStore(tmp_path / 'private-ledger')
    original = receipt()
    events = replay_night_load_owner_receipt(original)
    assert [event['event_kind'] for event in events] == ['request_observed', 'transport_accepted']
    assert all(event['confirmed_value'] is None and event['evidence_class'] == 'owner_report' for event in events)
    guard = lambda: None
    actual_append = store.append_action_event

    def interrupt_second(event, **options):
        if event['event_kind'] == 'transport_accepted':
            raise OSError('interrupted before second owner event')
        return actual_append(event, **options)

    with monkeypatch.context() as injected:
        injected.setattr(store, 'append_action_event', interrupt_second)
        with pytest.raises(OSError, match='interrupted'):
            import_night_load_owner_receipt(original, store=store, guard=guard)
    assert store.count() == 1
    assert import_night_load_owner_receipt(original, store=store, guard=guard) == tuple(
        item['event_id'] for item in events
    )
    assert store.count() == 2
    capsule, = store.action_sources.glob('*.json')
    assert capsule.read_bytes() == canonical(original)
    records = store.action_original_references(expected_history=store.references(), guard=guard)
    assert len(records) == 2 and {record['source_ref'] for record in records} == {capsule.stem}


def test_wrong_owner_result_request_fails_before_append(tmp_path):
    store = HistoryStore(tmp_path / 'private-ledger')
    with pytest.raises(ValueError, match='request identities differ'):
        import_night_load_owner_receipt(receipt(conflicting=True), store=store, guard=lambda: None)
    assert store.count() == 0
