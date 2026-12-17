import json

import pytest

from household.codec import identity
from household.feeder_action_history import (
    POINT_ITEMS, feeder_owner_capsule, import_feeder_owner_receipt, replay_feeder_owner_receipt,
)
from household.state_history import HistoryStore


ACCEPTED = '2026-12-04T21:03:20+00:00'
ACCEPTED_JDBC = '2026-12-04T21:03:20.015123+00:00'
RUNNING = '2026-12-04T21:03:21+00:00'
COMPLETE = '2026-12-04T21:03:25+00:00'
CAPTURED = '2026-12-05T21:08:00+00:00'
REQUEST_ID = 'test-feeder-request'


def points():
    def report(status, at, reason=None):
        return dict(requestId=REQUEST_ID, status=status, reason=reason or status, at=at)

    def ledger(entry):
        return dict(version='feeder-request-ledger/v1', entries=[entry])

    values = (
        (ACCEPTED_JDBC, ledger(report('accepted', ACCEPTED))),
        (RUNNING, report('running', RUNNING, 'pulse_started')),
        (COMPLETE, ledger(dict(report('complete', ACCEPTED), updatedAt=COMPLETE))),
        (COMPLETE, report('complete', COMPLETE)),
    )
    return {role: dict(item=item, time=at, value=json.dumps(value))
            for (role, item), (at, value) in zip(POINT_ITEMS.items(), values, strict=True)}


def capsule(data=None, *, captured=CAPTURED):
    return feeder_owner_capsule(points() if data is None else data, captured_at=captured,
                                owner_source_sha256='a' * 64)


def test_feeder_acceptance_is_idempotent_and_reopens_exact_originals(tmp_path):
    store = HistoryStore(tmp_path / 'ledger')
    receipt = capsule()
    ids = [import_feeder_owner_receipt(receipt, store=store, guard=lambda: None) for _ in range(2)]
    assert store.count() == 1 and ids[0] == ids[1]
    reopened = HistoryStore(store.directory, read_only=True)
    options = dict(keys=['goat_feeder/manual'], as_of=COMPLETE)
    assert reopened.read_as_known(**options, known_at=COMPLETE) == []
    retained, = reopened.read_as_known(**options, known_at=CAPTURED)
    assert retained['event_kind'] == 'transport_accepted'
    assert retained['request_id'] == REQUEST_ID
    assert retained['source_ref'] == identity(receipt)
    assert retained['event_at'] == ACCEPTED
    assert retained['received_at'] == ACCEPTED_JDBC
    assert retained['available_at'] == CAPTURED
    assert retained['confirmed_value'] is None and retained['requested_value'] is None
    assert reopened.action_original_references(expected_history=reopened.references(), guard=lambda: None) == [
        dict(ledger=str(store.directory), event_id=ids[0], source_ref=identity(receipt))
    ]


@pytest.mark.parametrize('role, field, value', [
    ('running_result', 'item', 'Unknown_Feeder'),
    ('running_result', 'time', ACCEPTED),
    ('completed_result', 'value', '{"requestId":"another-request","status":"complete","reason":"complete","at":"' + COMPLETE + '"}'),
    ('completed_request', 'value', '{"version":"feeder-request-ledger/v1","entries":[]}'),
    ('accepted_request', 'value', 'x' * 8193),
])
def test_feeder_refuses_uncorrelated_or_unbounded_originals(tmp_path, role, field, value):
    data = points()
    data[role][field] = value
    store = HistoryStore(tmp_path / 'ledger')
    with pytest.raises(ValueError):
        import_feeder_owner_receipt(capsule(data), store=store, guard=lambda: None)
    assert store.count() == 0


def test_feeder_refuses_future_capture_and_fabricated_feedback(tmp_path):
    with pytest.raises(ValueError, match='capture clocks'):
        replay_feeder_owner_receipt(capsule(captured=RUNNING))
    receipt = capsule()
    event = replay_feeder_owner_receipt(receipt)
    store = HistoryStore(tmp_path / 'ledger')
    for changes, message in (
        ({'confirmed_value': True}, 'physical action cannot be inferred'),
        ({'reason_code': 'changed'}, 'retained feeder action original differs'),
    ):
        altered = dict(event, **changes)
        del altered['event_id']
        altered['event_id'] = identity(altered)
        with pytest.raises(ValueError, match=message):
            store.append_action_event(altered, source_original=receipt)
    assert store.count() == 0
