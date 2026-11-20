from datetime import datetime,timedelta,timezone
from copy import deepcopy
import pytest
from household.codec import identity
from household.forecast_contracts import seal_product,seal_bundle
from household.state_calendar_pv import calendar_pv_projection
from test_household_state_openhab_views import forecast_state


def state_at(origin,hours,*,value=1):
    state=forecast_state();b=state['forecast'];p=deepcopy(next(p for p in b['products'] if p['target']=='potential_pv'))
    at=datetime.fromisoformat(origin);computed=(at+timedelta(seconds=1)).isoformat();available=(at+timedelta(seconds=2)).isoformat();until=(at+timedelta(minutes=15)).isoformat()
    from household.state_fields import build_household_snapshot
    original = state['snapshot']
    state['snapshot'] = build_household_snapshot(observations=[], estimates=[],
        entity_registry=original['entity_registry'], operating_context=original['operating_context'],
        temporal_policy=original['temporal_policy'], code_revision=original['code_revision'],
        config_revision=original['config_revision'], as_of=origin, known_at=origin).to_dict()
    b['input_snapshot_id'] = p['input_snapshot_id'] = state['snapshot']['snapshot_id']
    intervals=[dict(start=(at+timedelta(hours=i)).isoformat(),end=(at+timedelta(hours=i+1)).isoformat(),value=value) for i in range(hours)]
    p.update(origin=origin,computed_at=computed,available_at=available,valid_until=until,horizon_end=intervals[-1]['end'],intervals=intervals)
    p=seal_product({k:v for k,v in p.items() if k not in ('schema','product_id')})
    state['forecast']=seal_bundle({**{k:v for k,v in b.items() if k not in ('schema','bundle_id','weather')},'origin':origin,'computed_at':computed,'available_at':available,'valid_until':until,'products':[p]})
    state.update(assembled_at=available,published_at=available,advisories=None,applicability={})
    state['state_id']=identity({k:v for k,v in state.items() if k!='state_id'});return state


def project(state,**kw):
    return calendar_pv_projection(state,now=state['published_at'],distribution='uniform_within_native_step',**kw)


@pytest.mark.parametrize('origin,hours,day_seconds,available',[
    ('2026-11-01T06:00:00+00:00',24,90000,False),
    ('2026-11-01T06:00:00+00:00',25,90000,True),
    ('2026-03-08T07:00:00+00:00',23,82800,True),
])
def test_dst_calendar_duration_requires_exact_supported_coverage(origin,hours,day_seconds,available):
    state=state_at(origin,hours);row=project(state)['days'][0]
    assert row['day_seconds']==day_seconds
    assert (row['status']=='available') is available
    assert row['potential_kwh']==(hours if available else None)
    assert row['covered_kwh']==hours
    assert project(state)['days'][1]['potential_kwh'] is None


def test_partial_boundary_energy_conserves_selected_native_steps_without_full_day_claim():
    state=state_at('2026-10-31T23:30:00+00:00',24);before=deepcopy(state);view=project(state)
    assert view['days'][0]['scope']=='remaining' and view['days'][0]['potential_kwh']==6.5
    assert view['days'][1]['status']=='unavailable' and view['days'][1]['covered_kwh']==17.5
    assert sum(r['covered_kwh'] or 0 for r in view['days'])==24
    assert state==before
    assert view['state_id']==state['state_id'] and view['bundle_id']==state['forecast']['bundle_id']
    assert view['projection_id']==identity({k:v for k,v in view.items() if k!='projection_id'})


def test_expiry_withdraws_all_numbers_without_renewing_origin_or_deadline():
    state=state_at('2026-10-31T23:30:00+00:00',24);fresh=project(state)
    expired=calendar_pv_projection(state,now=state['forecast']['valid_until'],distribution='uniform_within_native_step')
    assert expired['valid_until']==fresh['valid_until'] and expired['issued_at']==fresh['issued_at']
    assert all(r['potential_kwh'] is None and r['covered_kwh'] is None and not r['covered_intervals'] for r in expired['days'])


def test_local_product_withdrawal_and_real_zero_remain_distinct():
    state=state_at('2026-10-31T23:30:00+00:00',24,value=0)
    assert project(state)['days'][0]['potential_kwh']==0
    state['applicability']={'products':{'potential_pv':{'available':False}}};state['state_id']=identity({k:v for k,v in state.items() if k!='state_id'})
    assert project(state)['days'][0]['potential_kwh'] is None


def test_unknown_distribution_invalid_bounds_and_corrupt_original_refused():
    state=state_at('2026-10-31T23:30:00+00:00',24)
    for days in (True,0,11):
        with pytest.raises(ValueError):project(state,days=days)
    with pytest.raises(ValueError):calendar_pv_projection(state,now=state['published_at'],distribution='guess')
    state['forecast']['products'][0]['intervals'][0]['value']=42
    with pytest.raises(ValueError):project(state)

@pytest.mark.parametrize('field,value',[('unit','Wh'),('physical_scope','battery_dc'),('entity_id','other_array'),('temporal_kind','interval_mean')])
def test_different_energy_semantics_cannot_borrow_pv_distribution(field,value):
    state=state_at('2026-10-31T23:30:00+00:00',24);b=state['forecast'];p=dict(b['products'][0]);p[field]=value
    p=seal_product({k:v for k,v in p.items() if k not in ('schema','product_id')})
    state['forecast']=seal_bundle({**{k:v for k,v in b.items() if k not in ('schema','bundle_id')},'products':[p]})
    state['state_id']=identity({k:v for k,v in state.items() if k!='state_id'})
    with pytest.raises(ValueError,match='array DC interval'):project(state)


def test_target_hour_spanning_two_native_totals_keeps_partial_and_zero_distinct():
    from household.state_calendar_pv import pv_window
    issue = datetime(2026, 11, 1, 7, tzinfo=timezone.utc)
    def interval(offset, value):
        return dict(start=(issue+timedelta(hours=offset)).isoformat(),
                    end=(issue+timedelta(hours=offset+1)).isoformat(), value=value)
    product = dict(target='potential_pv', entity_id='pv_array', physical_scope='array_dc',
                   unit='kWh', temporal_kind='interval_total', intervals=[interval(0, 0), interval(1, 8)])
    across = issue+timedelta(minutes=45)
    slices, energy, complete = pv_window(product, across, across+timedelta(hours=1))
    assert complete and energy == 6 and len(slices) == 2
    assert pv_window(product, issue, issue+timedelta(hours=1))[1:] == (0, True)
    assert pv_window(product, issue-timedelta(minutes=30), issue+timedelta(minutes=30))[1:] == (0, False)
    assert pv_window(None, issue, issue+timedelta(hours=1)) == ([], None, False)
    with pytest.raises(ValueError, match='array DC'):
        pv_window({**product, 'physical_scope':'inverter_ac'}, issue, across)
