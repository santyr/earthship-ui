"""Pre-issue common inputs; synthetic clocks are not physical qualification."""
from copy import deepcopy
from datetime import datetime,timedelta,timezone
from types import SimpleNamespace
from pathlib import Path
import pytest
from test_production_pv_runtime import owner_files
from test_component_pv_model import forecast,ORIGIN
from test_household_independent_component_energy import snapshot
from household.codec import canonical,identity
from household.source_handoff import seal,retain,read,FrozenForecastIntake
from household.source_handoff_worker import capture_forecast_inputs,consume
from household.weather_originals import read_forecast_inputs
from test_frozen_cycle_weather_inputs import serving,cycle


def intake(tmp_path,monkeypatch,*,native=None,producer=None,source_at=None,source_overrides=None):
    native=native or forecast(hours=24);origin=datetime.fromisoformat(native['origin'])
    source_at=source_at or origin
    private=snapshot(source_at);receipt=private.source_receipt;at=source_at-timedelta(seconds=1)
    sources=dict(schema='earthship-household-cycle-sources/v8',issue=origin.isoformat(),captured_at=at.isoformat(),
        power_receipt=receipt,energy_configuration=private.energy_configuration.to_dict(),measured_weather=None,daily_energy_source=None,
        owner_source=None,policy_source=None,energy_persistence_source=None,load_topology_source=None,
        pv_system_source=None,solar_horizon_source=None,ac_load_source=None,owner_bindings={},automatic_actuation=False)
    if source_overrides is not None:sources.update(source_overrides)
    document=seal(sources,producer=producer or dict(stage=str(tmp_path/'stage'),deployment_sha256='e'*64),code_revision=receipt['snapshot']['code_revision'],published_at=at.isoformat())
    source=tmp_path/'handoffs';retain(document,store=source,guard=lambda:None)
    item=read(source);now=[at];store=tmp_path/'shared'
    import household.weather_originals as custody
    original=custody._input_blob_signature
    def synthetic_signature(path):
        result=original(path);result[-2:]=[int(at.timestamp()*1_000_000_000)]*2;return result
    monkeypatch.setattr(custody,'_input_blob_signature',synthetic_signature)
    args=dict(native_forecast=native,weather_owner=None,component_owner=None,calendar=None,producer_revision='e'*40,
        store=store,maximum_store_bytes=16*1024**2,clock_now=lambda:now[0],guard=lambda:None)
    return SimpleNamespace(item=item,document=document,now=now,origin=origin,args=args,store=store,source=source,real_signature=original)


def test_retained_cycle_and_component_originals_need_no_inference_or_decoder(tmp_path,monkeypatch,owner_files):
    c=intake(tmp_path,monkeypatch);owner,*_=owner_files;owner.clock=c.args['clock_now']
    import household.power_snapshot as decoder
    import household_ac_load_model as load
    def forbidden(*a,**kw):pytest.fail('inference or decoder before original qualification')
    monkeypatch.setattr(owner,'project',forbidden);monkeypatch.setattr(decoder,'replay_power_snapshot',forbidden);monkeypatch.setattr(load,'project_load',forbidden)
    frozen,reference,weather=capture_forecast_inputs(c.item,**(c.args|dict(component_owner=owner)))
    assert weather is None and frozen.to_dict()['handoff']==c.document
    assert frozen.to_dict()['component_selection']['profile_raw']==owner.raw.decode()
    assert read_forecast_inputs(c.store,reference).content==frozen.content
    assert not (c.store/'current.json').exists()
    owner.path.write_bytes(owner.raw+b'\n')
    c.now[0]=c.origin+timedelta(seconds=1)
    assert read_forecast_inputs(c.store,reference).content==frozen.content


def test_missing_weather_and_pv_specialists_keep_native_and_energy_originals(tmp_path,monkeypatch):
    c=intake(tmp_path,monkeypatch)
    frozen,reference,_=capture_forecast_inputs(c.item,**c.args);body=frozen.to_dict()
    assert body['weather_retention'] is body['component_selection'] is None
    assert body['native_forecast']==c.args['native_forecast']
    assert body['handoff']['sources']['energy_configuration']==c.document['sources']['energy_configuration']
    assert read_forecast_inputs(c.store,reference).content==frozen.content


