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


@pytest.mark.parametrize('failure,phase,reason',[
    ('owner','preflight','selection_changed'),
    ('deadline','preflight','timeout'),
    ('state','projection','state_changed'),
    ('write','update','io_error'),
    ('after','after_update','selection_changed'),
    ('read','readback','timeout'),
    ('different','verify','readback_mismatch'),
    ('private','verify','validation_refused'),
])
def test_delivery_diagnostic_tracks_uncertain_writes_without_retries(monkeypatch,failure,phase,reason):
    from household import state_projection_transport as api, state_projection_delivery as delivery
    calls=[]
    def preflight(self,**kwargs):
        if failure=='owner':raise ValueError('selected source-only owner changed')
        if failure=='deadline':raise ValueError('capture read deadline exceeded')
    def put(self,item,raw,**kwargs):
        calls.append('put')
        if failure=='write':raise OSError('private data')
    def read(self,item,**kwargs):
        calls.append('read')
        if failure=='read':raise TimeoutError('private path')
        return 'different'
    def deliver(store,*,update_state,read_state,guard,**kwargs):
        if failure=='state':raise ValueError('selected household state changed before projection delivery')
        update_state(ITEM,'{}')
        guard()
        read_state(ITEM)
        if failure=='different':raise ValueError('OpenHAB projection readback differs')
        raise ValueError('private'*20000)
    def guard():
        if failure=='after':raise ValueError('selected source-only owner changed')
    monkeypatch.setattr(ProjectionTransport,'preflight',preflight)
    monkeypatch.setattr(ProjectionTransport,'put',put)
    monkeypatch.setattr(ProjectionTransport,'read_state',read)
    monkeypatch.setattr(delivery,'deliver_openhab_projection',deliver)
    result=api.attempt_committed_projection('/unused',guard=guard,clock_now=lambda:None)
    assert result==dict(status='FAILED_AFTER_STATE_PUBLICATION',automatic_actuation=False,
                        failure=dict(phase=phase,code=reason))
    assert calls==([] if phase in ('preflight','projection') else
                   ['put'] if phase in ('update','after_update') else ['put','read'])


def test_delivery_does_not_suppress_unexpected_programming_errors(monkeypatch):
    from household import state_projection_transport as api
    def broken(*args,**kwargs):raise TypeError('bug')
    monkeypatch.setattr(api,'publish_committed_projection',broken)
    with pytest.raises(TypeError,match='bug'):
        api.attempt_committed_projection('/unused',guard=lambda:None,clock_now=lambda:None)
