import unittest
import test_household_state_publication as fixture
from household.state_views import openhab_projection
class Views(unittest.TestCase):
    def test_projection_keeps_parent_and_unknown_forecast(self):
        state=fixture.Publication().state();p=openhab_projection(state,now=state['published_at'])
        self.assertEqual(p['state_id'],state['state_id']);self.assertEqual(p['status'],'unavailable');self.assertIsNone(p['minimum_soc_pct'])


def forecast_state():
    import json
    from pathlib import Path
    return json.loads((Path(__file__).resolve().parents[2]/'tests/fixtures/shared-state-full-forecast.json').read_bytes())

def test_v2_projection_includes_initial_low_without_mutating_forecast():
    from copy import deepcopy
    from household.forecast_contracts import seal_product,seal_bundle
    from household.codec import identity
    state=forecast_state();bundle=state['forecast']
    products=[]
    for product in bundle['products']:
        if product['target']=='reported_soc':
            product=seal_product({**{k:v for k,v in product.items() if k not in ('schema','product_id')},'initial_value':9})
        products.append(product)
    state['forecast']=seal_bundle({**{k:v for k,v in bundle.items() if k not in ('schema','bundle_id')},'products':products})
    state['advisories']=None
    state['state_id']=identity({k:v for k,v in state.items() if k!='state_id'})
    before=deepcopy(state);projection=openhab_projection(state,now=state['published_at'],version=2)
    assert projection['minimum_soc_pct']==9
    assert projection['minimum_at']==state['forecast']['origin']
    assert projection['bundle_id']==state['forecast']['bundle_id']
    assert projection['projection_id']==identity({k:v for k,v in projection.items() if k!='projection_id'})
    assert state==before

def test_v2_expired_product_is_unavailable_without_forecast_evaluation(monkeypatch):
    import household.forecast_graph as graph
    monkeypatch.setattr(graph,'evaluate_forecast_products',lambda **kw:(_ for _ in ()).throw(AssertionError('projection called model')))
    state=forecast_state();projection=openhab_projection(state,now=state['forecast']['valid_until'],version=2)
    assert projection['storage_available'] is False
    assert projection['minimum_soc_pct'] is None
    assert projection['advice_available'] is False and projection['advice'] is None
    assert projection['automatic_actuation'] is False

def test_projection_version_is_explicit_and_v1_remains_original():
    import pytest
    state=fixture.Publication().state()
    assert openhab_projection(state,now=state['published_at'])['schema']=='earthship-household-state-projection/v1'
    for version in (True,0,3,'2'):
        with pytest.raises(ValueError):openhab_projection(state,now=state['published_at'],version=version)

def test_v2_advice_is_exact_same_state_report_and_expires_independently():
    from household.advisories import coordinate_advice
    from household.codec import identity
    state=forecast_state();now=state['published_at']
    advice=coordinate_advice(snapshot=state['snapshot'],forecast_bundle=state['forecast'],policy={'approved':False},candidate_scenarios=[],capability_registry={},previous_report=None,now=now)
    state['advisories']=advice
    state['state_id']=identity({k:v for k,v in state.items() if k!='state_id'})
    projection=openhab_projection(state,now=now,version=2)
    assert projection['advice']==advice
    assert projection['advisory_id']==advice['advisory_id']
    assert projection['advice']['bundle_id']==projection['bundle_id']
    assert projection['advice_valid_until']==advice['valid_until']
    projection['advice']['suggestions'].append({'text':'changed','domains':[]})
    assert state['advisories']==advice
    expired=openhab_projection(state,now=advice['valid_until'],version=2)
    assert expired['advice'] is None and expired['advice_available'] is False
    assert expired['advisory_id']==advice['advisory_id']


