"""Common thermal parent wiring; synthetic admission/query clocks only."""
from datetime import timedelta
from pathlib import Path

import pytest
from test_household_thermal_inputs import source_context,originals,freeze
from test_household_forecast_intake import intake
from test_native_thermal_forecast import ISSUE
from household.codec import canonical,identity
from household.source_handoff import FrozenForecastIntake,FORECAST_INTAKE_SCHEMA_V2
from household.source_handoff_worker import capture_forecast_inputs,_qualified_intake
from household.weather_originals import retain_thermal_inputs,retain_forecast_inputs,read_forecast_inputs,retained_input_reads


@pytest.fixture
def case(source_context,monkeypatch):
    c=source_context
    from household.codec import loads
    selected_model=loads(c[0]._selection._encoded)
    producer={key:selected_model[key] for key in ('stage','deployment_sha256')}
    common=intake(c[3]/'common',monkeypatch,native=c[1]['forecast'],producer=producer)
    frozen,reference,weather=capture_forecast_inputs(common.item,**common.args)
    common.now[0]=ISSUE
    args=dict(input_snapshot_id=frozen.to_dict()['input_snapshot']['snapshot_id'],
        source_receipt_sha256=common.document['sources']['power_receipt']['receipt_sha256'])
    thermal=freeze(c,**args)
    thermal_ref=retain_thermal_inputs(thermal,store=common.store,clock_now=lambda:ISSUE,guard=lambda:None)
    return c,common,frozen,reference,thermal,thermal_ref,args


def bind(case,**changes):
    _,common,frozen,_,thermal,reference,_=case
    args=dict(thermal=thermal,reference=reference,captured_at=ISSUE.isoformat())
    args.update(changes);return frozen.bind_thermal(**args)


def retain(case,frozen):
    return retain_forecast_inputs(frozen,store=case[1].store,clock_now=lambda:ISSUE,guard=lambda:None)


def reseal(value):
    value.pop('inputs_id');value['inputs_id']=identity(value);return FrozenForecastIntake(canonical(value))


def test_v2_binds_same_snapshot_receipt_issue_and_native_forcing(case):
    _,common,old,old_ref,thermal,_,_=case
    old_bytes=old.content;frozen=bind(case);value=frozen.to_dict()
    assert value['schema']==FORECAST_INTAKE_SCHEMA_V2
    assert value['input_snapshot']==old.to_dict()['input_snapshot']
    assert frozen.validate_thermal(thermal)
    reference=retain(case,frozen)
    assert read_forecast_inputs(common.store,reference)==frozen
    assert read_forecast_inputs(common.store,old_ref).content==old_bytes
    assert old.content==old_bytes and old.to_dict()['schema']=='earthship-frozen-forecast-intake/v1'
    with pytest.raises(ValueError):old.validate_thermal(thermal)
    with pytest.raises(ValueError):frozen.bind_thermal(thermal,case[5],captured_at=ISSUE.isoformat())


@pytest.mark.parametrize('damage',['snapshot','receipt','forcing'])
def test_detached_original_thermal_parent_refused(case,damage):
    c,_,_,_,_,_,args=case;args=dict(args)
    if damage=='snapshot':args['input_snapshot_id']='1'*64
    elif damage=='receipt':args['source_receipt_sha256']='2'*64
    else:
        from google_weather_fixtures import forecast
        c[1]['forecast']=forecast(ISSUE,temperature_f=64.)
    thermal=freeze(c,**args)
    reference=retain_thermal_inputs(thermal,store=case[1].store,clock_now=lambda:ISSUE,guard=lambda:None)
    with pytest.raises(ValueError,match='common thermal'):bind(case,thermal=thermal,reference=reference)