def test_lease_reuses_decoding_but_reads_original_bytes_on_every_access(tmp_path,monkeypatch):
    import household.weather_originals as custody
    c=intake(tmp_path,monkeypatch);_,reference,_=capture_forecast_inputs(c.item,**c.args)
    counts=dict(decoded=0,reads=0);decode=FrozenForecastIntake.__post_init__;read=custody._read_input_blob
    def decoding(self):
        counts['decoded']+=1;return decode(self)
    def reading(*a,**kw):
        counts['reads']+=1;return read(*a,**kw)
    monkeypatch.setattr(FrozenForecastIntake,'__post_init__',decoding)
    monkeypatch.setattr(custody,'_read_input_blob',reading)
    with custody.retained_input_reads():
        first=read_forecast_inputs(c.store,reference)
        with custody.retained_input_reads():assert read_forecast_inputs(c.store,reference) is first
        assert counts==dict(decoded=1,reads=2)
    assert read_forecast_inputs(c.store,reference) is not first
    assert counts==dict(decoded=2,reads=3)


@pytest.mark.parametrize('nested_weather',[False,True])
def test_lease_cached_inputs_still_refuse_changed_original_bytes(tmp_path,monkeypatch,cycle,nested_weather):
    import household.weather_originals as custody
    c=intake(tmp_path,monkeypatch,native=cycle.arguments['native_forecast']);cycle.owner.clock=c.args['clock_now']
    _,reference,_=capture_forecast_inputs(c.item,**(c.args|dict(weather_owner=cycle.owner)))
    with custody.retained_input_reads():
        frozen=read_forecast_inputs(c.store,reference)
        ref=frozen.to_dict()['weather_retention'] if nested_weather else reference
        path=c.store/'weather-blobs'/(ref['blob_sha256']+'.json')
        path.write_bytes(path.read_bytes()+b'\n')
        with pytest.raises(ValueError,match='changed'):read_forecast_inputs(c.store,reference)


def test_failed_lease_cannot_leave_validated_decoding_in_next_opportunity(tmp_path,monkeypatch):
    import household.weather_originals as custody
    c=intake(tmp_path,monkeypatch);_,reference,_=capture_forecast_inputs(c.item,**c.args)
    with pytest.raises(RuntimeError,match='interruption'):
        with custody.retained_input_reads():
            first=read_forecast_inputs(c.store,reference)
            raise RuntimeError('interruption')
    with custody.retained_input_reads():assert read_forecast_inputs(c.store,reference) is not first


@pytest.mark.parametrize('thermal_capture',[False,True])
def test_weather_parent_is_retained_once_without_later_archive_reads(tmp_path,monkeypatch,cycle,thermal_capture):
    c=intake(tmp_path,monkeypatch,native=cycle.arguments['native_forecast'])
    cycle.owner.clock=c.args['clock_now']
    frozen,reference,weather=capture_forecast_inputs(c.item,**(c.args|dict(weather_owner=cycle.owner,thermal_capture=thermal_capture)))
    assert frozen.to_dict()['schema']==f'earthship-frozen-forecast-intake/v{2 if thermal_capture else 1}'
    if thermal_capture:assert frozen.to_dict()['thermal_retention'] is None
    assert cycle.calls==[] and frozen.to_dict()['native_forecast']==dict(origin=c.origin.isoformat(),forecast_sha256=c.args['native_forecast']['forecast_sha256'])
    assert b'source_originals' not in frozen.content
    def forbidden(*a,**kw):pytest.fail('later archive selection or read')
    monkeypatch.setattr(cycle.archive,'read',forbidden);monkeypatch.setattr(cycle.archive,'eligible_snapshot',forbidden)
    assert read_forecast_inputs(c.store,reference).content==frozen.content
    from household.state_publication import assemble_household_state,publish_household_state
    state=assemble_household_state(snapshot=frozen.to_dict()['input_snapshot'],forecast=None,advisories=None,history={},applicability={},previous_state=None,now=c.now[0].isoformat())
    publish_household_state(state,store=c.store,expected_current_id=None,guard=lambda:None)
    from household.state_archive_catalog import capture
    catalog=capture(c.store)
    row=next(r for r in catalog['objects'] if r['path']=='weather-blobs/'+reference['blob_sha256']+'.json')
    assert row['required_paths']==['weather-blobs/'+frozen.to_dict()['weather_retention']['blob_sha256']+'.json']
    assert len(list((c.store/'weather-blobs').glob('*.json')))==2
    assert frozen.validate_weather(weather)


