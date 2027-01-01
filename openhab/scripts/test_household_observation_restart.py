"""Adverse transitions at the source restart and final pointer boundaries."""
from datetime import timedelta
from pathlib import Path
import subprocess
import sys

import pytest

from household.codec import canonical, loads
from household.forecast_graph import ForecastOpportunity
from household.source_handoff import read, retain, source_snapshot
from household.state_confirmation import read_confirmed_state
from household.state_fields import build_household_snapshot
from household.state_publication import assemble_household_state, publish_household_state, read_current
from test_household_source_handoff import NOW, RUNTIME, REV, packet, bundle

POWER = 'energy/inverter/ac_power/output_terminal'


@pytest.mark.parametrize('encoding', ['plain', 'gzip'])
def test_restart_does_not_refresh_observation(tmp_path, encoding):
    store = tmp_path / 'published'
    document = packet(tmp_path)
    retain(document, store=store, guard=lambda: None, encoding=encoding)
    before = read(store)
    early = source_snapshot(before['document'], runtime_manifest=RUNTIME, code_revision='d'*40,
                            now=(NOW+timedelta(seconds=3)).isoformat()).to_dict()['fields'][POWER]
    assert early['value'] == 1000
    assert early['valid_until'] == (NOW+timedelta(seconds=25)).isoformat()

    # Supply only the declared local sources to the isolated interpreter.
    # The producer's objects, PYTHONPATH and process cache are unavailable.
    import earthship_energy
    companion = Path(earthship_energy.__file__).resolve().parents[1]
    fresh_process = """
import sys
from pathlib import Path
sys.path[:0] = [sys.argv[1], sys.argv[5]]
from household.codec import canonical, loads
from household.source_handoff import read, source_snapshot
retained = read(Path(sys.argv[2]))
result = source_snapshot(retained['document'], runtime_manifest=loads(sys.stdin.buffer.read()),
                         code_revision='d'*40, now=sys.argv[3]).to_dict()
sys.stdout.buffer.write(canonical(result['fields'][sys.argv[4]]))
"""
    raw = subprocess.check_output(
        [sys.executable, '-IB', '-c', fresh_process, str(Path(__file__).resolve().parent),
         str(store), (NOW+timedelta(seconds=26)).isoformat(), POWER, str(companion)],
        input=canonical(RUNTIME), timeout=7)
    late = loads(raw)
    assert late['value'] is None and late['reason'] == 'expired_source'
    for key in ('observed_at', 'valid_until', 'source_ref'):
        assert late[key] == early[key]
    assert read(store) == before


def test_deadline_does_not_publish_mixed_issue(tmp_path):
    origin = NOW - timedelta(minutes=5)
    stamp = origin.isoformat()
    snapshot = build_household_snapshot(observations=[], estimates=[], entity_registry={'epoch':'synthetic-v1'},
        operating_context={}, as_of=stamp, known_at=stamp, temporal_policy={'groups':{}},
        code_revision=REV, config_revision='a'*64).to_dict()
    def issue(old, forecast):
        return assemble_household_state(snapshot=snapshot, forecast=forecast, advisories=None, history={},
            applicability={}, previous_state=old, now=stamp)
    old = issue(None, None)
    current = [origin]
    opts = dict(store=tmp_path, confirm_publication=True, clock_now=lambda:current[0])
    publish_household_state(old, **opts, expected_current_id=None, guard=lambda:None)
    marker, observed = read_confirmed_state(tmp_path, old['state_id'], guard=lambda:None)
    assert observed == old
    new = issue(old, bundle(snapshot))
    opportunity = ForecastOpportunity(clock=opts['clock_now'], guard=lambda:None)
    opportunity.bind(origin)
    stages = []

    def expire(candidate):
        stages.append(candidate['state_id'])
        assert read_current(tmp_path) == old
        current[0] = origin + timedelta(seconds=86)

    with pytest.raises(ValueError, match='expired or future'):
        publish_household_state(new, **opts, expected_current_id=old['state_id'],
                                before_pointer=expire, guard=opportunity.verify)
    assert stages == [new['state_id']]
    assert read_current(tmp_path) == old
    assert read_confirmed_state(tmp_path, old['state_id'], guard=lambda:None) == (marker, old)
    with pytest.raises((FileNotFoundError, ValueError)):
        read_confirmed_state(tmp_path, new['state_id'], guard=lambda:None)
    # A clock reversal cannot make a failed opportunity eligible.
    current[0] = origin
    with pytest.raises(ValueError, match='expired or future'):
        opportunity.verify()
