"""Independent fitted-weather custody through the existing common store.

All source/model/configuration examples are synthetic and private to each test.
"""
from copy import deepcopy
from datetime import timedelta
from hashlib import sha256
import pytest
from test_production_forecast import serving, original, NOW
from test_production_selection import selected, load_shared as load
from test_frozen_cycle_weather_inputs import cycle
from learning_fixtures import SITE, EPOCH
from test_household_capabilities import originals
from household.codec import canonical, identity, loads
from household.cycle_weather import CycleWeather
from household.power_snapshot import compile_power_inputs
from household.state_sources import snapshot_from_legacy
from household.state_publication import assemble_household_state,publish_household_state,read_current
from household.forecast_contracts import seal_bundle
from household.weather_originals import source_temperature_contexts,validate_weather_original,read_weather_original,replay_weather_original,confirm_weather_publication,retain_weather_inputs,read_weather_inputs
from household.weather_blob_storage import encode,decode
from household.state_archive_catalog import capture
from household.state_archive_weather import resolve_weather_evidence
from household_observation import _private_file


@pytest.fixture
def retained_weather(serving,selected,tmp_path,monkeypatch,request):
    from weather_temperature_evidence import temperature_receipt,TemperaturePolicy
    from weather_temperature_sources import build_temperature_source
    from daily_temperature_runtime import SOURCE_POLICY
    from weather_learning.native_forecast import make_native_forecast
    from weather_learning.production_worker import runtime_manifest
    now=[NOW-timedelta(seconds=1)]
    record=temperature_receipt(dict(model='Fineoffset-WH65B',id=206,tempf=53.6),policy=TemperaturePolicy(**SOURCE_POLICY),
        stream_epoch='00000000-0000-4000-8000-000000000002',received_at=NOW-timedelta(seconds=10))
    record.update(version=2,sensorEpoch=EPOCH)
    envelope=dict(version=2,streamEpoch=record['streamEpoch'],records={'outdoor':record})
    query=build_temperature_source(rows=[(NOW-timedelta(seconds=5),canonical(envelope).decode())],
        targets=[NOW-timedelta(seconds=2)],assessed_at=NOW-timedelta(seconds=2),stream='outdoor',
        policy=TemperaturePolicy(**SOURCE_POLICY),sensor_epoch=EPOCH)
    raw=canonical(query).decode()
    base=dict(schema='earthship-household-inputs/v1',as_of=now[0].isoformat(),created_at=now[0].isoformat(),
        policy=dict(requirements={'thermal_current':['outdoor_temperature']},max_age_seconds={'outdoor_temperature':120},max_skew_seconds=60),
        sources=[dict(kind='native_temperature',source_role='outdoor_temperature',source_identity='Weather_Temperature_Evidence_JSON:outdoor',
            expected_epoch=EPOCH,expected_sha256=sha256(raw.encode()).hexdigest(),persisted_at=None,raw=raw)])
    bundle=dict(schema='earthship-household-power-inputs/v1',base_inputs=base,power_sources=[],
        power_policy=dict(requirements={'current_energy':['battery_power_w']},max_age_seconds={'battery_power_w':120},max_skew_seconds=60))
    managed,ownership=originals()
    receipt=compile_power_inputs(bundle,managed=managed,ownership=ownership,code_revision='c'*40,runtime_manifest={'synthetic.py':'d'*64})
    snapshot=snapshot_from_legacy(receipt['snapshot'],known_at=now[0].isoformat(),code_revision='a'*40,
        include_unavailable=True,source_only=True).to_dict()
    archive=serving['read_source'].__self__
    source=archive.read(serving['provider'].to_dict()['source']['snapshot_sha256']);archive.store_snapshot(original(hours=360))
    native=make_native_forecast(source,origin=NOW,available_by=NOW-timedelta(seconds=30),horizon_hours=24,site=SITE)
    profile_path,profile,state=selected
    profile_sha=sha256(profile_path.read_bytes()).hexdigest()
    release=dict(schema='earthship-weather-reviewed-release/v2',selected_profile_sha256=profile_sha)
    release_path=tmp_path/'weather-release.json';release_path.write_bytes(canonical(release));release_path.chmod(0o600)
    config=dict(schema='earthship-weather-production-config/v2',selected_profile_path=str(profile_path),selected_profile_sha256=profile_sha,
        release_path=str(release_path),release_sha256=sha256(release_path.read_bytes()).hexdigest(),runtime_manifest=runtime_manifest())
    config_path=tmp_path/'weather-config.json';config_path.write_bytes(canonical(config));config_path.chmod(0o600)
    owner=object.__new__(CycleWeather);owner.clock=lambda:now[0];owner.guard=lambda:None
    owner.owner=load(serving,selected);owner.owner.clock=owner.clock;owner.config=config
    owner.archive=archive;owner.product=None;owner.gates={}
    owner.files={p:(_private_file(p,131072),131072) for p in (profile_path,release_path,config_path)}
    parameters=getattr(getattr(request.node,'callspec',None),'params',{})
    options=getattr(request,'param',parameters.get('independent',True))
    if not isinstance(options,dict):options=dict(temperature=options)
    contexts=source_temperature_contexts(receipt) if options.get('temperature',True) else {}
    astro={}
    if options.get('astro'):
        from astro_serving_fixtures import astro_source
        astro['astro_source']=astro_source(NOW)
    frozen=owner.capture_inputs(native_forecast=native,origin_contexts=contexts,
        inputs_available_by=now[0].isoformat(),input_snapshot_id=snapshot['snapshot_id'],source_receipt_sha256=receipt['receipt_sha256'],**astro)
    import household.weather_originals as module
    owner._test_real_signature=module._input_blob_signature
    # The fixture's modeled clock is historical. Supply an explicitly synthetic
    # filesystem clock too; separate tests exercise the real filesystem clock.
    def signature(path):
        row=owner._test_real_signature(path)
        row[-2:]=[int((NOW-timedelta(seconds=1)).timestamp()*1_000_000_000)]*2
        return row
    monkeypatch.setattr(module,'_input_blob_signature',signature)
    owner._input_store=tmp_path/'shared'
    retention=retain_weather_inputs(frozen,store=owner._input_store,clock_now=owner.clock,guard=owner.guard)
    return dict(owner=owner,frozen=frozen,retention=retention,snapshot=snapshot,receipt=receipt,now=now)