def test_astro_original_survives_common_intake_retention_and_weather_restore(tmp_path,monkeypatch,cycle):
    from astro_serving_fixtures import astro_source
    from household.weather_originals import read_weather_inputs
    from household.cycle_weather import _frozen_provider
    from weather_learning.provider import forecast_payloads
    c=intake(tmp_path,monkeypatch,native=cycle.arguments['native_forecast'])
    cycle.owner.clock=c.args['clock_now'];source=astro_source(c.origin)
    frozen,reference,weather=capture_forecast_inputs(c.item,**(c.args|dict(weather_owner=cycle.owner,astro_source=source)))
    assert frozen.validate_weather(weather) and cycle.calls==[]
    def forbidden(*a,**kw):pytest.fail('later source reacquisition')
    monkeypatch.setattr(cycle.archive,'read',forbidden)
    monkeypatch.setattr(cycle.archive,'eligible_snapshot',forbidden)
    retained=read_forecast_inputs(c.store,reference)
    restored=read_weather_inputs(c.store,retained.to_dict()['weather_retention'])
    assert restored.content==weather.content
    assert restored.to_dict()['astro_source']['raw']==source['raw']
    hours,_,detail=forecast_payloads(_frozen_provider(restored.to_dict()),now=c.origin)
    assert detail['solarSource']['status']=='AVAILABLE'
    assert all(type(row['isDay']) is bool for row in hours)
    assert len(list((c.store/'weather-blobs').glob('*.json')))==2


def test_calendar_originals_replay_without_current_geometry_files(tmp_path,monkeypatch):
    from test_native_calendar_geometry import reader_fixture,NOW
    from site_daylight import read_selected_calendar_window
    import native_solar_fixtures as native
    from weather_learning.native_forecast import make_native_component_forecast
    _,_,_,selected=reader_fixture(tmp_path)
    calendar=read_selected_calendar_window(['2026-11-01'],NOW,selection_reader=lambda:selected)
    monkeypatch.setattr(native,'T',NOW.replace(hour=0,minute=0,second=0,microsecond=0))
    forcing=make_native_component_forecast(native.snapshot(hours=40),origin=NOW+timedelta(minutes=1),available_by=NOW,horizon_hours=24,site=native.SITE)
    c=intake(tmp_path,monkeypatch,native=forcing,producer=dict(stage=selected[0],deployment_sha256=selected[1]))
    frozen,reference,_=capture_forecast_inputs(c.item,**(c.args|dict(calendar=calendar)))
    import household_observation
    original=household_observation._private_file
    def no_geometry(path,*a,**kw):
        if 'geometry' in Path(path).parts:pytest.fail('reopened current geometry instead of retained bytes')
        return original(path,*a,**kw)
    monkeypatch.setattr(household_observation,'_private_file',no_geometry)
    assert len(read_forecast_inputs(c.store,reference).positions())==300
    body=frozen.to_dict();path=next(iter(body['geometry']['originals']));body['geometry']['originals'][path]+='\n'
    body['inputs_id']=identity({k:v for k,v in body.items() if k!='inputs_id'})
    with pytest.raises(ValueError):FrozenForecastIntake(canonical(body))


