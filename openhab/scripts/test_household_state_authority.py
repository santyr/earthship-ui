"""The OpenHAB projection consumes an issue without selecting or computing a replacement."""
import sys

import pytest

from household import state_projection_delivery as delivery
from household.state_projection_reader import read_openhab_projection
from test_household_state_openhab_views import forecast_state


@pytest.mark.parametrize('expired', [False, True])
def test_projection_delivery_and_readback_use_only_the_committed_issue(monkeypatch, expired):
    state = forecast_state()
    now = state['forecast']['valid_until'] if expired else state['published_at']
    monkeypatch.setattr(delivery, 'read_current', lambda store: state)
    updates = {}

    def write(item, body):
        assert item == delivery.ITEM and item not in updates
        updates[item] = body

    computation_modules = {
        'household.forecast_compute', 'household.forecast_graph',
        'household_pv_components', 'weather_learning.production_pv',
        'weather_learning.production_pv_runtime', 'household.source_handoff',
    }
    calls = []

    def observe(frame, event, arg):
        if event == 'call' and frame.f_globals.get('__name__') in computation_modules:
            calls.append((frame.f_globals['__name__'], frame.f_code.co_name))

    prior = sys.getprofile()
    try:
        sys.setprofile(observe)
        receipt = delivery.deliver_openhab_projection(
            '/unused', update_state=write, read_state=updates.get,
            clock_now=lambda: now, guard=lambda: None)
        result = read_openhab_projection(updates[delivery.ITEM], now=now)
    finally:
        sys.setprofile(prior)
    assert calls == []
    assert receipt['status'] == ('expired_after_delivery' if expired else 'confirmed')
    assert result['available'] is (not expired)
    assert result['projection']['valid_until'] == state['forecast']['valid_until']
    assert result['automatic_actuation'] is False


@pytest.mark.parametrize('next_state', [None, {'state_id': 'b'*64}])
def test_withdrawn_selection_before_delivery_withholds_update(monkeypatch, next_state):
    state = forecast_state()
    reads = iter([state, next_state])
    monkeypatch.setattr(delivery, 'read_current', lambda store: next(reads))
    with pytest.raises(ValueError, match='changed before projection delivery'):
        delivery.deliver_openhab_projection(
            '/unused', update_state=lambda *_: pytest.fail('unexpected update'),
            read_state=lambda *_: pytest.fail('unexpected readback'),
            clock_now=lambda: state['published_at'], guard=lambda: None)


def test_withdrawal_during_readback_cannot_confirm_or_reissue(monkeypatch):
    state = forecast_state()
    reads = iter([state, state, None])
    monkeypatch.setattr(delivery, 'read_current', lambda store: next(reads))
    writes = []
    receipt = delivery.deliver_openhab_projection(
        '/unused', update_state=lambda item, raw: writes.append((item, raw)),
        read_state=lambda item: dict(writes)[item],
        clock_now=lambda: state['published_at'], guard=lambda: None)
    assert [item for item, _ in writes] == [delivery.ITEM]
    assert receipt['state_id'] == state['state_id']
    assert receipt['readback_verified'] is True
    assert receipt['status'] == 'superseded'
    assert receipt['automatic_actuation'] is False
