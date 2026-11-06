"""Original-output restoration over synthetic kernels; no physical qualification."""
from copy import deepcopy
from datetime import timedelta
from hashlib import sha256

import pytest
from household.codec import canonical,identity
from household.thermal_inputs import thermal_before_handoff
from household.thermal_result_originals import restore_thermal_result_original
from household.weather_originals import _thermal_result_payload
from test_household_thermal_preparation import case,source_context,originals,prepared
from test_household_thermal_intake import retained_weather,serving,selected


@pytest.fixture
def legacy(case):
    value=prepared(case)[3]['thermal'];bare=thermal_before_handoff(value)
    frozen=case[4]
    return bare,frozen,None,_thermal_result_payload(bare,sha256(frozen.content).hexdigest()),case[1].store


@pytest.fixture
def common(originals,tmp_path,monkeypatch,request):
    from test_household_common_weather_thermal import prepare
    _,frozen,c,_,weather,_,_,_,_,value=prepare(originals,tmp_path,monkeypatch,request)
    assert value['thermal_status']['available'],c.thermal_failures
    handed=value['thermal'];bare=thermal_before_handoff(handed)
    payload=_thermal_result_payload(bare,sha256(frozen.content).hexdigest(),weather_retention=handed['handoff']['weather_input_retention'])
    return bare,frozen,weather,payload,c.store


def forbid_kernels(frozen,monkeypatch):
    import native_thermal_forecast as native
    import household.common_thermal_weather as common
    from native_thermal_artifact import fit_profile
    def forbidden(*args,**kwargs):pytest.fail('restoration executed numerical inference')
    monkeypatch.setattr(native,'_numeric',forbidden)
    monkeypatch.setattr(native,'build_serving_capture',forbidden)
    monkeypatch.setattr(common,'build_capture',forbidden)
    monkeypatch.setattr(fit_profile(frozen.to_dict()['model_original']['candidate']['fit'])['model'],'rollout',forbidden)


@pytest.mark.parametrize('family',['legacy','common'])
def test_exact_original_capture_and_result_restored_without_handoff_or_inference(family,request,monkeypatch):
    bare,frozen,weather,payload,_=request.getfixturevalue(family)
    original=canonical(payload);forbid_kernels(frozen,monkeypatch)
    result=restore_thermal_result_original(payload,frozen=frozen,weather=weather)
    assert result==bare and canonical(payload)==original
    assert 'handoff' not in result and result['automatic_actuation'] is False
    result['capture']['output']['trajectory'][0]['air_f']+=1
    assert canonical(payload)==original


@pytest.mark.parametrize('damage',['capture_hash','thermal_hash','capsule','clock','output','shape','future-schema','actuation'])
def test_changed_retained_payload_cannot_reuse_original_identity(legacy,damage,monkeypatch):
    bare,frozen,weather,payload,_=legacy;value=deepcopy(payload);forbid_kernels(frozen,monkeypatch)
    if damage=='capture_hash':value['capture_sha256']='f'*64
    elif damage=='thermal_hash':value['thermal_id']='f'*64
    elif damage=='capsule':value['input_capsule_sha256']='f'*64
    elif damage=='clock':value['computed_at']='2030-01-01T00:00:00+00:00'
    elif damage=='output':value['output']['trajectory'][0]['air_f']+=1
    elif damage=='shape':value['retained_at']='2030-01-01T00:00:00+00:00'
    elif damage=='future-schema':value['schema']='earthship-thermal-result-original/v99'
    else:value['automatic_actuation']=True
    with pytest.raises(ValueError):restore_thermal_result_original(value,frozen=frozen,weather=weather)