@pytest.fixture
def independent(retained_weather):
    owner=retained_weather['owner'];frozen=retained_weather['frozen'];retention=retained_weather['retention']
    snapshot=retained_weather['snapshot'];receipt=retained_weather['receipt'];now=retained_weather['now']
    now[0]=NOW+timedelta(seconds=1);prepared=owner.prepare_inputs(frozen)
    evidence=owner.original_inputs(frozen,prepared,input_snapshot=snapshot,source_receipt=receipt,input_retention=retention)
    view=prepared['weather']
    forecast=seal_bundle(dict(input_snapshot_id=snapshot['snapshot_id'],selection_id=frozen.to_dict()['inputs_id'],scenario_id='baseline',
        origin=view['origin'],computed_at=view['computed_at'],available_at=view['available_at'],valid_until=view['valid_until'],
        weather=view,products=[],component_status={'thermal':{'available':False,'reason':'native_geometry_not_prepared'},
            'pv':{'available':False,'reason':'required_geometry_unavailable'}}))
    root=assemble_household_state(snapshot=snapshot,forecast=forecast,advisories=None,history={},applicability={},
        previous_state=None,now=(NOW+timedelta(seconds=2)).isoformat())
    return root,evidence,owner,frozen,prepared


def test_partial_weather_roundtrip_confirmation_replay_and_catalog_use_one_original(tmp_path,independent,monkeypatch):
    state,evidence,owner,_,_=independent;weather=state['forecast']['weather'];store=tmp_path/'shared'
    assert evidence['schema']=='earthship-cycle-weather-original/v2' and 'plan_receipt_sha256' not in evidence
    assert evidence['input_snapshot']['fields']['weather/outdoor/air_temperature/sensor_location']['observed_at'] is None
    assert evidence['production']['origin_contexts']['temperature']['original']['temperatureF']==53.6
    def forbidden(*args,**kwargs):pytest.fail('reacquisition during custody or replay')
    monkeypatch.setattr(owner.archive,'read',forbidden);monkeypatch.setattr(owner.archive,'eligible_snapshot',forbidden)
    publish_household_state(state,store=store,expected_current_id=None,guard=lambda:None,weather_evidence=evidence)
    capsule=loads((store/'weather-originals'/(weather['weather_id']+'.json')).read_bytes())
    assert capsule['schema']=='earthship-cycle-weather-capsule/v3'
    assert read_current(store)==state and read_weather_original(store,weather)==evidence
    assert replay_weather_original(evidence,weather).to_dict()==evidence['production']
    confirmed=confirm_weather_publication(state,store=store,now=(NOW+timedelta(seconds=3)).isoformat(),guard=lambda:None,maximum_store_bytes=16*1024**2)
    assert confirmed['issued'] and confirmed['evidence_id']==evidence['evidence_id']
    resolved=resolve_weather_evidence(capture(store))
    assert resolved['unresolved']==[] and resolved['originals'][0]['public_view_validated']
    assert resolved['numerical_original_replay_qualified'] is False