@pytest.mark.parametrize('damage',['before_retention','future_capture','parent_none','wrong_receipt','regressing_capture'])
def test_causal_closed_common_parent_required(case,damage):
    reference=case[5];thermal=case[4];at=ISSUE.isoformat()
    if damage=='before_retention':at=(ISSUE-timedelta(microseconds=1)).isoformat()
    elif damage=='future_capture':at=(ISSUE+timedelta(microseconds=1)).isoformat()
    elif damage=='parent_none':thermal=None
    elif damage=='wrong_receipt':
        from copy import deepcopy
        reference=deepcopy(reference);reference['inputs_id']='3'*64
        reference.pop('receipt_id');reference['receipt_id']=identity(reference)
    else:at=(ISSUE-timedelta(seconds=2)).isoformat()
    with pytest.raises(ValueError):bind(case,thermal=thermal,reference=reference,captured_at=at)


def test_v2_explicit_thermal_absence_keeps_v1_parent_behavior(case):
    value=case[2].to_dict();value.update(schema=FORECAST_INTAKE_SCHEMA_V2,thermal_retention=None)
    frozen=reseal(value);assert frozen.validate_thermal(None)
    with pytest.raises(ValueError):frozen.validate_thermal(case[4])
    reference=retain(case,frozen)
    assert read_forecast_inputs(case[1].store,reference)==frozen


def test_nested_retained_bytes_checked_even_in_lease_cache(case):
    frozen=bind(case);reference=retain(case,frozen)
    with retained_input_reads():
        assert read_forecast_inputs(case[1].store,reference)==frozen
        pin=case[5]['sources'][0]['blob']['blob_sha256']
        (case[1].store/'weather-blobs'/(pin+'.json')).unlink()
        with pytest.raises((ValueError,OSError)):read_forecast_inputs(case[1].store,reference)


@pytest.mark.parametrize('child',['capsule','query'])
def test_qualified_point_checks_include_every_thermal_blob_without_decoding(case,monkeypatch,child):
    from household.snapshot import HouseholdSnapshot
    frozen=bind(case);reference=retain(case,frozen);body=frozen.to_dict();calls=[]
    snapshot=HouseholdSnapshot(canonical(body['input_snapshot']))
    qualified=_qualified_intake(frozen,reference,store=case[1].store,snapshot=snapshot,runtime={},original_replay=None,
        source_check=lambda:calls.append(1),full_check=lambda:None,now=ISSUE.isoformat())
    expected={reference['blob_sha256'],case[5]['capsule']['blob_sha256'],*(r['blob']['blob_sha256'] for r in case[5]['sources'])}
    assert {path.stem for path,_ in qualified._input_bindings}==expected
    def forbidden(*args,**kwargs):pytest.fail('point check decoded frozen intake')
    monkeypatch.setattr(FrozenForecastIntake,'to_dict',forbidden)
    assert qualified.verify_source()
    pin=case[5]['capsule']['blob_sha256'] if child=='capsule' else case[5]['sources'][0]['blob']['blob_sha256']
    path=case[1].store/'weather-blobs'/(pin+'.json');path.write_bytes(path.read_bytes()+b' ')
    with pytest.raises(ValueError,match='pre-issue inputs changed'):qualified.verify_source()
    assert calls


# Registered weather fixtures retain all original model/admission constructors.
from test_independent_weather_custody import retained_weather,serving,selected