def test_real_filesystem_clock_proves_capture_readback_before_issue(tmp_path,monkeypatch):
    import native_solar_fixtures as native
    from weather_learning.native_forecast import make_native_component_forecast
    now=datetime.now(timezone.utc);origin=now+timedelta(seconds=30)
    # The fixture's first trailing-hour endpoint is T+1h. Keep the lower
    # interpolation bracket even during the first UTC hour of a new day.
    monkeypatch.setattr(native,'T',now.replace(minute=0,second=0,microsecond=0)-timedelta(hours=1))
    forcing=make_native_component_forecast(native.snapshot(hours=48),origin=origin,available_by=now-timedelta(seconds=1),horizon_hours=24,site=native.SITE)
    c=intake(tmp_path,monkeypatch,native=forcing,source_at=now-timedelta(seconds=2))
    import household.weather_originals as custody
    monkeypatch.setattr(custody,'_input_blob_signature',c.real_signature)
    frozen,reference,_=capture_forecast_inputs(c.item,**(c.args|dict(clock_now=lambda:datetime.now(timezone.utc))))
    assert now<=datetime.fromisoformat(reference['retained_at'])<=datetime.now(timezone.utc)<origin
    assert read_forecast_inputs(c.store,reference).content==frozen.content


def test_real_filesystem_clock_refuses_backdated_intake_retention(tmp_path,monkeypatch):
    c=intake(tmp_path,monkeypatch)
    import household.weather_originals as custody
    monkeypatch.setattr(custody,'_input_blob_signature',c.real_signature)
    with pytest.raises(ValueError,match='created or changed after retention'):
        capture_forecast_inputs(c.item,**c.args)
    assert not (c.store/'current.json').exists()


@pytest.mark.parametrize('damage',['snapshot','source','future_capture','model_bytes'])
def test_reidentified_capsules_cannot_change_originals(tmp_path,monkeypatch,owner_files,damage):
    c=intake(tmp_path,monkeypatch);owner,*_=owner_files;owner.clock=c.args['clock_now']
    frozen,_,_=capture_forecast_inputs(c.item,**(c.args|dict(component_owner=owner)))
    body=frozen.to_dict()
    if damage=='snapshot':body['input_snapshot']['fields']={}
    elif damage=='source':body['handoff']['sources']['power_receipt']['receipt_sha256']='f'*64
    elif damage=='future_capture':body['captured_at']=(c.origin+timedelta(seconds=1)).isoformat()
    else:body['component_selection']['model_raw']+=' '
    body['inputs_id']=identity({k:v for k,v in body.items() if k!='inputs_id'})
    with pytest.raises(ValueError):FrozenForecastIntake(canonical(body))


def test_late_capture_is_refused_without_a_forecast_pointer(tmp_path,monkeypatch):
    c=intake(tmp_path,monkeypatch);c.now[0]=c.origin+timedelta(seconds=1)
    with pytest.raises(ValueError):capture_forecast_inputs(c.item,**c.args)
    assert not (c.store/'current.json').exists()


def test_retention_crossing_issue_leaves_no_receipt_or_pointer(tmp_path,monkeypatch):
    c=intake(tmp_path,monkeypatch)
    import household.weather_originals as custody
    original=custody.retain_under_lock
    def late(*a,**kw):
        result=original(*a,**kw);c.now[0]=c.origin+timedelta(seconds=1);return result
    monkeypatch.setattr(custody,'retain_under_lock',late)
    with pytest.raises(ValueError):capture_forecast_inputs(c.item,**c.args)
    assert not (c.store/'current.json').exists()
    assert len(list((c.store/'weather-blobs').glob('*.json')))==1


def test_capture_quota_refusal_does_not_create_a_forecast_pointer(tmp_path,monkeypatch):
    c=intake(tmp_path,monkeypatch)
    with pytest.raises(ValueError):capture_forecast_inputs(c.item,**(c.args|dict(maximum_store_bytes=1)))
    assert not (c.store/'current.json').exists()
    assert not list((c.store/'weather-blobs').glob('*.json'))


def test_shared_refusal_during_capture_is_not_a_local_capture_miss(tmp_path,monkeypatch):
    c=intake(tmp_path,monkeypatch)
    from household.forecast_graph import ForecastOpportunity
    common=ForecastOpportunity(clock=c.args['clock_now'],guard=lambda:None)
    error=ValueError('source authority refused capture');calls=[]
    def once():
        calls.append(1)
        if len(calls)==1:raise error
    def capture(item):common.guard=once;common.verify()
    with pytest.raises(ValueError) as caught:
        consume(store=c.source,selected=c.document['producer'],shared_state_store=c.store,producer_revision='e'*40,
            maximum_store_bytes=16*1024**2,history_store=None,project_openhab=False,clock_now=c.args['clock_now'],guard=common.verify,capture_inputs=capture)
    assert caught.value is error and calls==[1]
    assert not (c.store/'current.json').exists()