@pytest.mark.parametrize('retained_weather',[{'astro':True}],indirect=True)
def test_astro_custody_survives_shared_publication_readback_and_numerical_replay(tmp_path,independent,monkeypatch):
    state,evidence,owner,frozen,_=independent;weather=state['forecast']['weather'];store=tmp_path/'shared'
    assert frozen.to_dict()['schema']=='earthship-frozen-cycle-weather-inputs/v2'
    solar=weather['detail']['solarSource']
    assert solar['status']=='AVAILABLE'
    assert all(type(hour['isDay']) is bool for day in weather['detail']['days'] for hour in day['hours'])
    def forbidden(*a,**kw):pytest.fail('source reacquisition during publication custody')
    monkeypatch.setattr(owner.archive,'read',forbidden);monkeypatch.setattr(owner.archive,'eligible_snapshot',forbidden)
    publish_household_state(state,store=store,expected_current_id=None,guard=lambda:None,weather_evidence=evidence)
    retained=read_weather_original(store,weather)
    assert retained['frozen_inputs']['astro_source']==frozen.to_dict()['astro_source']
    assert read_current(store)['forecast']['weather']['detail']['solarSource']==solar
    assert replay_weather_original(retained,weather).to_dict()==evidence['production']
    confirmed=confirm_weather_publication(state,store=store,now=(NOW+timedelta(seconds=3)).isoformat(),guard=lambda:None,maximum_store_bytes=16*1024**2)
    assert confirmed['issued'] and confirmed['evidence_id']==evidence['evidence_id']


@pytest.mark.parametrize('damage',['source_receipt','snapshot','source_cutoff','context','model_order','receipt_raw'])
def test_reidentified_original_cannot_hide_changed_input_provenance(independent,damage):
    state,evidence,_,_,_=independent;value=deepcopy(evidence)
    if damage=='source_receipt':value['source_receipt_sha256']='f'*64
    elif damage=='snapshot':value['input_snapshot']['operating_context']['original_snapshot_id']='f'*64
    elif damage=='source_cutoff':value['production_available_by']=(NOW-timedelta(seconds=2)).isoformat()
    elif damage=='context':
        value['frozen_inputs']['origin_contexts']['temperature']['original']['temperatureF']+=1
        context=value['frozen_inputs']['origin_contexts']['temperature'];context['context_sha256']=identity({k:v for k,v in context.items() if k!='context_sha256'})
    elif damage=='model_order':value['frozen_inputs']['authority']['models'].reverse()
    elif damage=='receipt_raw':
        value['source_receipt']['inputs']['bundle']['base_inputs']['sources'][0]['raw']+=' '
        value['source_receipt']['receipt_sha256']=identity({k:v for k,v in value['source_receipt'].items() if k!='receipt_sha256'})
    value['frozen_inputs']['inputs_id']=identity({k:v for k,v in value['frozen_inputs'].items() if k!='inputs_id'})
    value['evidence_id']=identity({k:v for k,v in value.items() if k!='evidence_id'})
    with pytest.raises(ValueError):validate_weather_original(value,state['forecast']['weather'])


