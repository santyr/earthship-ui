"""A valid root digest cannot make contradictory forecast parents true."""
from pathlib import Path

import pytest

from household.codec import identity, loads
from household.state_contracts import validate_household_state
from household.state_publication import assemble_household_state
from household.state_views import openhab_projection


def retained():
    issued = loads(Path('tests/fixtures/shared-state-forecast.json').read_bytes())
    updated = dict(issued['snapshot'], code_revision='f' * 40)
    updated['snapshot_id'] = identity({k: v for k, v in updated.items() if k != 'snapshot_id'})
    return assemble_household_state(
        snapshot=updated, forecast=issued['forecast'], advisories=None, history={},
        applicability={}, previous_state=issued, now=issued['published_at'])


def test_distinct_forecast_input_survives_current_update():
    state = retained()
    assert state['forecast']['input_snapshot_id'] != state['snapshot']['snapshot_id']
    assert state['applicability']['same_snapshot'] is False
    assert validate_household_state(state, now=state['published_at']) == state


@pytest.mark.parametrize('damage', ['rebase', 'current', 'same', 'numeric', 'missing', 'absent'])
def test_inconsistent_snapshot_claim_refused_even_with_new_root(damage):
    state = retained()
    links = state['applicability']
    if damage == 'rebase':
        links['forecast_input_snapshot_id'] = links['current_snapshot_id']
        links['same_snapshot'] = True
    elif damage == 'current':
        links['current_snapshot_id'] = links['forecast_input_snapshot_id']
    elif damage == 'same':
        links['same_snapshot'] = True
    elif damage == 'numeric':
        links['same_snapshot'] = 0
    elif damage == 'missing':
        del links['same_snapshot']
    else:
        links.clear()
    state['state_id'] = identity({k: v for k, v in state.items() if k != 'state_id'})
    with pytest.raises(ValueError, match='snapshot binding'):
        validate_household_state(state, now=state['published_at'])
    with pytest.raises(ValueError, match='snapshot binding'):
        openhab_projection(state, now=state['published_at'], version=2)
