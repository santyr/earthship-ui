from datetime import datetime, timedelta, timezone
import json

import pytest
from weather_learning.contracts import identity
from weather_learning.operations import INGEST_SCHEMA
import audit_weather_acquisition as audit


@pytest.fixture
def example(tmp_path, monkeypatch):
    now = datetime(2026, 12, 21, tzinfo=timezone.utc)
    stamp = lambda hours: (now + timedelta(hours=hours)).isoformat()
    source = dict(snapshot_sha256='d'*64, run_id='run', initialized_at=stamp(-9),
                  ingestion_completed_at=stamp(-4))
    value = dict(schema=INGEST_SCHEMA, provider='weathernext3', automatic_actuation=False,
                 status='ARCHIVED', generated_at=stamp(-1), valid_until=stamp(1),
                 source_sha256='d'*64, initialized_at=stamp(-9), source_available_at=stamp(-4),
                 run_id='run', accounting=dict(request_basis=audit.BASIS, requests=6, response_bytes=23))
    profiles = dict(extended=dict(source=source, status='AVAILABLE'),
                    nearTerm=dict(source=dict(source, snapshot_sha256='b'*64), status='AVAILABLE'))
    weather = dict(detail=dict(profiles=profiles), parent_ids=['b'*64, 'd'*64])
    state = dict(state_id='1'*64, forecast=dict(bundle_id='a'*64, origin=stamp(-2),
                 valid_until=stamp(-1), weather=weather))
    pointer = tmp_path/'current.json'
    pointer.write_bytes(audit.canonical(state))
    pointer.chmod(0o600)
    monkeypatch.setattr(audit, 'read_confirmed_state',
                        lambda *args, **kw: (dict(confirmed_at=stamp(-2)), state))
    path = tmp_path/'ingest-status.json'

    def run(sealed=True):
        report = dict(value, report_sha256=identity(value) if sealed else '0'*64)
        path.write_text(json.dumps(report))
        path.chmod(0o600)
        return audit.inspect(tmp_path, tmp_path, now=now, guard=lambda: None)

    return run, value, stamp, state, pointer


def test_same_original_does_not_refresh_forecast_or_move_cost_to_issue(example):
    result = example[0]()
    assert result['matching_profiles'] == ['extended']
    assert result['forecast_expired'] and result['report_status'] == 'current'
    assert result['collection']['requests'] == 6 and result['collection']['response_bytes'] == 23
    assert result['collection']['source_available_at'] == example[2](-4)
    assert result['requests_per_forecast'] is None


@pytest.mark.parametrize('field,replacement', [('source_sha256','b'*63+'0'), ('run_id','other'),
                                               ('source_available_at','2026-12-20T21:00:00Z')])
def test_original_identity_and_clocks_required(example, field, replacement):
    run, value, *_ = example
    value[field] = replacement
    assert run()['matching_profiles'] == []


def test_expired_collection_keeps_original_counts(example):
    run, value, stamp, *_ = example
    value.update(generated_at=stamp(-2), valid_until=stamp(0))
    assert run()['report_status'] == 'stale'
    assert run()['collection']['requests'] == 6


def test_unavailable_collection_does_not_invent_zero(example):
    run, value, *_ = example
    value.update(status='UNAVAILABLE', source_sha256=None, source_available_at=None,
                 initialized_at=None, run_id=None)
    value['accounting'].update(requests=None, response_bytes=0)
    result = run()
    assert result['matching_profiles'] == []
    assert result['collection']['requests'] is None
    assert result['collection']['response_bytes'] == 0


@pytest.mark.parametrize('bad', [True, -1, 1.5, '6'])
def test_refuse_invalid_transport_count(example, bad):
    run, value, *_ = example
    value['accounting']['requests'] = bad
    with pytest.raises(ValueError):
        run()


def test_unsealed_and_future_reports_have_no_counts(example):
    run, value, stamp, *_ = example
    assert run(False)['collection'] is None
    value.update(generated_at=stamp(0.5))
    assert run()['collection'] is None


def test_reject_competing_publication(example, monkeypatch):
    original = audit.read_confirmed_state

    def change(root, *args, **kwargs):
        (root/'current.json').write_bytes(b'{}')
        return original(root, *args, **kwargs)

    monkeypatch.setattr(audit, 'read_confirmed_state', change)
    with pytest.raises(ValueError, match='changed'):
        example[0]()


def test_changed_collection_refused(example, monkeypatch):
    original = audit._document
    seen = []

    def change(*args):
        result = original(*args)
        if seen:
            result.update(status='unavailable', value=None)
        seen.append(True)
        return result

    monkeypatch.setattr(audit, '_document', change)
    with pytest.raises(ValueError, match='changed'):
        example[0]()


def test_near_term_matches_independently(example):
    run, value, *_ = example
    value['source_sha256'] = 'b'*64
    report = run()
    assert report['matching_profiles'] == ['nearTerm']
    assert report['collection']['requests'] == 6


def test_two_profiles_do_not_double_count(example):
    run, _, _, state, pointer = example
    weather = state['forecast']['weather']
    profiles = weather['detail']['profiles']
    profiles['nearTerm'] = profiles['extended']
    weather['parent_ids'] = ['d'*64]
    pointer.write_bytes(audit.canonical(state))
    result = run()
    assert result['matching_profiles'] == ['extended', 'nearTerm']
    assert result['collection']['requests'] == 6
    weather['parent_ids'] = []
    pointer.write_bytes(audit.canonical(state))
    assert run()['matching_profiles'] == []


def test_unconfirmed_issue_is_not_a_measurement(example, monkeypatch):
    def missing(*args, **kwargs):
        raise FileNotFoundError('missing confirmation')

    monkeypatch.setattr(audit, 'read_confirmed_state', missing)
    with pytest.raises(FileNotFoundError):
        example[0]()


def test_repeated_read_keeps_report_identity(example):
    run, value, *_ = example
    first = run()['collection']
    assert run()['collection'] == first
    value['accounting']['requests'] = 7
    assert run()['collection']['report_sha256'] != first['report_sha256']