def test_new_storage_paths_are_versioned_deduplicated_and_old_decoder_contract_is_preserved(independent):
    _,evidence,owner,frozen,_=independent;raw,blobs=encode(evidence);capsule=loads(raw)
    assert decode(capsule,blobs.__getitem__)==evidence
    pin=evidence['input_retention']['blob_sha256']
    assert {'path':['frozen_inputs'],'bytes_sha256':pin} in capsule['references']
    assert blobs[pin]==(owner._input_store/'weather-blobs'/(pin+'.json')).read_bytes()
    assert read_weather_inputs(owner._input_store,evidence['input_retention']).content==frozen.content
    capsule['schema']='earthship-cycle-weather-capsule/v2';capsule['capsule_id']=identity({k:v for k,v in capsule.items() if k!='capsule_id'})
    with pytest.raises(ValueError,match='reference'):decode(capsule,blobs.__getitem__)


def test_quota_and_guard_refusal_never_expose_a_partial_root(tmp_path,independent):
    state,evidence,_,_,_=independent;store=tmp_path/'shared'
    with pytest.raises(ValueError):publish_household_state(state,store=store,expected_current_id=None,guard=lambda:None,
        maximum_store_bytes=1,weather_evidence=evidence)
    assert read_current(store) is None
    def refused():raise ValueError('source lease changed')
    with pytest.raises(ValueError):publish_household_state(state,store=store,expected_current_id=None,guard=refused,weather_evidence=evidence)
    assert read_current(store) is None


def test_missing_preissue_retention_cannot_be_filled_in_by_publication(tmp_path,independent):
    state,evidence,_,_,_=independent;store=tmp_path/'other-shared'
    with pytest.raises(FileNotFoundError):publish_household_state(state,store=store,expected_current_id=None,
        guard=lambda:None,weather_evidence=evidence)
    assert read_current(store) is None and not (store/'weather-blobs').exists()


def test_real_filesystem_clock_refuses_backdated_retention(tmp_path,independent,monkeypatch):
    import household.weather_originals as module
    _,_,owner,frozen,_=independent
    monkeypatch.setattr(module,'_input_blob_signature',owner._test_real_signature)
    with pytest.raises(ValueError,match='created or changed after'):
        retain_weather_inputs(frozen,store=tmp_path/'backdated',clock_now=lambda:NOW-timedelta(seconds=1),guard=lambda:None)
    assert read_current(tmp_path/'backdated') is None