def test_intake_capture_precedes_original_decode_and_preserves_source_only_publication(tmp_path,monkeypatch):
    c=intake(tmp_path,monkeypatch);events=[]
    import household.source_handoff_worker as worker
    import household.power_snapshot as power
    original=power.replay_power_snapshot
    def decode(*a,**kw):events.append('decode');return original(*a,**kw)
    monkeypatch.setattr(power,'replay_power_snapshot',decode)
    # Native stage admission is synthetic; original decoding and the private
    # capture/publication paths below run their actual implementations.
    monkeypatch.setattr(worker,'verified_runtime',lambda *a,**kw:c.document['sources']['power_receipt']['runtime_manifest'])
    monkeypatch.setattr(worker,'verify_runtime_files',lambda *a,**kw:None)
    from test_household_source_runtime_custody import synthetic_decoder_boundary
    synthetic_decoder_boundary(monkeypatch,worker)
    def capture(item):events.append('capture');return capture_forecast_inputs(item,**c.args)
    result=consume(store=c.source,selected=c.document['producer'],shared_state_store=c.store,producer_revision='e'*40,
        maximum_store_bytes=16*1024**2,history_store=None,project_openhab=False,clock_now=c.args['clock_now'],guard=lambda:None,capture_inputs=capture)
    assert events==['capture','decode']
    assert result['independent_forecast_inputs']['status']=='inputs_retained'
    assert result['models_executed'] is result['forecast_reissued'] is False
    from household.state_publication import read_current
    assert read_current(c.store)['forecast'] is None


def test_capture_miss_does_not_suppress_qualified_physical_facts(tmp_path,monkeypatch):
    c=intake(tmp_path,monkeypatch);c.now[0]=c.origin+timedelta(seconds=1)
    import household.source_handoff_worker as worker
    monkeypatch.setattr(worker,'verified_runtime',lambda *a,**kw:c.document['sources']['power_receipt']['runtime_manifest'])
    monkeypatch.setattr(worker,'verify_runtime_files',lambda *a,**kw:None)
    from test_household_source_runtime_custody import synthetic_decoder_boundary
    synthetic_decoder_boundary(monkeypatch,worker)
    result=consume(store=c.source,selected=c.document['producer'],shared_state_store=c.store,producer_revision='e'*40,
        maximum_store_bytes=16*1024**2,history_store=None,project_openhab=False,clock_now=c.args['clock_now'],guard=lambda:None,
        capture_inputs=lambda item:capture_forecast_inputs(item,**c.args))
    assert result['status']=='source_state_published'
    assert result['independent_forecast_inputs']['status']=='unavailable'
    failure=result['independent_forecast_inputs']['failure']
    assert failure['phase']=='capture'
    assert set(failure)=={'phase','code','frames'}
    assert 1<=len(failure['frames'])<=4
    assert all('/' not in frame['module'] for frame in failure['frames'])


