"""A disposable, read-only fan question through the selected common worker."""
from copy import deepcopy
from datetime import timedelta
import json
import pytest

from household import decision_originals, decision_comparison
from household.codec import canonical, identity
from household.decision_originals import read_confirmed_comparison, review_endpoint
from household.forecast_contracts import seal_bundle, seal_product
from household.forecast_graph import NumericalCache
from household.state_advice_originals import read_advice_original, read_confirmed_advice
from household.state_fields import clock
from test_household_common_advice import case
from test_household_state_baseline_scenarios import arguments


def fixture_fan(**changes):
    return {**dict(source='isolated_fixture', minutes_in_baseline=30, minutes_proposed=0, watts=60,
                   cooling_f_per_hour=1.6), **changes}


def with_load(bundle):
    # Only the isolated fixture is missing demand. Do not alter originals.
    b = deepcopy(bundle)
    p = next(row for row in b['products'] if row['target'] == 'captured_pv')
    d = {k: v for k, v in p.items() if k not in ('product_id', 'schema')}
    d.update(target='household_demand', entity_id='household', physical_scope='inverter_ac_output',
             model_id='fixture-load', intervals=[dict(x, value=.25) for x in p['intervals']])
    b['products'].append(seal_product(d))
    return seal_bundle({k: v for k, v in b.items() if k not in ('bundle_id', 'schema')})


def compare(fan=None, **options):
    args = arguments()
    b = with_load(args['forecast_bundle'])
    return decision_comparison.compare(**{**dict(snapshot=args['snapshot'], bundle=b, policy=args['policy'],
        now=args['now'], original=None, fan=fan or fixture_fan(), guard=lambda: None), **options})


def publish(case, monkeypatch, simulated):
    if simulated:
        monkeypatch.setattr(decision_originals, 'site_fan', fixture_fan)
    case.args['forecast_bundle'] = with_load(case.args['forecast_bundle'])
    session = case.session()
    s = session.publish(physical_state=case.physical, store=case.store, maximum_store_bytes=16*1024**2)
    marker, report = read_confirmed_advice(case.store, s['state_id'])
    assert report == s['advisories'] and marker['issued']
    assert not any('fan' in x['text'].lower() for x in report['suggestions'])
    assert report['scenario_id'] in (None, 'baseline')
    return s, read_confirmed_comparison(case.store, s['state_id'], guard=lambda: None)


@pytest.mark.parametrize('simulated', [False, True])
def test_worker_to_retained_comparison_and_partial_outcome(case, monkeypatch, simulated):
    state, review = publish(case, monkeypatch, simulated)
    assert state['forecast'] == case.args['forecast_bundle']
    hold, alt = review['scenarios']
    original, _ = read_advice_original(case.store, state['state_id'])
    assert original['inputs']['candidate_scenarios'] == [hold, alt]
    assert hold['scenario_id'] == 'baseline' and hold['schedule'] == []
    assert hold['bundle_id'] == alt['bundle_id'] == state['forecast']['bundle_id']
    assert alt['parent_id'] == hold['parent_id']
    assert alt['scenario_id'] != hold['scenario_id'] and len(alt['scenario_id']) == 64
    assert hold['values']['ac'] == .25
    assert clock(hold["end"]) == clock(hold["origin"]) + timedelta(hours=6)
    assert len(canonical(dict(rows=review['scenarios']))) <= decision_comparison.BOUND
    for row in review['scenarios']:
        assert row['comparison_id'] == identity({k:v for k,v in row.items() if k != 'comparison_id'})
        assert not row['eligible'] and not row['automatic_actuation'] and not row['promotion_allowed']
        assert 'actions' not in row
    if simulated:
        assert alt['status'] == 'illustration'
        assert alt['values']['ac'] == pytest.approx(.22)
        assert alt['values']['air'] == pytest.approx(hold['values']['air'] + .8)
    else:
        assert alt['status'] == 'withheld' and set(alt['values'].values()) == {None}
    at = (clock(hold['end']) + timedelta(minutes=8)).isoformat()
    observation = dict(end=hold['end'], product_id=hold['products']['air']['product_id'], unit='degF',
                       qualified=True, source_id='a'*64, available_at=at, value=69)
    delivery = dict(state_id=state['state_id'], at=review['confirmed_at'], comparison_id=alt['comparison_id'])
    result = review_endpoint(review, at=at, observations={'air': observation}, delivered=delivery)
    assert result['hold']['air']['error'] == hold['values']['air'] - 69
    assert result['hold']['air']['status'] == 'exposure_unresolved'
    assert result['hold']['ac']['status'] == 'missing'
    assert result['alternative_outcome'] is None and not result['training_allowed']
    with pytest.raises(ValueError):
        review_endpoint(review, at=hold['end'], observations={'air': observation})
    with pytest.raises(ValueError):
        review_endpoint(review, at=at, observations={}, delivered=dict(delivery, at=hold['valid_until']))
    with pytest.raises(ValueError):
        review_endpoint(review, at=at, observations={'air': dict(observation, product_id='b'*64)})
    (case.store / 'state-emissions' / (state['state_id']+'.json')).unlink()
    with pytest.raises(FileNotFoundError):
        read_confirmed_comparison(case.store, state['state_id'], guard=lambda: None)