def weather_thermal_case(originals,tmp_path,monkeypatch,request):
    from datetime import datetime
    import test_native_serving_forecast as native
    import household.thermal_inputs as thermal_api
    # Weather's stock January fixtures precede the native September fit. Build
    # both weather training/admission and source archives on a later synthetic
    # timeline, preserving every genuine constructor and chronology check.
    import learning_fixtures as learning
    import test_probabilistic as marginal
    import test_production_forecast as production
    import test_production_selection as selection
    import test_independent_weather_custody as custody
    from test_installed_shade_inputs import EPOCHS
    # Both fixture families must describe the same physical outdoor sensor.
    # Set it before weather fitting/admission/source construction; never alter
    # already-fitted artifacts or bypass the common parent epoch check.
    for module in (learning,selection,custody):monkeypatch.setattr(module,'EPOCH',EPOCHS['outdoor'])
    original_receipt=learning.receipt
    def same_sensor_receipt(target,celsius=12,epoch=EPOCHS['outdoor']):
        return original_receipt(target,celsius,epoch)
    monkeypatch.setattr(learning,'receipt',same_sensor_receipt)
    base=ISSUE.replace(hour=0,minute=0,second=0,microsecond=0)-timedelta(days=14)
    now=base+timedelta(days=15,hours=9,minutes=30)
    for module in (learning,marginal,production,selection):monkeypatch.setattr(module,'T',base)
    for module in (production,selection,custody):monkeypatch.setattr(module,'NOW',now)
    original=production.original
    def dated_original(init=None,**kwargs):return original(init=base+timedelta(days=15) if init is None else init,**kwargs)
    monkeypatch.setattr(production,'original',dated_original);monkeypatch.setattr(custody,'original',dated_original)
    retained=request.getfixturevalue('retained_weather');owner=retained['owner'];forcing=retained['frozen'].to_dict()['native_forecast']
    origin=datetime.fromisoformat(forcing['origin']);root=tmp_path/'thermal';root.mkdir(mode=0o700)
    monkeypatch.setattr(native,'ISSUE',origin)
    _,_,_,model,inputs,kwargs,_=native.context(root,originals,monkeypatch)
    inputs['forecast']=forcing
    import household.frozen_thermal as capsule
    signature=capsule.source_signature
    monkeypatch.setattr(capsule,'source_signature',lambda p:signature(p)[:3]+[0,0])
    from household.codec import loads
    selected_model=loads(model._selection._encoded)
    producer={key:selected_model[key] for key in ('stage','deployment_sha256')}
    common=intake(tmp_path/'common-weather',monkeypatch,native=forcing,producer=producer,source_overrides=dict(power_receipt=retained['receipt']))
    common.args['producer_revision']=retained['snapshot']['code_revision']
    owner.clock=common.args['clock_now'];owner.owner.clock=owner.clock
    old,_,weather=capture_forecast_inputs(common.item,**(common.args|dict(weather_owner=owner)))
    assert weather is not None
    common.now[0]=origin
    thermal=thermal_api.freeze_thermal_inputs(model=model,inputs=inputs,geometry=kwargs['geometry'],issue=origin,
        inputs_available_by=origin,input_snapshot_id=old.to_dict()['input_snapshot']['snapshot_id'],
        source_receipt_sha256=retained['receipt']['receipt_sha256'],source_profile='compressed-v2',clock_now=lambda:origin,guard=lambda:None)
    reference=retain_thermal_inputs(thermal,store=common.store,clock_now=lambda:origin,guard=lambda:None)
    frozen=old.bind_thermal(thermal,reference,captured_at=origin.isoformat(),weather=weather)
    assert frozen.validate_thermal(thermal,weather)
    with pytest.raises(ValueError):frozen.validate_thermal(thermal)
    root_ref=retain_forecast_inputs(frozen,store=common.store,clock_now=lambda:origin,guard=lambda:None)
    assert read_forecast_inputs(common.store,root_ref)==frozen
    return model,thermal,common,frozen,root_ref,weather,owner


def test_thermal_binding_with_original_weather_parent(originals,tmp_path,monkeypatch,request):
    weather_thermal_case(originals,tmp_path,monkeypatch,request)


