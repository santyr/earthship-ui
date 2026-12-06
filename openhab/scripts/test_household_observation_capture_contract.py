"""Exercise the observation entry point with real request and worker signatures."""
from datetime import datetime, timezone
from inspect import signature
from types import SimpleNamespace

import pytest

from household import observation_capture, observation_request, observation_update
from household import energy_configuration
from household import observation_update_storage, observation_worker, state_publication


@pytest.mark.parametrize('capture_only', [True, False])
def test_outcome_sources_belong_to_publication(monkeypatch, tmp_path, capture_only):
    now = datetime(2026, 12, 6, 9, 52, tzinfo=timezone.utc)
    state = dict(snapshot_id='genuine-source-replaced-by-fixture')
    power = dict(snapshot=state)
    outcome_sources = dict(owner='private-test-source')
    runtime = object()
    retain = signature(observation_request.retain_request)
    consume = signature(observation_worker.consume)
    calls = []

    def collect(*, remaining, guard):
        assert remaining() > 0
        guard()
        return dict(captured_at=now.isoformat(), energy_configuration={}, power_receipt=power)

    collector = SimpleNamespace(collect_observations=collect,
                                verify_unchanged=lambda remaining: remaining(), runtime=runtime)
    context = SimpleNamespace(collector=collector, binding='fixture-binding',
                              verify_configuration=lambda: None, verify=lambda: None)

    def retain_request(**kwargs):
        retain.bind(**kwargs)
        calls.append('request')
        kwargs['guard']()
        return 'fixture-pin', dict(request_id='fixture-request')

    def publish(**kwargs):
        consume.bind(**kwargs)
        assert kwargs['outcome_sources'] is outcome_sources
        assert kwargs['runtime_manifest'] is runtime
        calls.append('publish')
        kwargs['guard']()
        return dict(status='published', automatic_actuation=False)

    monkeypatch.setattr(state_publication, 'read_current', lambda _: None)
    monkeypatch.setattr(energy_configuration, "PreparedEnergyConfiguration", lambda _: object())
    monkeypatch.setattr(observation_capture, '_SourceContext', lambda **_: context)
    monkeypatch.setattr(observation_update, 'prepare_observation_update',
                        lambda **_: SimpleNamespace(to_dict=lambda: dict(update_id='fixture-update')))
    monkeypatch.setattr(observation_update_storage, 'retain_observation_update',
                        lambda *args, **kwargs: 'fixture-retention')
    monkeypatch.setattr(observation_request, 'retain_request', retain_request)
    monkeypatch.setattr(observation_worker, 'consume', publish)

    result = observation_capture.capture_and_consume(
        selected={}, store=tmp_path, producer_revision='fixture', history_store=None,
        baseline_advice=False, clock_now=lambda: now, guard=lambda: None, maximum_store_bytes=65536,
        opportunity_started_at='2026-12-06T09:51:00+00:00', opportunity_expires_at='2026-12-06T09:53:00+00:00',
        capture_only=capture_only, outcome_sources=outcome_sources)
    assert result['observation_capture']['request_id'] == 'fixture-request'
    assert result['automatic_actuation'] is False
    if capture_only:
        assert calls == ['request'] and result['production_states_written'] is False
    else:
        assert calls == ['request', 'publish']