def test_real_clock_preissue_retention_is_readonly_after_capture(tmp_path,cycle):
    from datetime import datetime,timezone
    from learning_fixtures import full_snapshot
    from weather_learning.native_forecast import make_native_forecast
    sampled=datetime.now(timezone.utc);origin=sampled+timedelta(seconds=60)
    # Cover the hour containing origin even near UTC midnight, while keeping
    # the synthetic run inside the existing 24-hour prospective source limit.
    source=full_snapshot(init=sampled.replace(minute=0,second=0,microsecond=0)-timedelta(hours=2),hours=360)
    native=make_native_forecast(source,origin=origin,available_by=sampled,horizon_hours=24,site=SITE)
    cycle.owner.clock=lambda:datetime.now(timezone.utc)
    frozen=cycle.owner.capture_inputs(**(cycle.arguments|dict(native_forecast=native,origin_contexts={},inputs_available_by=sampled.isoformat())))
    store=tmp_path/'real-clock';reference=retain_weather_inputs(frozen,store=store,clock_now=cycle.owner.clock,guard=lambda:None)
    before={str(p):p.read_bytes() for p in store.rglob('*') if p.is_file()}
    assert read_weather_inputs(store,reference).content==frozen.content
    assert before=={str(p):p.read_bytes() for p in store.rglob('*') if p.is_file()}
    assert read_current(store) is None
    bad=deepcopy(reference);bad['blob_signature'][-1]+=1
    bad['receipt_id']=identity({k:v for k,v in bad.items() if k!='receipt_id'})
    with pytest.raises(ValueError,match='file changed'):read_weather_inputs(store,bad)
    # Expire on the actual write boundary. Lock acquisition and quota
    # accounting may consult the clock any number of times before that.
    expired=origin+timedelta(seconds=1)
    early_store=tmp_path/'already-expired'
    with pytest.raises(ValueError,match='opportunity elapsed'):
        retain_weather_inputs(frozen,store=early_store,clock_now=lambda:expired,guard=lambda:None)
    assert not early_store.exists()
    late_store=tmp_path/'late-retention'
    blob=late_store/'weather-blobs'/(reference['blob_sha256']+'.json')
    def late():
        return expired if blob.exists() else datetime.now(timezone.utc)
    with pytest.raises(ValueError,match='opportunity elapsed'):
        retain_weather_inputs(frozen,store=late_store,clock_now=late,guard=lambda:None)
    assert read_current(late_store) is None
    assert list(blob.parent.glob('*.json'))==[blob]
    assert blob.read_bytes()==(store/'weather-blobs'/blob.name).read_bytes()


def test_nested_custody_and_context_errors_remain_declared_refusals(independent):
    state,evidence,_,_,_=independent
    for key in ('source_receipt','input_snapshot','frozen_inputs','input_retention'):
        changed=deepcopy(evidence);changed[key]=[]
        changed['evidence_id']=identity({k:v for k,v in changed.items() if k!='evidence_id'})
        with pytest.raises(ValueError):validate_weather_original(changed,state['forecast']['weather'])
    receipt=evidence['source_receipt']
    for key in ('unit','hardware_epoch','source_identity','raw_value'):
        changed=deepcopy(receipt);row=changed['snapshot']['domains']['weather']['outdoor_temperature']
        if key=='unit':
            # Physical-field typing is independently validated by the snapshot
            # interpretation, not by assigning a measurement time to the context.
            row['unit']='degC'
            from household.state_sources import snapshot_from_legacy
            changed['snapshot']['snapshot_id']=identity({k:v for k,v in changed['snapshot'].items() if k!='snapshot_id'})
            with pytest.raises(ValueError):snapshot_from_legacy(changed['snapshot'],known_at=changed['snapshot']['as_of'],include_unavailable=True,source_only=True)
            continue
        if key=='hardware_epoch':row['evidence']['hardware_epoch']='00000000-0000-4000-8000-000000000003'
        elif key=='source_identity':row['evidence']['source_identity']='unrelated-temperature'
        else:
            source=changed['inputs']['bundle']['base_inputs']['sources'][0];query=loads(source['raw'])
            envelope=loads(query['native_rows'][0][1]);envelope['records']['outdoor']['temperatureF']+=1
            query['native_rows'][0][1]=canonical(envelope).decode()
            row['evidence']['parent_digests']=[sha256(query['native_rows'][0][1].encode()).hexdigest()]
            source['raw']=canonical(query).decode();source['expected_sha256']=sha256(source['raw'].encode()).hexdigest()
            row['evidence']['digest']=source['expected_sha256']
        with pytest.raises(ValueError):source_temperature_contexts(changed)


@pytest.mark.parametrize('independent',[False],indirect=True)
def test_unused_temperature_context_does_not_withhold_independent_weather(independent,monkeypatch):
    import household.weather_originals as module
    state,evidence,_,_,_=independent
    def forbidden(*args,**kwargs):pytest.fail('unused temperature context must not be parsed')
    monkeypatch.setattr(module,'source_temperature_contexts',forbidden)
    validate_weather_original(evidence,state['forecast']['weather'])
    assert any(r['kind']=='wind' and r['prediction'] is not None for r in evidence['production']['rows'])
    assert all(r['prediction'] is None for r in evidence['production']['rows'] if r['kind']=='temperature')


