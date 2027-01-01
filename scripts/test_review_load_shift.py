"""Story C. Compare hold with exactly half a kWh of additional night savings."""
from copy import deepcopy
from datetime import timedelta
from math import fsum

import pytest

from household.dc_balance import Bank
from household.state_fields import clock
from review_load_shift import review, supplies
from test_household_state_behavior import case


def options():
    state, load, a, q = case()
    evening = next(i for i,row in enumerate(load['intervals']) if row['start'].startswith('2026-11-01T05:00'))
    intervals = load['intervals']
    later = intervals[evening+10]['start']
    budget = a['budgets'][0]
    a['budgets'] = [{**budget, 'start':v['start'], 'end':v['end']} for v in intervals[evening:evening+2]]
    a['protected_entities'] = ['fridge','required_ventilation','water']
    actions = [{**q, 'start':b['start'], 'kwh':.25} for b in a['budgets']]
    bank = Bank('inverter-fixture', 20.48, 10., 1.,.94,.95,.95,.04,'fixture')
    options = dict(assumptions=a,bank=bank,guard=lambda:None,now=state['published_at'])
    return state, actions, later, options


def test_cloudy_routine_does_not_erase_load_twice_and_daylight_rebound_is_fully_repaid():
    state, actions, later, kwargs = options()
    before = deepcopy(state)
    skip = [dict(actions[0],entity=k) for k in ('fan','pump')]
    result = review(state, cloudy=skip, extra=actions, **kwargs)
    assert result['reason'] is None and result['thermal_effect'] is None
    hold, change = (result['forecasts'][k] for k in ('hold','extra_conservation'))
    assert hold['potential_kwh']==change['potential_kwh']>0
    assert hold['ac_kwh']-change['ac_kwh']==pytest.approx(.5)
    assert hold['parent_id']==change['parent_id'] and hold['scenario_id']!=change['scenario_id']
    assert change['nominal']['hours']['24']['totals']['ac_kwh']==pytest.approx(
        hold['nominal']['hours']['24']['totals']['ac_kwh']-.5)
    for k in ('cloudy_routine','combined'):
        assert result['forecasts'][k]['reason']=='increment_exceeds_included_load'
    shifted = [dict(a,rebound_start=later) for a in actions]
    alt = review(state, cloudy=[], extra=shifted, **kwargs)['forecasts']['extra_conservation']
    assert alt['deferred_kwh']==.5 and alt['avoided_kwh']==0
    assert alt['ac_kwh']==pytest.approx(hold['ac_kwh']) and alt['nominal']['study']!=hold['nominal']['study']
    assert alt['scenario_id']!=change['scenario_id']
    assert all(result[k] is False for k in ('effect_qualified','motion_allowed','automatic_actuation',
                                            'proposal_allowed','training_allowed','issued_replacements'))
    assert state==before


def test_cannot_erase_essential_demand_or_spend_same_budget_twice():
    state, actions, _, kwargs = options()
    protected = ['fridge','required_ventilation','water']
    for entity in protected:
        rows = review(state, cloudy=[], extra=[dict(actions[0],entity=entity)], **kwargs)['forecasts']
        assert rows['extra_conservation']['reason']=='protected_demand'
    both = review(state, cloudy=actions, extra=actions, **kwargs)['forecasts']
    assert both['combined']['reason']=='increment_exceeds_included_load'
    assert both['hold']['status']=='conditional'


def test_shifted_start_and_partial_end_use_declared_constant_power_across_a_boundary():
    at = '2026-12-01T13:00:15+00:00'
    def part(a,b):
        return dict(start=(clock(at)+timedelta(seconds=a)).isoformat(),
                    end=(clock(at)+timedelta(seconds=b)).isoformat(), potential_pv_kwh=.03*(b-a)/3600)
    raw = [part(0,3585),part(3585,7185),part(7185,7200)]
    steps = supplies(raw,[.4,.2],origin=at)
    assert len(steps)==4
    assert fsum(s.potential_kwh for s in steps)==pytest.approx(.06)
    assert fsum(s.load_ac_kwh for s in steps)==pytest.approx(.6)
    assert fsum(s.load_ac_kwh for s in steps[:2])==pytest.approx(.4)
    for bad in (raw[:-1],raw[1:],raw*0,[raw[0],*raw]):
        with pytest.raises(ValueError):
            supplies(bad,[.4,.2],origin=at)