def test_partial_effect_and_already_off_are_distinct():
    hold, alt = compare(fixture_fan(cooling_f_per_hour=None))
    assert alt['status'] == 'withheld' and alt['values']['air'] is None
    assert alt['values']['ac'] == pytest.approx(.22)
    hold, alt = compare(fixture_fan(minutes_in_baseline=0))
    for k in ('air', 'ac'):
        assert hold['values'][k] == alt['values'][k]
    hold, alt = compare(fixture_fan(watts=600))
    assert alt['status'] == 'withheld' and alt['values']['ac'] is None
    with pytest.raises(ValueError):
        compare(fixture_fan(minutes_proposed=65))


def test_same_parent_new_measurements_revoke_even_on_cache_hit():
    cache = NumericalCache()
    args = arguments()
    original = args['snapshot']
    b = with_load(args['forecast_bundle'])
    untouched = canonical(b)
    a = compare(bundle=b, cache=cache)
    snapshot = deepcopy(original)
    snapshot['fields']['thermal/hallway/air_temperature/sensor_location'] = dict(value=65)
    snapshot['snapshot_id'] = 'd'*64
    later = compare(bundle=b, snapshot=snapshot, original=original, cache=cache)
    assert canonical(b) == untouched
    assert a[1]['scenario_id'] == later[1]['scenario_id'] and a[1]['comparison_id'] != later[1]['comparison_id']
    assert a[1]['status'] == 'illustration' and later[1]['status'] == 'revoked'
    assert set(later[1]['values'].values()) == {None}
    assert cache.observations()['counts']['cache_hits'] == 6
    assert compare(bundle=b, now=b['valid_until'], cache=cache) == []


def test_unsupported_action_and_missing_demand_keep_thermal_baseline():
    hold, alt = compare(bundle=arguments()['forecast_bundle'])
    assert hold['values']['ac'] is None and hold['values']['air'] is not None
    assert alt['status'] == 'withheld' and alt['values']['air'] is None
    assert compare(decision_comparison.site_fan())[1]['status'] == 'withheld'


def test_original_tamper_and_changed_program_refused(case, monkeypatch):
    state, review = publish(case, monkeypatch, True)
    stub = decision_originals.runtime()
    with monkeypatch.context() as patch:
        patch.setattr(decision_originals, 'runtime', lambda: {**stub, 'scenarios.py':'0'*64})
        with pytest.raises(ValueError, match='runtime'):
            read_confirmed_comparison(case.store, state['state_id'], guard=lambda: None)
    p = case.store / 'advice-originals' / (state['state_id'] + '.json')
    body = json.loads(p.read_bytes())
    body['inputs']['candidate_scenarios'][1]['values']['air'] += 1
    p.write_bytes(canonical(body))
    with pytest.raises(ValueError):
        read_confirmed_comparison(case.store, state['state_id'], guard=lambda: None)


