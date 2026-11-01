from copy import deepcopy
from datetime import datetime, timedelta
import pytest
from household.codec import identity
from household.forecast_contracts import seal_product, seal_bundle
from household.state_pv_scoring import selected_pv_scoring_inputs
from test_household_state_calendar_pv import state_at


def original(origin='2026-11-01T06:00:00+00:00', *, step_minutes=5):
    s = state_at(origin, 25)
    b = s['forecast']; p = deepcopy(b['products'][0]); at = datetime.fromisoformat(origin)
    p['intervals'] = [dict(start=(at+timedelta(minutes=i)).isoformat(),
        end=(at+timedelta(minutes=i+step_minutes)).isoformat(), value=step_minutes/60)
        for i in range(0, 1500, step_minutes)]
    p = seal_product({k:v for k,v in p.items() if k not in ('schema','product_id')})
    s['forecast'] = seal_bundle({**{k:v for k,v in b.items() if k not in ('schema','bundle_id')}, 'products':[p]})
    s['state_id'] = identity({k:v for k,v in s.items() if k!='state_id'})
    return s


@pytest.mark.parametrize('hour', [7, 8])
def test_both_repeated_local_hours_retain_original_utc_steps_and_expired_forecast(hour):
    s = original(); before = deepcopy(s)
    out = selected_pv_scoring_inputs(s, start=f'2026-11-01T{hour:02}:00:00+00:00',
        end=f'2026-11-01T{hour+1:02}:00:00+00:00')
    assert len(out['steps']) == 12 and all(r['potential_w']==1000 for r in out['steps'])
    assert out['original_valid_until'] < out['start']
    assert out['state_id']==s['state_id'] and out['bundle_id']==s['forecast']['bundle_id']
    assert out['baseline_available'] is False and out['automatic_actuation'] is False
    assert out['inputs_id']==identity({k:v for k,v in out.items() if k!='inputs_id'})
    assert s==before


def test_future_publication_cannot_replace_as_issued_origin():
    with pytest.raises(ValueError, match='published before'):
        selected_pv_scoring_inputs(original('2026-11-01T07:00:00+00:00'),
            start='2026-11-01T07:00:00+00:00', end='2026-11-01T08:00:00+00:00')


def test_real_issue_second_offset_uses_exact_clipped_native_energy():
    s=original('2026-11-01T06:00:15+00:00')
    out=selected_pv_scoring_inputs(s,start='2026-11-01T07:00:00+00:00',end='2026-11-01T08:00:00+00:00')
    assert all(r['potential_w']==pytest.approx(1000) for r in out['steps'])
    assert all(len(r['original_constituents'])==2 for r in out['steps'])
    assert out['steps'][0]['original_constituents'][0]['end']=='2026-11-01T07:00:15+00:00'
    assert sum(c['potential_kwh'] for r in out['steps'] for c in r['original_constituents'])==pytest.approx(1)


def test_coarser_steps_cannot_be_fabricated_into_five_minute_forecasts():
    with pytest.raises(ValueError, match='five-minute'):
        selected_pv_scoring_inputs(original(step_minutes=60),
            start='2026-11-01T07:00:00+00:00', end='2026-11-01T08:00:00+00:00')


@pytest.mark.parametrize('mutation', ['withdrawn', 'expired', 'corrupt', 'wrong_domain'])
def test_original_applicability_expiry_integrity_and_domain_are_required(mutation):
    s=original()
    if mutation=='withdrawn': s['applicability']={'products':{'potential_pv':{'available':False}}}
    elif mutation=='expired': s['published_at']=s['forecast']['valid_until']
    elif mutation=='wrong_domain':
        b=s['forecast'];p=dict(b['products'][0]);p['physical_scope']='battery_dc'
        p=seal_product({k:v for k,v in p.items() if k not in ('schema','product_id')})
        s['forecast']=seal_bundle({**{k:v for k,v in b.items() if k not in ('schema','bundle_id')},'products':[p]})
    else: s['forecast']['products'][0]['intervals'][0]['value']=17
    s['state_id']=identity({k:v for k,v in s.items() if k!='state_id'})
    with pytest.raises(ValueError):
        selected_pv_scoring_inputs(s,start='2026-11-01T07:00:00+00:00',end='2026-11-01T08:00:00+00:00')


def test_incomplete_horizon_is_unavailable_instead_of_zero():
    with pytest.raises(ValueError, match='five-minute'):
        selected_pv_scoring_inputs(original(),start='2026-11-02T07:00:00+00:00',end='2026-11-02T08:00:00+00:00')