def test_projection_no_model_call(monkeypatch):
    """Fresh projections use retained products, with no graph or advice evaluation."""
    from copy import deepcopy
    import household.forecast_graph as graph
    import household.advisories as advisories
    def forbidden(**kwargs):raise AssertionError('projection evaluated a forecast or advisory')
    monkeypatch.setattr(graph,'evaluate_forecast_products',forbidden)
    monkeypatch.setattr(advisories,'coordinate_advice',forbidden)
    state=forecast_state();before=deepcopy(state)
    for version in (1,2):
        projected=openhab_projection(state,now=state['published_at'],version=version)
        assert projected['status']=='available' and projected['storage_available'] is True
        assert projected['automatic_actuation'] is False
    assert state==before


def test_projection_ids_match():
    state=forecast_state();bundle=state['forecast'];storage=next(p for p in bundle['products'] if p['target']=='reported_soc')
    projection=openhab_projection(state,now=state['published_at'],version=2)
    assert projection['state_id']==state['state_id']
    assert projection['snapshot_id']==state['snapshot']['snapshot_id']==bundle['input_snapshot_id']==storage['input_snapshot_id']
    assert projection['bundle_id']==bundle['bundle_id']
    assert projection['scenario_id']==bundle['scenario_id']==storage['scenario_id']
    assert projection['product_id']==storage['product_id']
    assert projection['issued_at']==bundle['origin'] and projection['valid_until']==bundle['valid_until']


def test_scalar_updates_not_atomic_decision():
    """Independent compatibility values cannot replace the original Item."""
    from datetime import datetime
    from household.codec import canonical
    from openhab_sanity_check import shared_forecast_problem

    state = forecast_state()
    p = openhab_projection(state, now=state['published_at'], version=2)
    now = datetime.fromisoformat(p['evaluated_at']).timestamp()
    assert shared_forecast_problem(canonical(p), now) is None
    scalars = {}
    for name in ('minimum_soc_pct', 'minimum_at', 'issued_at', 'valid_until'):
        scalars[name] = p[name]
        assert shared_forecast_problem(canonical(scalars), now) is not None
        assert shared_forecast_problem(str(p[name]), now) is not None


def test_forecast_does_not_overwrite_measured_item(monkeypatch):
    from household import state_projection_delivery as delivery
    state = forecast_state()
    monkeypatch.setattr(delivery, 'read_current', lambda _: state)
    measured = {'BMS_SOC': '41', 'BMS_SOC_Evidence_JSON': 'original', 'DCData_Current': '-7'}
    registry = dict(measured)
    writes = []

    def update(name, raw):
        writes.append(name)
        registry[name] = raw

    for at in (state['published_at'], state['forecast']['valid_until']):
        delivery.deliver_openhab_projection(
            '/unused', update_state=update, read_state=registry.get,
            clock_now=lambda: at, guard=lambda: None)
    assert writes == ['Household_State_Projection_JSON'] * 2
    del registry['Household_State_Projection_JSON']
    assert registry == measured


def test_expired_projection_unavailable():
    from datetime import datetime
    from household.codec import canonical
    from household.state_projection_reader import read_openhab_projection
    from openhab_sanity_check import shared_forecast_problem
    state = forecast_state()
    p = openhab_projection(state, now=state['published_at'], version=2)
    raw = canonical(p)
    deadline = datetime.fromisoformat(p['valid_until']).timestamp()
    assert shared_forecast_problem(raw, deadline - .001) is None
    assert 'expired' in shared_forecast_problem(raw, deadline)
    stale = read_openhab_projection(raw, now=p['valid_until'])
    assert not any(stale[k] for k in ('available', 'storage_available', 'advice_available'))
    assert canonical(stale['projection']) == raw


def test_no_new_owner_permissions():
    import pytest
    from household.codec import canonical, identity
    from household.state_projection_reader import read_openhab_projection
    state = forecast_state()
    now = state['published_at']
    p = openhab_projection(state, now=now, version=2)
    assert read_openhab_projection(canonical(p), now=now)['automatic_actuation'] is False
    for addition in ({'automatic_actuation': True}, {'command': 'ON'}, {'capabilities': ['switch']}):
        altered = {**p, **addition}
        del altered['projection_id']
        altered['projection_id'] = identity(altered)
        with pytest.raises(ValueError, match='observational projection'):
            read_openhab_projection(canonical(altered), now=now)
