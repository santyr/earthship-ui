"""Conditional demand adjustments against one selected AC interval product."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from household.demand_scenario import evaluate_demand_scenario


def case():
    state = json.loads((Path(__file__).resolve().parents[2]/'tests/fixtures/shared-state-multiday.json').read_bytes())
    load = next(p for p in state['forecast']['products'] if p['target'] == 'household_demand')
    first = load['intervals'][0]
    assumptions = dict(basis='owner_declared_what_if', state_id=state['state_id'], product_id=load['product_id'],
                       declared_at=state['published_at'], valid_until=load['valid_until'],
                       protected_entities=['fridge'],budgets=[dict(start=first['start'], end=first['end'], essential_kwh=0.1,
                                     included_discretionary_kwh={'pump':0, 'fan':0, 'optional':0.3})])
    request = dict(entity='optional', start=first['start'], kwh=0.2, rebound_start=None)
    return state,load,assumptions,request


def run(state, assumptions, *requests):
    return evaluate_demand_scenario(state, assumptions=assumptions, adjustments=list(requests), now=state['published_at'])


def test_existing_pumps_not_saved_twice():
    state,_,a,q=case()
    for entity in ('pump','fan'):
        assert run(state,a,{**q,'entity':entity})['reason']=='increment_exceeds_included_load'
    result=run(state,a,q,q)
    assert result['intervals'] is None and result['reason']=='increment_exceeds_included_load'


def test_clouds_not_behavior_confirmation():
    state,_,a,q=case()
    assert run(state,None,q)['reason']=='declared_budget_unavailable'
    assert run(state,{**a,'basis':'cloudy_forecast'},q)['reason']=='declared_budget_unavailable'
    result=run(state,a,q)
    assert result['basis']=='owner_declared_what_if' and result['action_effect_qualified'] is False
    assert result['automatic_actuation'] is False


def test_conservation_not_essential_floor_violation():
    state,_,a,q=case()
    a['budgets'][0]['essential_kwh']=0.35
    result=run(state,a,q)
    assert result['reason']=='discretionary_budget_exceeds_baseline' and result['intervals'] is None


def test_night_saving_timed():
    state,p,a,q=case()
    # Explicit 23:00 MDT window. Neither the hours before nor the hours after change.
    night=next(r for r in p['intervals'] if r['start'].startswith('2026-11-01T05:00'))
    a['budgets'][0].update(start=night['start'],end=night['end'])
    before=deepcopy(state)
    result=run(state,a,{**q,'start':night['start']})
    assert result['status']=='conditional'
    for original,projected in zip(p['intervals'],result['intervals'],strict=True):
        expected=original['value']-(q['kwh'] if original==night else 0)
        assert projected['value']==pytest.approx(expected)
    assert state==before


def test_shifted_energy_reappears_in_rebound_window():
    state,p,a,q=case()
    later=p['intervals'][3]
    result=run(state,a,{**q,'rebound_start':later['start']})
    assert result['intervals'][3]['value']==pytest.approx(later['value']+q['kwh'])
    assert sum(r['value'] for r in result['intervals'])==pytest.approx(sum(r['value'] for r in p['intervals']))
    for invalid in (q['start'],p['intervals'][-1]['end']):
        assert run(state,a,{**q,'rebound_start':invalid})['reason']=='rebound_window_unavailable'

def test_protected_demand_and_unbound_or_expired_assumptions_are_withheld():
    state,_,a,q=case()
    a['budgets'][0]['included_discretionary_kwh']={'fridge':0.3}
    assert run(state,a,{**q,'entity':'fridge'})['reason']=='protected_demand'
    for key in ('product_id','state_id'):
        assert run(state,{**a,key:'0'*64},q)['reason']=='original_demand_differs'
    for clocks in ({'valid_until':state['published_at']},{'declared_at':a['valid_until']}):
        assert run(state,{**a,**clocks},q)['reason']=='declared_budget_unavailable'


def test_shifted_energy_does_not_increase_later_discretionary_budget():
    state,p,a,q=case()
    later=p['intervals'][1]
    a['budgets'].append(dict(start=later['start'],end=later['end'],essential_kwh=.4,
                             included_discretionary_kwh={'optional':0}))
    result=run(state,a,{**q,'rebound_start':later['start']},{**q,'start':later['start']})
    assert result['intervals'] is None and result['reason']=='increment_exceeds_included_load'


@pytest.mark.parametrize('entity', ['Greywater', 'FeederOverride', 'GOAT-CAM'])
def test_owner_what_if_cannot_omit_existing_energy_policy_exclusions(entity):
    state, _, assumptions, request = case()
    assumptions['protected_entities'] = []
    assumptions['budgets'][0]['included_discretionary_kwh'] = {entity: 0.3}
    result = run(state, assumptions, {**request, 'entity': entity})
    assert result['reason'] == 'protected_demand'
    assert result['intervals'] is None


def test_owner_declaration_cannot_reference_a_state_before_publication():
    from datetime import datetime, timedelta
    state, _, assumptions, request = case()
    published = datetime.fromisoformat(state['published_at'])
    early = {**assumptions, 'declared_at':(published-timedelta(microseconds=1)).isoformat()}
    result = run(state, early, request)
    assert result['status'] == 'unavailable' and result['reason'] == 'declared_budget_unavailable'
    assert result['intervals'] is None
    assert run(state, assumptions, request)['status'] == 'conditional'


def test_named_schedules_share_one_selected_budget(monkeypatch):
    from household import demand_scenario as demand
    state, load, assumptions, request = case()
    before = deepcopy(state)
    reads = []
    select = demand.select_state_product

    def observe(*args, **kwargs):
        reads.append(kwargs['target'])
        return select(*args, **kwargs)

    monkeypatch.setattr(demand, 'select_state_product', observe)
    shift = dict(request, kwh=0.1, rebound_start=load['intervals'][1]['start'])
    result = demand.compare_selected_demand(state, assumptions=assumptions, cloudy_routine=[request],
                                            extra_conservation=[shift], now=state['published_at'])
    assert state == before and reads == ['household_demand']
    assert result['selection_id'] == state['forecast']['selection_id']
    assert result['input_snapshot_id'] == state['forecast']['input_snapshot_id']
    assert result['baseline']['product_id'] == load['product_id']
    assert result['baseline']['uncertainty'] == load['uncertainty']
    combined = result['alternatives']['combined']
    assert combined['hypothetical'] and combined['parent'] == 'baseline'
    assert (combined['avoided_kwh'], combined['deferred_kwh']) == (0.2, 0.1)
    assert combined['result']['intervals'][0]['value'] == 0.1
    assert combined['result']['intervals'][1]['value'] == pytest.approx(load['intervals'][1]['value']+0.1)
    assert not any(result[k] for k in ('action_effect_qualified','automatic_actuation',
                                       'thermal_effect_qualified','storage_effect_qualified'))


def test_two_supported_requests_can_exceed_joint_budget():
    from household.demand_scenario import compare_selected_demand
    state, load, assumptions, request = case()
    args = dict(assumptions=assumptions, cloudy_routine=[request], extra_conservation=[request])
    alternatives = compare_selected_demand(state, **args, now=state['published_at'])['alternatives']
    for name in ('cloudy_routine', 'extra_conservation'):
        assert alternatives[name]['result']['status'] == 'conditional'
    combined = alternatives['combined']
    assert combined['result']['reason'] == 'increment_exceeds_included_load'
    assert combined['avoided_kwh'] is combined['deferred_kwh'] is None
    expired = compare_selected_demand(state, **args, now=load['valid_until'])
    assert expired['baseline'] is None
    assert all(r['result']['intervals'] is None for r in expired['alternatives'].values())


def test_ambiguous_entity_budgets_refused():
    state, _, assumptions, request = case()
    budget = assumptions['budgets'][0]
    budget['included_discretionary_kwh'] = {'optional': 0.15, 'OPTIONAL': 0.15}
    with pytest.raises(ValueError, match='entity'):
        run(state, assumptions, dict(request, kwh=0.15),
            dict(request, entity='OPTIONAL', kwh=0.15))


def test_padded_protection_cannot_be_bypassed():
    state, _, assumptions, request = case()
    assumptions['protected_entities'] = [' OPTIONAL ']
    with pytest.raises(ValueError, match='protected'):
        run(state, assumptions, request)
