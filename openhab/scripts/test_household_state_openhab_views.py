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

def test_expired_projection_unavailable(monkeypatch):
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


def delivered_forecast(tmp_path,monkeypatch):
    """Real committed-state/delivery/transport path, with a disposable REST peer."""
    import json
    from household.state_publication import publish_household_state
    from household.state_projection_delivery import deliver_openhab_projection,ITEM
    from household.state_projection_transport import ProjectionTransport
    from openhab_runtime_io import ReadBudget
    state=forecast_state()
    publish_household_state(state,store=tmp_path,expected_current_id=None,guard=lambda:None)
    values={'BMS_SOC':'17 %','DCData_Current':'-4 A','Predicted_Low_SOC':'88'};calls=[]
    transport=ProjectionTransport(base='http://127.0.0.1:8080/rest',token_reader=lambda:'fixture',
        budget=ReadBudget(10,max_requests=4))
    def request(path,**kwargs):
        method=kwargs.get('method','GET');calls.append((method,path))
        if path=='/items/'+ITEM:
            return json.dumps(dict(name=ITEM,type='String',editable=False,tags=['household-state'])).encode()
        if path=='/links':return b'[]'
        assert path=='/items/'+ITEM+'/state'
        if method=='PUT':values[ITEM]=kwargs['raw'];return b''
        assert method=='GET';return values[ITEM].encode()
    monkeypatch.setattr(transport,'_request',request)
    transport.preflight(before_request=lambda:None)
    result=deliver_openhab_projection(tmp_path,
        update_state=lambda item,raw:transport.put(item,raw,before_request=lambda:None),
        read_state=lambda item:transport.read_state(item,before_request=lambda:None),
        clock_now=lambda:state['published_at'],guard=lambda:None)
    assert result['status']=='confirmed' and result['readback_verified']
    return state,values,calls,transport


def test_scalar_updates_not_atomic_decision(tmp_path,monkeypatch):
    from household.state_projection_reader import read_openhab_projection
    from household.state_projection_delivery import ITEM
    state,values,_,_=delivered_forecast(tmp_path,monkeypatch)
    raw=values[ITEM];fresh=read_openhab_projection(raw,now=state['published_at'])
    values['Predicted_Low_SOC']='1'
    assert read_openhab_projection(values[ITEM],now=state['published_at'])==fresh
    values['Predicted_Low_SOC']='99'
    stalled=read_openhab_projection(values[ITEM],now=state['forecast']['valid_until'])
    assert not stalled['available'] and not stalled['storage_available']
    assert values[ITEM]==raw


def test_forecast_does_not_overwrite_measured_item(tmp_path,monkeypatch):
    from household.state_projection_delivery import ITEM
    _,values,calls,_=delivered_forecast(tmp_path,monkeypatch)
    assert values['BMS_SOC']=='17 %' and values['DCData_Current']=='-4 A'
    assert [path for method,path in calls if method=='PUT']==['/items/'+ITEM+'/state']


def test_no_new_owner_permissions(tmp_path,monkeypatch):
    import pytest
    from household.state_projection_delivery import ITEM
    _,_,calls,transport=delivered_forecast(tmp_path,monkeypatch);before=list(calls)
    for item in ('BMS_SOC','OverrideSwitch','SouthOutlet_Outlet1_Switch'):
        with pytest.raises(ValueError):transport.put(item,'ON',before_request=lambda:None)
        with pytest.raises(ValueError):transport.read_state(item,before_request=lambda:None)
    assert calls==before
    assert calls==[('GET','/items/'+ITEM),('GET','/links'),
        ('PUT','/items/'+ITEM+'/state'),('GET','/items/'+ITEM+'/state')]


def test_storage_only_visible_from_its_own_availability_until_expiry():
    from household.codec import identity
    from household.forecast_contracts import seal_bundle, seal_product
    state = forecast_state()
    bundle = state['forecast']
    available = '2026-10-31T12:01:00+00:00'
    products = list(bundle['products'])
    i = next(i for i, p in enumerate(products) if p['target'] == 'reported_soc')
    products[i] = seal_product({**{k:v for k,v in products[i].items() if k not in ('schema','product_id')},
                                'available_at': available})
    state['forecast'] = seal_bundle({**{k:v for k,v in bundle.items() if k not in ('schema','bundle_id')},
                                     'products': products})
    state['advisories'] = None
    state['state_id'] = identity({k:v for k,v in state.items() if k != 'state_id'})
    for version in (1, 2):
        for now, expected in ((state['published_at'], False), (available, True), (products[i]['valid_until'], False)):
            projection = openhab_projection(state, now=now, version=version)
            assert projection['storage_available'] is expected
            assert (projection['minimum_soc_pct'] is not None) is expected
