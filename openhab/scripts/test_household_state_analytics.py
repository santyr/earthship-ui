from copy import deepcopy
from datetime import datetime,timedelta
import pytest
from household.codec import canonical,identity
from household.state_analytics import analytics_projection,read_analytics_projection
from test_household_state_openhab_views import forecast_state
from test_household_state_calendar_pv import state_at
import test_household_state_publication as publication_fixture


def seal(p):
    p={k:v for k,v in p.items() if k!='projection_id'}
    return {**p,'projection_id':identity(p)}


def test_one_original_state_ids_and_no_model_call(monkeypatch):
    import household.forecast_graph as graph
    monkeypatch.setattr(graph,'evaluate_forecast_products',lambda **kw:pytest.fail('model call'))
    s=forecast_state();before=deepcopy(s);p=analytics_projection(s)
    assert s==before
    assert (p['state_id'],p['snapshot_id'],p['bundle_id'],p['scenario_id'])==(s['state_id'],s['snapshot']['snapshot_id'],s['forecast']['bundle_id'],s['forecast']['scenario_id'])
    assert (p['published_at'],p['issued_at'],p['valid_until'])==(s['published_at'],s['forecast']['origin'],s['forecast']['valid_until'])
    r=read_analytics_projection(canonical(p),now=p['published_at'])
    assert r['available'] and r['automatic_actuation'] is False


@pytest.mark.parametrize('hours,available',[(24,False),(25,True)])
def test_25_hour_day_requires_whole_selected_coverage(hours,available):
    s=state_at('2026-11-01T06:00:00+00:00',hours)
    p=analytics_projection(s);row=p['pv']['days'][0]
    assert row['day_seconds']==90000
    assert (row['status']=='available') is available
    assert row['potential_kwh']==(25 if available else None)
    assert p['pv']['days'][1]['potential_kwh'] is None


def test_projection_expiry_and_future_are_original_instants():
    s=forecast_state();p=analytics_projection(s);raw=canonical(p)
    assert not read_analytics_projection(raw,now=p['valid_until'])['available']
    assert raw==canonical(p)
    before=(datetime.fromisoformat(p['published_at'])-timedelta(microseconds=1)).isoformat()
    with pytest.raises(ValueError):read_analytics_projection(raw,now=before)


def test_missing_bundle_preserves_unknown_values():
    s=publication_fixture.Publication().state();p=analytics_projection(s)
    assert all(p[k] is None for k in ['bundle_id','issued_at','valid_until','weather','pv','storage','thermal'])
    assert read_analytics_projection(canonical(p),now=p['published_at'])['available'] is False


def test_initial_soc_is_included_in_minimum():
    from household.forecast_contracts import seal_product,seal_bundle
    s=forecast_state();products=[]
    for product in s['forecast']['products']:
        if product['target']=='reported_soc':
            product=seal_product({**{k:v for k,v in product.items() if k not in ['schema','product_id']},'initial_value':0})
        products.append(product)
    s['forecast']=seal_bundle({**{k:v for k,v in s['forecast'].items() if k not in ['schema','bundle_id']},'products':products})
    s['advisories']=None;s['state_id']=identity({k:v for k,v in s.items() if k!='state_id'})
    p=analytics_projection(s)
    assert p['storage']['minimum']==0 and p['storage']['minimum_at']==p['issued_at']


@pytest.mark.parametrize('mutate',[
    lambda p:p.update(automatic_actuation=True),
    lambda p:p.update(state_id='changed'),
    lambda p:p['pv']['days'][0].update(potential_kwh=True),
    lambda p:p['pv']['days'][0].update(day_seconds=86400),
    lambda p:p['pv'].update(valid_until='2099-01-01T00:00:00+00:00'),
])
def test_changed_or_invalid_projections_fail_closed(mutate):
    s=state_at('2026-11-01T06:00:00+00:00',25);p=analytics_projection(s);mutate(p)
    with pytest.raises(ValueError):read_analytics_projection(canonical(p),now=s['published_at'])
    with pytest.raises(ValueError):read_analytics_projection(canonical(seal(p)),now=s['published_at'])


def test_duplicate_and_oversized_projection_refused():
    s=forecast_state();raw=canonical(analytics_projection(s))
    for bad in [raw.replace(b'"schema":',b'"schema":"duplicate","schema":'),b' '*8193]:
        with pytest.raises(ValueError):read_analytics_projection(bad,now=s['published_at'])
