"""Save bounded acceptance examples alongside the test result via pytest properties.

These use disposable receipts from the numerical integration suite. Never
install them as forecasts, original outcome labels or household settings.
"""
from copy import deepcopy
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo

import pytest

from household.advisories import energy_outlook
from household.codec import canonical
from household_charge_accounting import reconcile_charge_episode
from household_charge_context import derive_charge_context
from review_load_shift import review
from test_household_state_charge import e
from test_household_state_horizons import case, evaluate, ORIGIN
from test_review_load_shift import options


def test_finishing_is_separate_from_charge_flow_and_tomorrow(record_property):
    state, source = case(initial=100.,pv=[.8]*72)
    before = deepcopy(state)
    result = evaluate(state,source)
    assert result['status']=='conditional'
    points = [{'at':r['end'],'soc_pct':r['value']} for r in next(
        p for p in state['forecast']['products'] if p['target']=='reported_soc')['intervals']]
    now = ORIGIN.isoformat()
    actual = dict(value=100,fresh=True)
    forecast = energy_outlook(points, measured_soc=actual,policy={'reserve_soc_pct':40},
                              now=now, valid_until=state['forecast']['valid_until'])
    assert forecast['minimum_soc_pct'] is not None
    cases = {}
    for name, phase,w,expected in (
        ('absorption',e('absorption'),500,'absorption'),
        ('net_output',e('absorption'),-500,'absorption'),
        ('not_reported',None,500,None),
        ('expired',dict(e('absorption'),valid_until=now),500,None),
        ('unmapped',e('code_x'),500,None),
        ('fault',e('fault'),500,'fault'),
    ):
        inputs = dict(phase_evidence=phase,soc_evidence=e(100.),battery_power_evidence=e(w),now=now)
        context = derive_charge_context(**inputs)
        assert context['phase']==expected and context['reported_soc_pct']==100
        assert context['direction']==('charging' if w>0 else 'discharging')
        assert context['completion']=='unknown' and context['completion_eta_minutes'] is None
        assert context['automatic_actuation'] is False
        measured = [dict(start=(ORIGIN-timedelta(hours=1)).isoformat(),end=now,power_w=w)]
        outcome = reconcile_charge_episode(ordered_power_intervals=measured,charge_milestones=[],coverage_policy={})
        assert outcome['recoverable_storage_kwh'] is None
        assert outcome['terminal_charge_kwh']==(.5 if w>0 else 0)
        assert outcome['terminal_discharge_kwh']==(0 if w>0 else .5)
        cases[name] = dict(inputs=inputs,display=context,terminal=measured,measured=outcome)
    assert state==before
    record_property('story_A',canonical(dict(issue=state['forecast'],outlook=forecast,cases=cases)).decode())


def test_crossing_before_recovery_and_independent_warning(record_property):
    series = [dict(at=(ORIGIN+timedelta(hours=k)).isoformat(),soc_pct=soc)
              for k,soc in ((0,85),(5,10),(6,9),(24,95))]
    policy = dict(now=ORIGIN.isoformat(),valid_until=(ORIGIN+timedelta(minutes=15)).isoformat(),policy={})
    view = energy_outlook(series,measured_soc=dict(value=85,fresh=True),**policy)
    assert view['status']=='cutoff_risk' and view['first_cutoff_at']==series[1]['at']
    assert view['minimum_soc_pct']==9 and view['minimum_at']==series[2]['at']
    warning = energy_outlook(series,measured_soc=dict(value=12,fresh=True),**policy)
    assert warning['status']=='actual_critical'
    # An independent physical stress example. The prescribed four points
    # above cannot imply how much energy was demanded in between.
    state, source = case(initial=20.,pv=[0.]*62+[4.]*10)
    challenged = evaluate(state,source)
    end = challenged['horizons']['72']
    unmet = challenged['cutoff_unmet_demand']
    assert end['final_soc_pct']>90 and end['first_cutoff_at'] is not None
    assert unmet['cumulative_modeled_unserved_dc_kwh']['72'] > 0
    record_property('story_B',canonical(dict(points=series,projection=view,independent_warning=warning,
                    stress_case=dict(issue=state['forecast'],end=end,cutoff=unmet))).decode())


def test_named_discretionary_budget_and_modeled_rebound(record_property):
    state, change, later, args = options()
    inactive = [dict(change[0],entity=k) for k in ('fan','pump')]
    cases = review(state,cloudy=inactive,extra=change,**args)['forecasts']
    delayed = [dict(a,rebound_start=later) for a in change]
    moved = review(state,cloudy=[],extra=delayed,**args)['forecasts']['extra_conservation']
    hold = cases['hold']
    assert cases['combined']['reason']=='increment_exceeds_included_load'
    assert hold['potential_kwh']>0
    assert hold['ac_kwh']-cases['extra_conservation']['ac_kwh']==pytest.approx(.5)
    assert moved['ac_kwh']==pytest.approx(hold['ac_kwh'])
    assert moved['avoided_kwh']==0 and moved['deferred_kwh']==.5
    record_property('story_C',canonical(dict(issue=state['forecast'],assumptions=args['assumptions'],
                    inactive=inactive,change=change,delayed=delayed,projection=cases,
                    delayed_result=moved,measured_effect=None)).decode())


def test_elapsed_hours_and_unavailable_extension(record_property):
    zone = ZoneInfo('America/Denver')
    state, source = case(pv=[.25]*72)
    original = deepcopy(state)
    alone = evaluate(state,None)
    assert alone['reason']=='original_load_source_unavailable' and alone['storage'] is None
    result = evaluate(state,source)
    assert result['status']=='conditional' and result['load']['trajectory'][:24]==source['forecast']['trajectory']
    end = datetime.fromisoformat(result['storage']['trajectory'][-1]['at'])
    assert end-ORIGIN==timedelta(hours=72)
    assert end.astimezone(zone).hour==ORIGIN.astimezone(zone).hour-1
    assert state==original
    record_property('story_I',canonical(dict(issue=state['forecast'],projection=alone,
                    separate_conditional=result['horizons'],start_local=ORIGIN.astimezone(zone),
                    end_local=end.astimezone(zone),measured_effect=None)).decode())