def test_unavailable_thermal_owner_refuses_before_any_kernel(case,monkeypatch):
    from household.forecast_graph import ForecastOpportunity
    from household.source_handoff_worker import ForecastIntakePreparation
    from household.snapshot import HouseholdSnapshot
    import household_component_energy as energy
    frozen=bind(case);reference=retain(case,frozen);body=frozen.to_dict()
    common=ForecastOpportunity(clock=lambda:ISSUE,guard=lambda:None)
    session=ForecastIntakePreparation(publication_owner=common,clock_now=lambda:ISSUE)
    session.adopt((frozen,reference,None),weather_owner=None,component_owner=None)
    qualified=_qualified_intake(frozen,reference,store=case[1].store,snapshot=HouseholdSnapshot(canonical(body['input_snapshot'])),
        runtime={},original_replay=None,source_check=lambda:None,full_check=lambda:None,now=ISSUE.isoformat())
    def forbidden(*args,**kwargs):pytest.fail('kernel started without admitted thermal owner')
    monkeypatch.setattr(energy,'project_independent_inputs',forbidden)
    import household.thermal_inputs as thermal_api
    def refused(*args,**kwargs):raise ValueError('actual serving selection refused')
    monkeypatch.setattr(thermal_api,'serving_model_for_inputs',refused)
    with pytest.raises(ValueError,match='actual serving selection refused'):session.prepare(qualified)
    assert common.numerical_cache=={} and session.prepared is None


def test_resealed_other_producer_cannot_supply_thermal_owner(case):
    value=case[2].to_dict();handoff=value['handoff']
    handoff['producer']['deployment_sha256']='4'*64
    handoff.pop('handoff_id');handoff['handoff_id']=identity(handoff)
    different=reseal(value)
    with pytest.raises(ValueError,match='common thermal'):
        different.bind_thermal(case[4],case[5],captured_at=ISSUE.isoformat())


@pytest.mark.parametrize('damage',[None,'capsule','source'])
def test_lease_reuses_thermal_lineage_but_reopens_every_original(case,monkeypatch,damage):
    import household.weather_originals as custody
    frozen=bind(case);reference=retain(case,frozen);root=case[1].store
    counts={'lineage':0,'reads':0}
    validate=FrozenForecastIntake.validate_thermal;read=custody._read_input_blob
    def checked(self,*args,**kwargs):
        counts['lineage']+=1
        return validate(self,*args,**kwargs)
    def reopened(*args,**kwargs):
        counts['reads']+=1
        return read(*args,**kwargs)
    monkeypatch.setattr(FrozenForecastIntake,'validate_thermal',checked)
    monkeypatch.setattr(custody,'_read_input_blob',reopened)
    with retained_input_reads():
        first=read_forecast_inputs(root,reference);reads=counts['reads']
        assert read_forecast_inputs(root,reference) is first
        assert counts=={'lineage':1,'reads':2*reads}
        if damage:
            thermal=first.to_dict()['thermal_retention']
            ref=thermal['capsule'] if damage=='capsule' else thermal['sources'][0]['blob']
            path=root/'weather-blobs'/(ref['blob_sha256']+'.json')
            path.write_bytes(path.read_bytes()+b' ')
            with pytest.raises(ValueError,match='changed'):read_forecast_inputs(root,reference)
    if damage is None:
        assert read_forecast_inputs(root,reference)==first
        assert counts['lineage']==2


def test_successful_thermal_retention_seeds_decode_only_after_readback(case,monkeypatch):
    import household.weather_originals as custody
    root=case[1].store;thermal=case[4];reads=[];original=custody._read_input_blob
    def checked(*a,**kw):reads.append(1);return original(*a,**kw)
    monkeypatch.setattr(custody,'_read_input_blob',checked)
    with retained_input_reads():
        ref=retain_thermal_inputs(thermal,store=root,clock_now=lambda:ISSUE,guard=lambda:None)
        assert custody.read_thermal_inputs(root,ref) is thermal
        assert len(reads)==1+len(ref['sources'])
        path=root/'weather-blobs'/(ref['sources'][0]['blob']['blob_sha256']+'.json')
        path.write_bytes(path.read_bytes()+b' ')
        with pytest.raises(ValueError,match='changed'):custody.read_thermal_inputs(root,ref)
    assert custody._INPUT_READS.get() is None
