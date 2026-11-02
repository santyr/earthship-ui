import json
import pytest
from household.state_projection_transport import ProjectionTransport,ITEM
from openhab_runtime_io import ReadBudget


def transport(monkeypatch,*,item=None,links=None):
    value=ProjectionTransport(base='http://127.0.0.1:8080/rest',token_reader=lambda:'test',budget=ReadBudget(10,max_requests=4))
    calls=[]
    def request(path,**kw):
        calls.append((path,kw.get('method','GET')))
        if path=='/items/'+ITEM:return json.dumps(item or dict(name=ITEM,type='String',editable=False,tags=['household-state'])).encode()
        if path=='/links':return json.dumps(links or []).encode()
        return b'{}'
    monkeypatch.setattr(value,'_request',request)
    return value,calls


def test_fixed_state_endpoint_only_after_ownership_preflight(monkeypatch):
    value,calls=transport(monkeypatch)
    with pytest.raises(ValueError):value.put(ITEM,'{}',before_request=lambda:None)
    value.preflight(before_request=lambda:None)
    value.put(ITEM,'{}',before_request=lambda:None)
    assert value.read_state(ITEM,before_request=lambda:None)=='{}'
    assert calls==[('/items/'+ITEM,'GET'),('/links','GET'),('/items/'+ITEM+'/state','PUT'),('/items/'+ITEM+'/state','GET')]
    approved_calls=list(calls)
    for item in ('OverrideSwitch','Forecast_Temp','BMS_SOC'):
        with pytest.raises(ValueError):value.put(item,'ON',before_request=lambda:None)
        with pytest.raises(ValueError):value.read_state(item,before_request=lambda:None)
    with pytest.raises(ValueError):value.put(ITEM,'x'*16385,before_request=lambda:None)
    assert calls==approved_calls


@pytest.mark.parametrize('damage',['managed','number','channel','missing_tag'])
def test_nonobservational_owner_or_channel_is_refused(monkeypatch,damage):
    item=dict(name=ITEM,type='String',editable=False,tags=['household-state']);links=[]
    if damage=='managed':item['editable']=True
    elif damage=='number':item['type']='Number'
    elif damage=='missing_tag':item['tags']=[]
    else:links=[dict(itemName=ITEM,channelUID='test:device:channel')]
    value,_=transport(monkeypatch,item=item,links=links)
    with pytest.raises(ValueError):value.preflight(before_request=lambda:None)
    assert value.checked==set()