@pytest.mark.parametrize('prepare',[False,True])
def test_existing_writer_opt_in_uses_selected_archive_and_keeps_models_disabled(tmp_path,monkeypatch,prepare):
    from hashlib import sha256
    from weather_learning.archive import Archive
    from weather_learning.native_forecast import _snapshot,_decode
    native=forecast(hours=24);archive=Archive(tmp_path/'archive')
    archive.store_snapshot(_snapshot(_decode(native['source_original'])))
    stage=tmp_path/'stage';stage.mkdir(mode=0o700)
    settings=tmp_path/'native-config.json'
    raw=canonical(dict(weather_source=dict(schema='earthship-weathernext-native-source/v1',archive_directory=str(archive.root),site=native['site'])))
    settings.write_bytes(raw);settings.chmod(0o600)
    cycle_raw=canonical(dict(forecast_config=str(settings)));(stage/'cycle.json').write_bytes(cycle_raw);(stage/'cycle.json').chmod(0o600)
    deployment=canonical(dict(cycle_sha256=sha256(cycle_raw).hexdigest(),original_bindings={str(settings):sha256(raw).hexdigest()}))
    (stage/'deployment.json').write_bytes(deployment);(stage/'deployment.json').chmod(0o600)
    selected=dict(stage=str(stage),deployment_sha256=sha256(deployment).hexdigest())
    c=intake(tmp_path,monkeypatch,native=native,producer=selected)
    import component_household_worker as writer
    import household.source_handoff_worker as consumer
    import household_cycle_pressure
    # Only deployment admission/resource accounting are synthetic here. Actual
    # archive selection, retained source decoding, storage and writer paths run.
    monkeypatch.setattr(writer,'effective_selection',lambda:selected)
    from contextlib import nullcontext
    monkeypatch.setattr('household.native_selection_reader.NativeSelectionReader',lambda **kw:nullcontext(lambda:selected))
    monkeypatch.setattr(writer,'verify_stage',lambda *a,**kw:None)
    monkeypatch.setattr(consumer,'verified_runtime',lambda *a,**kw:c.document['sources']['power_receipt']['runtime_manifest'])
    monkeypatch.setattr(consumer,'verify_runtime_files',lambda *a,**kw:None)
    from test_household_source_runtime_custody import synthetic_decoder_boundary
    synthetic_decoder_boundary(monkeypatch,consumer)
    monkeypatch.setattr(household_cycle_pressure,'PublicationHeadroom',lambda:SimpleNamespace(check=lambda:None))
    def forbidden(*a,**kw):pytest.fail('completed thermal/model path entered during capture')
    monkeypatch.setattr(writer,'read_current_originals',forbidden);monkeypatch.setattr(writer,'seal',forbidden)
    if prepare:
        import household.state_publication as publication
        commit=publication.publish_household_state
        def publish(*a,**kw):
            result=commit(*a,**kw);c.now[0]=c.origin+timedelta(seconds=1);return result
        monkeypatch.setattr(publication,'publish_household_state',publish)
    result=writer.run(state=tmp_path/'calibrated',view=tmp_path/'view.json',profile_path=tmp_path/'missing-profile',profile_sha256='f'*64,
        observation_path=tmp_path/'observation.json',publish=True,shared_state_store=c.store,shared_state_revision='e'*40,
        source_handoff_store=c.source,shared_independent_capture=True,shared_independent_prepare=prepare,clock=c.args['clock_now'])
    assert result['status']=='source_state_published' and result['models_executed'] is False
    assert result['independent_forecast_inputs']['status']=='inputs_retained'
    assert read_forecast_inputs(c.store,result['independent_forecast_inputs']['retention']).to_dict()['handoff']==c.document
    assert not (tmp_path/'view.json').exists() and not (tmp_path/'observation.json').exists()
    if prepare:
        assert result['independent_forecast_preparation']['status']=='prepared'
        assert result['independent_forecast_preparation']['forecast_published'] is False


def test_successful_weather_capture_reuses_decode_but_reopens_original(tmp_path,monkeypatch,cycle):
    import household.weather_originals as custody
    c=intake(tmp_path,monkeypatch,native=cycle.arguments['native_forecast']);cycle.owner.clock=c.args['clock_now']
    with custody.retained_input_reads():
        frozen,reference,weather=capture_forecast_inputs(c.item,**(c.args|dict(weather_owner=cycle.owner)))
        ref=frozen.to_dict()['weather_retention'];reads=[];read=custody._read_input_blob
        def checked(*a,**kw):reads.append(1);return read(*a,**kw)
        monkeypatch.setattr(custody,'_read_input_blob',checked)
        assert custody.read_weather_inputs(c.store,ref) is weather
        assert len(reads)==1
        path=c.store/'weather-blobs'/(ref['blob_sha256']+'.json')
        path.write_bytes(path.read_bytes()+b' ')
        with pytest.raises(ValueError,match='changed'):custody.read_weather_inputs(c.store,ref)
    assert custody._INPUT_READS.get() is None
