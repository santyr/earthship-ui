"""Actual thermal kernels over synthetic custody; no physical qualification."""
from datetime import timedelta
import pytest
from test_household_thermal_preparation import case,source_context,originals,prepared,numeric_calls
from household.shared_thermal_origin import read_shared_thermal_origin,POPULATION
from household.state_publication import assemble_household_state,publish_household_state


def published(case):
    session,_,_,value,physical=prepared(case)
    state=session.publish(physical_state=physical,store=case[1].store,maximum_store_bytes=16*1024**2)
    return session,value,state


def test_fixed_confirmed_origin_retains_predictions_without_inference(case):
    with numeric_calls() as calls:
        session,value,state=published(case);assert calls['numeric']==1
        root=case[1].store;before={str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()}
        origin=read_shared_thermal_origin(root,state['state_id'],guard=lambda:None)
        assert calls['numeric']==1
        assert origin['forecast_population']==POPULATION
        assert origin['origin']['cohort']['air_sensor_epoch']==value['thermal']['capture']['candidate']['fit']['sensor_epochs']['air']
        for h,row in origin['origin']['by_horizon'].items():
            assert row['predictions_f']['model']==value['thermal']['capture']['output']['trajectory'][int(h)-1]['air_f']
        assert before=={str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()}
        case[1].now[0]+=timedelta(seconds=1)
        newer=assemble_household_state(snapshot=state['snapshot'],forecast=None,advisories=None,history={},
            applicability={},previous_state=state,now=case[1].now[0].isoformat())
        publish_household_state(newer,store=root,expected_current_id=state['state_id'],guard=lambda:None)
        assert read_shared_thermal_origin(root,state['state_id'],guard=lambda:None)==origin
        assert calls['numeric']==1 and origin['automatic_actuation'] is False


@pytest.mark.parametrize('damage',['confirmation','thermal_handoff','expired_confirmation'])
def test_missing_or_late_original_thermal_custody_refused(case,damage):
    from household.codec import loads,canonical,identity
    _,value,state=published(case);root=case[1].store
    marker=root/'state-emissions'/(state['state_id']+'.json')
    if damage=='confirmation':marker.unlink()
    elif damage=='thermal_handoff':
        (root/'weather-blobs'/(value['thermal']['handoff']['blob_sha256']+'.json')).unlink()
    else:
        body=loads(marker.read_bytes());body['confirmed_at']=state['forecast']['valid_until']
        body['confirmation_id']=identity({k:v for k,v in body.items() if k!='confirmation_id'})
        marker.write_bytes(canonical(body))
    with pytest.raises((ValueError,FileNotFoundError)):
        read_shared_thermal_origin(root,state['state_id'],guard=lambda:None)
