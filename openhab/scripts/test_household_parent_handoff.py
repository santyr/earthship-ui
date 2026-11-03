"""Reproduce missing derived-parent custody at the early thermal handoff."""
from copy import deepcopy
from datetime import timedelta
from hashlib import sha256
import pytest
from test_household_common_weather_thermal import prepare, originals, retained_weather, serving, selected
from household.codec import loads,identity
from household.state_fields import clock

class Interrupted(BaseException):pass

def test_weather_parent_is_durable_before_any_sibling_work(originals,tmp_path,monkeypatch,request):
    import household.weather_originals as source
    original=source.retain_thermal_result
    saved=[]
    def interrupt_after_handoff(*args,**kwargs):
        result=original(*args,**kwargs)
        payload=loads(source._read_input_blob(kwargs['store'],result['handoff']))
        assert payload.get('weather_parent')==result['capture']['weather_parent'], 'early durable thermal handoff loses the derived weather parent before root commit'
        assert payload['schema']=='earthship-thermal-result-original/v2'
        assert result['handoff']['schema']=='earthship-retained-thermal-result/v2'
        assert payload['weather_input_retention']==kwargs['weather_retention']==result['handoff']['weather_input_retention']
        saved.append((result,args[1],kwargs,payload))
        raise Interrupted('stop after durable thermal handoff, before energy or full weather')
    monkeypatch.setattr(source,'retain_thermal_result',interrupt_after_handoff)
    with pytest.raises(Interrupted):prepare(originals,tmp_path,monkeypatch,request)
    result,frozen,kwargs,payload=saved[0];store=kwargs['store']
    from household.state_publication import read_current
    assert read_current(store)['forecast'] is None
    from household.state_archive_catalog import capture
    catalog=capture(store);row=next(r for r in catalog['objects'] if r['path']=='weather-blobs/'+result['handoff']['blob_sha256']+'.json')
    assert set(row['required_paths'])=={'weather-blobs/'+result['handoff']['input_capsule_sha256']+'.json',
        'weather-blobs/'+payload['weather_input_retention']['blob_sha256']+'.json'}
    # A fresh reader can independently replay the actual durable weather parent
    # using the literal preissue weather capsule, after the injected interruption.
    from household.common_thermal_weather import replay_parent
    weather=source.read_weather_inputs(store,payload['weather_input_retention'])
    assert replay_parent(payload['weather_parent'],frozen,weather,guard=lambda:None)
    bare=source.read_thermal_result_handoff(store,result)
    before={str(p):sha256(p.read_bytes()).hexdigest() for p in store.rglob('*') if p.is_file()}
    late=min(clock(r['validUntil']) for r in frozen.to_dict()['inputs']['current'].values())+timedelta(seconds=1)
    with pytest.raises(ValueError,match='expired before publication'):
        original(bare,frozen,**(kwargs|dict(clock_now=lambda:late)))
    with pytest.raises(ValueError,match='unhanded'):
        original(result,frozen,**kwargs)
    from household.thermal_inputs import validate_thermal_preparation
    for damage in ('receipt','capsule','future','parent'):
        changed=deepcopy(result)
        ref=changed['handoff']['weather_input_retention']
        if damage=='receipt':ref['receipt_id']='f'*64
        elif damage=='capsule':ref['blob_sha256']='f'*64;ref.pop('receipt_id');ref['receipt_id']=identity(ref)
        elif damage=='future':ref['retained_at']=(clock(payload['issued_at'])+timedelta(seconds=1)).isoformat();ref.pop('receipt_id');ref['receipt_id']=identity(ref)
        else:
            parent=changed['capture']['weather_parent'];parent['prefix']['points'][0]['value_f']+=1
            for body,key in ((parent['prefix'],'prefix_id'),(parent,'parent_id'),(changed['capture'],'capture_sha256')):
                body.pop(key);body[key]=identity(body)
        if damage=='capsule':
            changed['handoff']['blob_sha256']=sha256(source.canonical(source._thermal_result_payload(
                bare,changed['handoff']['input_capsule_sha256'],weather_retention=ref))).hexdigest()
        changed['handoff'].pop('receipt_id');changed['handoff']['receipt_id']=identity(changed['handoff'])
        changed.pop('thermal_id');changed['thermal_id']=identity(changed)
        with pytest.raises(ValueError):validate_thermal_preparation(changed,frozen,weather=weather)
    assert before=={str(p):sha256(p.read_bytes()).hexdigest() for p in store.rglob('*') if p.is_file()}