def test_optional_failure_still_publishes_and_confirms(case, monkeypatch):
    monkeypatch.setattr(decision_originals, 'runtime', lambda: (_ for _ in ()).throw(OSError()))
    state, review = publish(case, monkeypatch, True)
    assert review is None and state['forecast'] and state['advisories']


@pytest.mark.parametrize('simulated', [False, True])
def test_python_worker_to_node_advice_details(case, monkeypatch, simulated, record_property):
    from pathlib import Path
    import shutil
    import subprocess
    node = shutil.which('node')
    if not node:
        pytest.skip('integration requires the production Node interpreter')
    root = Path(__file__).resolve().parents[2]
    state, review = publish(case, monkeypatch, simulated)
    at = (clock(review['confirmed_at']) + timedelta(seconds=1)).isoformat()

    def details():
        data = subprocess.check_output([node, 'tests/read-decision.mjs', str(case.store/'current.json'), at],
                                       cwd=root, timeout=10)
        assert len(data) < 8192
        assert all(word not in data for word in (b'policy_context', b'candidate_scenarios', b'watts', b'configuration_id'))
        return json.loads(data)

    view = details()
    alt = review['scenarios'][1]
    assert view['state'] == review['state_id']
    assert view['receipt']['comparisonId'] == alt['comparison_id']
    assert view['receipt']['evidenceId'] == review['evidence_id']
    panel = view['view']['comparison']
    assert '0.25 kWh AC' in panel['baseline']
    if simulated:
        assert 'simulation' in panel['label'] and '0.22 kWh AC' in panel['alternative']
    else:
        assert 'withheld' in panel['label'] and panel['alternative'] is None
    delivered = dict(state_id=view['state'], comparison_id=view['receipt']['comparisonId'], at=view['at'])
    outcome = review_endpoint(review, at=alt['end'], observations={}, delivered=delivered)
    assert outcome['delivered'] == delivered and all(r['status'] == 'missing' for r in outcome['hold'].values())
    # Publication stopped between the root swap and confirming a readback.
    marker = case.store/'state-emissions'/(state['state_id']+'.json')
    marker.rename(marker.with_suffix('.held'))
    partial = details()
    assert partial['receipt'] is None and 'comparison' not in partial['view']
    assert partial['view']['text'] == view['view']['text']
    record_property('story_D', canonical(dict(issue=state['forecast'], comparison=review,
                    projected=view, outcome=outcome, interrupted=partial)).decode())


def test_source_only_snapshot_can_gain_the_original_bank_declaration():
    original = dict(snapshot_id='s', fields={}, operating_context={'bank_configuration': {'status': 'unavailable'}})
    bank = dict(status='declared', epoch_id='bank-v1', nominal_bank_kwh=20.48)
    current = dict(snapshot_id='later', fields={}, operating_context={'bank_configuration': bank})
    bound = dict(bank_epoch_id='bank-v1', nominal_bank_kwh=20.48)
    forecast = dict(input_snapshot_id='s', products=[
        dict(target=t, uncertainty=dict(assumptions=bound)) for t in ('captured_pv', 'reported_soc')])
    assert decision_comparison._context(current, forecast, original) is None
    bank['epoch_id'] = 'different'
    assert decision_comparison._context(current, forecast, original) == 'operating_context_changed'
    bank.update(epoch_id='bank-v1', nominal_bank_kwh=30)
    assert decision_comparison._context(current, forecast, original) == 'operating_context_changed'
    bank.update(nominal_bank_kwh=20.48)
    current['operating_context']['unrelated_configuration'] = True
    assert decision_comparison._context(current, forecast, original) == 'operating_context_changed'
