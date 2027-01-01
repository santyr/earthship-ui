"""Synthetic admission/query fixtures; these do not qualify live publication."""
from datetime import timedelta
from pathlib import Path

import pytest
from test_native_model_serving_receipt import originals
from test_native_serving_forecast import context
from test_native_thermal_forecast import ISSUE
from household.codec import canonical,identity
from household.thermal_inputs import FrozenThermalInputs,freeze_thermal_inputs


@pytest.fixture
def source_context(tmp_path,originals,monkeypatch):
    import household.frozen_thermal as api
    forecasts,artifacts,candidate,model,inputs,kwargs,paths=context(tmp_path,originals,monkeypatch)
    real=api.source_signature
    # Fixtures use historical ISSUE; only test query file birth is synthetic.
    monkeypatch.setattr(api,'source_signature',lambda path:real(path)[:3]+[0,0])
    return model,inputs,kwargs['geometry'],tmp_path


def freeze(c,**changes):
    model,inputs,geometry,_=c
    args=dict(model=model,inputs=inputs,geometry=geometry,issue=ISSUE,inputs_available_by=ISSUE,
        input_snapshot_id='a'*64,source_receipt_sha256='b'*64,source_profile='compressed-v2',
        clock_now=lambda:ISSUE,guard=lambda:None)
    args.update(changes)
    return freeze_thermal_inputs(**args)


def reseal(frozen,value,*,buffers=None):
    value.pop('inputs_id');value['inputs_id']=identity(value)
    return FrozenThermalInputs(canonical(value),frozen.source_buffers if buffers is None else buffers)


@pytest.mark.parametrize('profile',['compressed-v2','segmented-v1'])
def test_frozen_sources_replay_without_files_or_prediction(source_context,monkeypatch,profile):
    c=source_context
    if profile=='segmented-v1':
        from test_native_temperature_segmented_integration import retained_inputs
        retained_inputs(c[3]/'segments',c[1],monkeypatch)
    import native_thermal_forecast as forecasts
    def forbidden(*args,**kwargs):pytest.fail('input capture executed numerical forecast')
    monkeypatch.setattr(forecasts,'build_serving_capture',forbidden)
    monkeypatch.setattr(forecasts,'_numeric',forbidden)
    frozen=freeze(c,source_profile=profile)
    assert len(frozen.source_buffers)==(4 if profile=='segmented-v1' else 3)
    assert all(set(row)=={'signature','bytes_sha256'} for row in frozen.to_dict()['native_sources'].values())
    assert frozen.verify_model(c[0],assessed_at=ISSUE,guard=lambda:None)
    assert frozen.verify_sources()
    for path,_ in frozen.source_buffers:Path(path).unlink()
    assert FrozenThermalInputs(frozen.content,frozen.source_buffers).to_dict()==frozen.to_dict()
    with pytest.raises((ValueError,OSError)):frozen.verify_sources()


@pytest.mark.parametrize('damage',['missing','bytes','extra','mutable','duplicate'])
def test_refuse_incomplete_or_mutable_original_buffers(source_context,damage):
    frozen=freeze(source_context);buffers=frozen.source_buffers
    if damage=='missing':buffers=buffers[:-1]
    elif damage=='bytes':buffers=((buffers[0][0],buffers[0][1]+b' '),)+buffers[1:]
    elif damage=='extra':buffers=buffers+(('/tmp/unrelated',b'{}'),)
    elif damage=='mutable':buffers=list(buffers)
    else:buffers=buffers+(buffers[0],)
    with pytest.raises(ValueError):FrozenThermalInputs(frozen.content,buffers)


@pytest.mark.parametrize('damage',['grid','path','clock','snapshot','model'])
def test_refuse_resealed_detached_inputs(source_context,damage):
    frozen=freeze(source_context);value=frozen.to_dict()
    if damage=='grid':value['inputs']['origin_temperatures']['roles']['air']['grid'][0][1]['temperatureF']+=1
    elif damage=='path':value['inputs']['native_source_paths']['air']='/tmp/another-query'
    elif damage=='clock':value['inputs_available_by']=(ISSUE-timedelta(seconds=61)).isoformat()
    elif damage=='snapshot':value['input_snapshot_id']='not-a-digest'
    else:value['model_original']['candidate']['fit']['coefficients'][0]+=1
    with pytest.raises(ValueError):reseal(frozen,value)


def test_snapshot_precedes_callbacks_and_rejects_expired_opportunity(source_context):
    c=source_context;original=c[1]['forecast']['rows'][0]['tempF'];changed=[]
    def mutate():
        if not changed:c[1]['forecast']['rows'][0]['tempF']+=1;changed.append(True)
    frozen=freeze(c,guard=mutate)
    assert frozen.to_dict()['inputs']['forecast']['rows'][0]['tempF']==original
    with pytest.raises(ValueError):freeze(c,clock_now=lambda:ISSUE+timedelta(microseconds=1))


def test_dictionary_model_grants_no_authority(source_context):
    with pytest.raises((ValueError,TypeError)):freeze(source_context,model=source_context[0].candidate)


def test_segment_child_and_raw_grid_are_both_required(source_context,monkeypatch):
    from test_native_temperature_segmented_integration import retained_inputs
    c=source_context;retained_inputs(c[3]/'segments',c[1],monkeypatch)
    frozen=freeze(c,source_profile='segmented-v1')
    with pytest.raises(ValueError):FrozenThermalInputs(frozen.content,frozen.source_buffers[:-1])
    value=frozen.to_dict();value['inputs']['origin_temperatures']['roles']['mass']['grid'][0][1]['temperatureF']+=1
    with pytest.raises(ValueError):reseal(frozen,value)


def test_source_change_during_capture_is_refused(source_context,monkeypatch):
    import household.thermal_inputs as api
    real=api._private_file;changed=[]
    def moving(path,maximum):
        result=real(path,maximum)
        if not changed:path.write_bytes(path.read_bytes()+b' ');changed.append(True)
        return result
    monkeypatch.setattr(api,'_private_file',moving)
    with pytest.raises(ValueError):freeze(source_context)


def test_changed_original_model_is_refused(source_context):
    from household.codec import loads
    model=source_context[0];path=Path(loads(model._selection._encoded)['candidate_path'])
    path.write_bytes(path.read_bytes()+b' ')
    with pytest.raises((ValueError,OSError)):freeze(source_context)


def test_optional_conditioning_preserves_and_rechecks_originals(source_context,monkeypatch):
    import test_thermal_weather_conditioning as fixture
    from thermal_weather_source import collect_context
    c=source_context;monkeypatch.setattr(fixture,'ISSUE',ISSUE)
    args,_=fixture.bound_fixture(c[3]/'weather',monkeypatch,forecast=c[1]['forecast'],
        geometry=c[2],sensor_epoch=c[0].candidate['fit']['sensor_epochs']['outdoor'])
    proof=collect_context(**args)
    frozen=freeze(c,weather_conditioning=proof)
    assert frozen.to_dict()['weather_conditioning']==proof
    assert frozen.verify_dependencies(c[0],assessed_at=ISSUE,guard=lambda:None)
    ref=proof['admission']['originals'][0];path=Path(ref['path']);path.write_bytes(path.read_bytes()+b' ')
    with pytest.raises((ValueError,OSError)):frozen.verify_dependencies(c[0],assessed_at=ISSUE,guard=lambda:None)
    with pytest.raises((ValueError,OSError)):freeze(c,weather_conditioning=proof)
