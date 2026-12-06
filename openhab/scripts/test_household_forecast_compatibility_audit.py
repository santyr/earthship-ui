from contextlib import nullcontext
from datetime import UTC, datetime, timedelta

import pytest

from household import packed_archive_rollover, state_confirmation, state_publication, weather_originals
from household.codec import identity
from household_state_audit import audit_forecast_compatibility, main
from weather_learning import production_publish


ISSUE = datetime(2026, 12, 6, 1, 40, 15, tzinfo=UTC)
AVAILABLE = ISSUE + timedelta(seconds=35)
EXPIRES = ISSUE + timedelta(minutes=15)


@pytest.fixture
def audit(monkeypatch):
    weather = {'weather_id': 'weather', 'available_at': AVAILABLE.isoformat(), 'valid_until': EXPIRES.isoformat()}
    bundle = {'bundle_id': 'bundle', 'valid_until': EXPIRES.isoformat(), 'weather': weather}
    state = {'state_id': 'state', 'forecast': bundle}
    current = [state, state]
    monkeypatch.setattr(packed_archive_rollover, 'selected_packed_read', lambda *a, **k: nullcontext())
    monkeypatch.setattr(state_publication, 'read_current', lambda store: current.pop(0))
    monkeypatch.setattr(state_confirmation, 'read_confirmed_state', lambda *a, **k: ({}, state))
    monkeypatch.setattr(weather_originals, 'read_weather_original', lambda *a: {
        'provider': {'provider_snapshot_sha256': 'provider'},
        'native_forecast': {'site': {'timezone': 'America/Denver'}},
        'production': {'decision_at': ISSUE.isoformat(), 'issue_sha256': 'issue'},
    })
    states = {'Forecast_Radiation': '80 W/m²'}

    def render(provider, *, now, production):
        assert now == ISSUE
        assert production.to_dict()['issue_sha256'] == 'issue'
        return states

    monkeypatch.setattr(production_publish, 'production_states', render)
    return current, states


def preview(clock):
    return audit_forecast_compatibility('/store', '/journal', intent_sha256='a'*64,
                                        clock=clock, guard=lambda: None)


def test_preview_preserves_issue_and_original_deadline(audit):
    _, states = audit
    report = preview(lambda: AVAILABLE)
    assert report['issued_at'] == ISSUE.isoformat()
    assert report['valid_until'] == EXPIRES.isoformat()
    assert report['states_sha256'] == identity(states)
    assert report['item_bytes'] == {'Forecast_Radiation': len('80 W/m²'.encode())}


@pytest.mark.parametrize('now', [AVAILABLE-timedelta(milliseconds=1), EXPIRES])
def test_preview_refuses_outside_original_lease(audit, now):
    with pytest.raises(ValueError, match='fresh confirmed'):
        preview(lambda: now)


def test_preview_rechecks_expiry_after_render(audit):
    clocks = iter([AVAILABLE, EXPIRES])
    with pytest.raises(ValueError, match='fresh confirmed'):
        preview(lambda: next(clocks))


def test_preview_refuses_overtaken_forecast(audit):
    current, _ = audit
    current[1] = {'forecast': {'bundle_id': 'next'}}
    with pytest.raises(ValueError, match='changed during'):
        preview(lambda: AVAILABLE)


def test_cli_requires_exact_archive_selection():
    with pytest.raises(SystemExit) as caught:
        main(['--forecast-compatibility-store', '/store'])
    assert caught.value.code == 2
