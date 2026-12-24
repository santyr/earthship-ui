"""Controlled reserve crossings from the policy reader to both presentation paths."""
import json
from pathlib import Path
import shutil
import subprocess

from household.advisories import coordinate_advice
from household.codec import canonical, identity
from household.forecast_contracts import seal_bundle, seal_product
from household.state_policy import read_shared_policy
from household.state_projection_reader import read_openhab_projection
from household.state_views import openhab_projection
from test_household_state_openhab_views import forecast_state


DEADLINE = '2026-10-31T12:05:00+00:00'
CASES = [
    (40.1, 'on_track', 'On track'),
    (40, 'plan_ahead', 'Plan ahead'),
    (30, 'plan_ahead', 'Plan ahead'),
    (29.9, 'conserve', 'Conserve'),
    (12, 'conserve', 'Conserve'),
    (10, 'cutoff_risk', 'Cutoff risk'),
    (8, 'cutoff_risk', 'Cutoff risk'),
]


def policy_at(path, now):
    policy = dict(schema='earthship-shared-household-advice-policy/v1',
                  approved_at=now, valid_until=DEADLINE, approval_ref='a'*64,
                  reserve_soc_pct=30, plan_ahead_soc_pct=40,
                  comfort_f=None, scenario_preference=['baseline'])
    path.write_bytes(canonical(dict(policy, policy_id=identity(policy))))
    path.chmod(0o600)
    selected, guard = read_shared_policy(path, now=now)
    guard()
    return selected


def scenario(low, policy):
    state = forecast_state()
    bundle = state['forecast']
    storage, = (p for p in bundle['products'] if p['target'] == 'reported_soc')
    hours = storage['intervals']
    hours[3]['value'] = max(10, low)
    hours[4]['value'] = low
    for row in hours[5:]:
        row["value"] = max(45, row["value"])
    assert hours[-1]['value'] > 40
    storage.update(seal_product({k: v for k, v in storage.items() if k not in ('schema', 'product_id')}))
    state['forecast'] = seal_bundle({k: v for k, v in bundle.items() if k not in ('schema', 'bundle_id')})
    state['advisories'] = coordinate_advice(
        snapshot=state['snapshot'], forecast_bundle=state['forecast'], policy=policy,
        previous_report=None, candidate_scenarios=[], capability_registry={}, now=state['published_at'])
    state['state_id'] = identity({k: v for k, v in state.items() if k != 'state_id'})
    return state, hours


def test_openhab_reserve_after_recovery_and_policy_expiry(tmp_path):
    now = forecast_state()['published_at']
    policy = policy_at(tmp_path/'policy.json', now)
    for low, status, _ in CASES:
        state, hours = scenario(low, policy)
        raw = canonical(openhab_projection(state, now=now, version=2))
        current = read_openhab_projection(raw, now=now)
        p = current['projection']
        assert current['advice_available'] and not current['automatic_actuation']
        assert p['advice'] == state['advisories']
        outlook = p['advice']['outlook']
        assert outlook['status'] == status
        assert outlook['minimum_soc_pct'] == p['minimum_soc_pct'] == low
        assert outlook['minimum_at'] == p['minimum_at'] == hours[4 if low < 10 else 3]['end']
        assert outlook['first_cutoff_at'] == (hours[3]['end'] if low <= 10 else None)
        assert p['advice_valid_until'] == DEADLINE
        expired = read_openhab_projection(raw, now=DEADLINE)
        assert not expired['advice_available'] and expired['storage_available']


def test_server_labels_share_original_deadline(tmp_path):
    node = shutil.which('node')
    if not node:
        import pytest
        pytest.skip('Node required for the server presentation check')
    policy = policy_at(tmp_path/'policy.json', forecast_state()['published_at'])
    states = [scenario(low, policy)[0] for low, _, _ in CASES]
    script = """
      import { readFileSync } from 'node:fs'
      import { prepareHouseholdAdvice } from './src/server/presentation/householdAdvice.js'
      const states = JSON.parse(readFileSync(0, 'utf8'))
      console.log(JSON.stringify(states.map(s => {
        const until = Date.parse(s.advisories.valid_until)
        return [until - 1, until].map(t => prepareHouseholdAdvice(s,t).energyOutlook)
      })))
    """
    result = subprocess.run([node, '--input-type=module', '-e', script],
                            input=json.dumps(states), capture_output=True, text=True,
                            cwd=Path(__file__).resolve().parents[2], timeout=15, check=True)
    for (low, status, label), (current, expired) in zip(CASES, json.loads(result.stdout), strict=True):
        assert current['status'] == status and current['label'] == label
        assert f'{low:.1f}%' in current['minimumLabel']
        assert bool(current['cutoffLabel']) == (low <= 10)
        assert expired['status'] == 'unavailable'
        assert expired['minimumLabel'] is None and expired['cutoffLabel'] is None


def test_original_later_cutoff_survives_earlier_margin_and_final_recovery(tmp_path):
    state = forecast_state()
    now = state['published_at']
    policy = policy_at(tmp_path/'policy.json', now)
    report = coordinate_advice(
        snapshot=state['snapshot'], forecast_bundle=state['forecast'], policy=policy,
        previous_report=None, candidate_scenarios=[], capability_registry={}, now=now)
    storage, = (p for p in state['forecast']['products'] if p['target'] == 'reported_soc')
    hours = storage['intervals']
    assert hours[3]['value'] == 20 and hours[5]['value'] == 9 and hours[-1]['value'] == 95
    assert report['outlook']['status'] == 'cutoff_risk'
    assert report['outlook']['first_cutoff_at'] == hours[5]['end']
    assert report['outlook']['minimum_soc_pct'] == 9
    assert report['automatic_actuation'] is False


def test_actual_critical_requires_fresh_measurement_even_during_recovery(tmp_path):
    from household.advisories import energy_outlook
    now = forecast_state()['published_at']
    policy = policy_at(tmp_path/'policy.json', now)
    points = [dict(soc_pct=12, at='2026-10-31T13:00:00+00:00'),
              dict(soc_pct=80, at='2026-10-31T14:00:00+00:00')]
    for fresh, value, expected in [(True, 12, 'actual_critical'),
                                   (True, 12.1, 'conserve'),
                                   (False, 12, 'conserve')]:
        result = energy_outlook(points, measured_soc=dict(value=value, fresh=fresh),
                                policy=policy['energy'], now=now, valid_until=DEADLINE)
        assert result['status'] == expected and result['first_cutoff_at'] is None