@pytest.mark.parametrize('damage',['completion_clock','runtime','trajectory_clock','initial','confidence','output_authority'])
def test_resealed_invalid_output_still_fails_existing_domain_contract(legacy,damage,monkeypatch):
    from household.state_fields import clock
    bare,frozen,_,_,_=legacy;value=deepcopy(bare)
    if damage=='completion_clock':value['computed_at']=(clock(value['capture']['issued_at'])+timedelta(seconds=86)).isoformat()
    elif damage=='runtime':value['execution_runtime']['openhab/scripts/native_thermal_forecast.py']='f'*64
    elif damage=='trajectory_clock':value['capture']['output']['trajectory'][0]['at']='2030-01-01T00:00:00+00:00'
    elif damage=='initial':value['capture']['output']['initial']['air_f']+=1
    elif damage=='confidence':value['capture']['output']['confidence']='high'
    else:value['capture']['output']['automatic_actuation']=True
    value['capture']['capture_sha256']=identity({k:v for k,v in value['capture'].items() if k!='capture_sha256'})
    value['thermal_id']=identity({k:v for k,v in value.items() if k!='thermal_id'})
    payload=_thermal_result_payload(value,sha256(frozen.content).hexdigest())
    forbid_kernels(frozen,monkeypatch)
    with pytest.raises(ValueError):restore_thermal_result_original(payload,frozen=frozen)


def test_common_weather_retention_cannot_be_backdated_or_invented(common,monkeypatch):
    from household.state_fields import clock
    _,frozen,weather,payload,_=common;value=deepcopy(payload)
    ref=value['weather_input_retention']
    ref['retained_at']=(clock(value['issued_at'])+timedelta(seconds=1)).isoformat()
    ref['receipt_id']=identity({k:v for k,v in ref.items() if k!='receipt_id'})
    forbid_kernels(frozen,monkeypatch)
    with pytest.raises(ValueError):restore_thermal_result_original(value,frozen=frozen,weather=weather)


@pytest.fixture
def archive(common,tmp_path,monkeypatch):
    from test_household_original_parent_custody import copied
    from household.state_original_parent_custody import OriginalParentCustody
    from household.state_archive_catalog import signature
    from household import state_original_hash
    bare,frozen,weather,payload,store=common
    catalog,path,pin,object_id=copied(store,payload,tmp_path)
    def checked_hash(path,*,expected_signature,guard):
        guard();assert signature(path)==expected_signature
        return sha256(path.read_bytes()).hexdigest()
    # Unit custody fixtures may live on tmpfs; actual hint support has its own probe.
    monkeypatch.setattr(state_original_hash,'original_sha256',checked_hash)
    return OriginalParentCustody(catalog,snapshot_path=path,snapshot_sha256=pin),object_id,common


def test_independent_thermal_parent_proof_requires_no_combined_preparation(archive,monkeypatch):
    context,object_id,(bare,frozen,_,payload,_)=archive
    forbid_kernels(frozen,monkeypatch)
    monkeypatch.setattr('household.forecast_originals.read_preparation_original',lambda *a,**k:pytest.fail('combined preparation read'))
    result=context.validate_thermal_result(object_id)
    assert result['thermal_id']==bare['thermal_id'] and result['capture_sha256']==payload['capture_sha256']
    assert result['computed_at']==payload['computed_at'] and result['original_clock_qualified']
    assert result['original_input_captured_at']==frozen.to_dict()['captured_at']
    assert result['original_result_available_at'] is None
    assert result['parent_object_ids'] and result['original_read_paths']
    for name in ('original_signatures_substituted','numerical_inference_executed','retention_receipt_synthesized',
                 'publication_or_delivery_qualified','original_result_availability_qualified','complete_thermal_coverage_qualified','lifecycle_assigned',
                 'production_modified','collection_authorized','automatic_actuation'):
        assert result[name] is False


@pytest.mark.parametrize('side',['original','copy'])
def test_independent_result_same_byte_rewrite_refused(archive,side):
    context,object_id,_=archive;name=context.ids[object_id]
    path=(context.live if side=='original' else context.copied)/name
    path.write_bytes(path.read_bytes())
    with pytest.raises(ValueError,match='signature changed|parent changed'):
        context.validate_thermal_result(object_id)


def test_undeclared_thermal_parent_cannot_be_read(archive):
    context,object_id,_=archive
    context.rows[context.ids[object_id]]['required_paths']=[]
    with pytest.raises(ValueError,match='declared original blob parent'):
        context.validate_thermal_result(object_id)