def test_later_snapshot_keeps_original_weather_inputs_without_inference(tmp_path,independent,monkeypatch):
    from household.state_fields import build_household_snapshot
    import weather_learning.production_forecast as numerical
    state,evidence,_,_,_=independent;store=tmp_path/'shared'
    publish_household_state(state,store=store,expected_current_id=None,guard=lambda:None,weather_evidence=evidence)
    original=state['snapshot'];later=(NOW+timedelta(seconds=4)).isoformat()
    snapshot=build_household_snapshot(observations=list(original['fields'].values()),estimates=[],
        entity_registry=original['entity_registry'],operating_context=original['operating_context'],
        as_of=later,known_at=later,temporal_policy=original['temporal_policy'],
        code_revision=original['code_revision'],config_revision=original['config_revision'])
    updated=assemble_household_state(snapshot=snapshot,forecast=state['forecast'],advisories=None,
        history={},applicability={},previous_state=state,now=later)
    def forbidden(*args,**kwargs):pytest.fail('new numerical inference during snapshot publication')
    monkeypatch.setattr(numerical,'prepare_production_forecast',forbidden)
    publish_household_state(updated,store=store,expected_current_id=state['state_id'],guard=lambda:None)
    actual=read_current(store)
    assert actual['forecast']==state['forecast'] and actual['applicability']['same_snapshot'] is False
    assert actual['forecast']['input_snapshot_id']==original['snapshot_id']
    assert read_weather_original(store,actual['forecast']['weather'])==evidence


def test_weather_validation_scope_reuses_only_identical_bytes_and_still_reads_files(independent,tmp_path,monkeypatch):
    from household import weather_originals as module
    state,evidence,_,_,_=independent;weather=state['forecast']['weather'];store=tmp_path/'shared'
    publish_household_state(state,store=store,expected_current_id=None,guard=lambda:None,weather_evidence=evidence)
    calls=[];reads=[];validate=module._validate_weather_original;read=module._private_file
    def counted(*args,**kw):calls.append(1);return validate(*args,**kw)
    def opened(*args,**kw):reads.append(str(args[0]));return read(*args,**kw)
    monkeypatch.setattr(module,'_validate_weather_original',counted);monkeypatch.setattr(module,'_private_file',opened)
    with module.retained_input_reads():
        assert module.read_weather_original(store,weather)==evidence
        first_reads=len(reads)
        with module.retained_input_reads():
            assert module.read_weather_original(store,weather)==evidence
        assert calls==[1] and len(reads)==2*first_reads and first_reads>1
        changed=deepcopy(evidence);changed['production_available_by']=weather['valid_until']
        changed['evidence_id']=identity({k:v for k,v in changed.items() if k!='evidence_id'})
        for _ in range(2):
            with pytest.raises(ValueError):module.validate_weather_original(changed,weather)
        assert len(calls)==3  # Failed validation is never remembered.
        capsule=store/'weather-originals'/(weather['weather_id']+'.json')
        capsule.write_bytes(b'{}')
        with pytest.raises(ValueError):module.read_weather_original(store,weather)
    assert module._ORIGINAL_VALIDATIONS.get() is None
    module.validate_weather_original(evidence,weather)
    assert len(calls)==4


def test_original_validation_scope_is_bounded_and_clears_after_exception():
    from household import weather_originals as module
    with pytest.raises(RuntimeError):
        with module.retained_input_reads():
            for i in range(20):
                key=module._original_validation_key('weather_original',{'fixture':i})
                module._remember_original_validation(key,b'valid')
            assert len(module._ORIGINAL_VALIDATIONS.get())==16
            raise RuntimeError('scope ended')
    assert module._ORIGINAL_VALIDATIONS.get() is None
    with module.retained_input_reads():
        key=module._original_validation_key('weather_original',{'fixture':0})
        module._remember_original_validation(key,b'x'*65537)
        assert module._original_validation_result(key) is None
