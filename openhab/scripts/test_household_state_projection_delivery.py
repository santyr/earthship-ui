import pytest
from household.state_projection_delivery import deliver_openhab_projection,ITEM
from household.state_publication import publish_household_state
from test_household_state_publication import Publication


def setup(tmp_path):
    state=Publication().state()
    publish_household_state(state,store=tmp_path,expected_current_id=None,guard=lambda:None)
    return state


def test_fixed_observational_delivery_confirms_exact_committed_state(tmp_path):
    import json
    state=setup(tmp_path);values={};calls=[]
    def update(item,raw):calls.append(item);values[item]=raw
    result=deliver_openhab_projection(tmp_path,update_state=update,read_state=values.get,clock_now=lambda:state['published_at'],guard=lambda:None)
    assert calls==[ITEM]
    assert result['status']=='confirmed' and result['state_id']==state['state_id']
    assert json.loads(values[ITEM])['state_id']==state['state_id']
    assert result['automatic_actuation'] is False


def test_readback_mismatch_never_confirms(tmp_path):
    state=setup(tmp_path)
    with pytest.raises(ValueError,match='readback'):
        deliver_openhab_projection(tmp_path,update_state=lambda *a:None,read_state=lambda *a:'{}',clock_now=lambda:state['published_at'],guard=lambda:None)


def test_pointer_change_after_delivery_is_superseded(tmp_path):
    state=setup(tmp_path);values={}
    def update(item,raw):
        values[item]=raw
        newer=Publication().state(state)
        publish_household_state(newer,store=tmp_path,expected_current_id=state['state_id'],guard=lambda:None)
    result=deliver_openhab_projection(tmp_path,update_state=update,read_state=values.get,clock_now=lambda:state['published_at'],guard=lambda:None)
    assert result['status']=='superseded' and result['readback_verified'] is True


def test_transport_failure_never_becomes_success(tmp_path):
    state=setup(tmp_path)
    def fail(*args):raise TimeoutError('uncertain transport')
    with pytest.raises(TimeoutError):
        deliver_openhab_projection(tmp_path,update_state=fail,read_state=lambda *a:pytest.fail('no read after failed update'),clock_now=lambda:state['published_at'],guard=lambda:None)


def test_expiry_during_delivery_never_confirms_fresh_projection(monkeypatch):
    import household.state_projection_delivery as delivery
    from test_household_state_openhab_views import forecast_state
    state=forecast_state();values={};times=iter([state['published_at'],state['forecast']['valid_until']])
    monkeypatch.setattr(delivery,'read_current',lambda store:state)
    result=deliver_openhab_projection('/unused',update_state=lambda item,raw:values.update({item:raw}),read_state=values.get,clock_now=lambda:next(times),guard=lambda:None)
    assert result['status']=='expired_after_delivery'
    assert result['readback_verified'] is True
