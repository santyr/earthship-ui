"""Phase integration with real raw query custody, synthetic model admission."""
from datetime import datetime,timedelta,timezone
from pathlib import Path
from types import SimpleNamespace
from contextlib import contextmanager
import pytest
from household.codec import canonical
from test_household_shared_thermal_collection import backend_fixture


@pytest.fixture
def case(tmp_path,monkeypatch,request):
    missing=getattr(request,'param',None)
    import household.source_handoff_worker as api
    import household.source_handoff as handoff
    import native_thermal_live as live
    import native_model_serving_receipt as serving
    import thermal_model.capture_guard as locks
    import native_thermal_forecast as forecasts
    from test_household_cycle_sources import config
    issue=datetime(2026,11,3,3,30,15,tzinfo=timezone.utc);now=[issue-timedelta(seconds=49)];events=[]
    early=tmp_path/'early';early.mkdir()
    adapter,backend,requests,query=backend_fixture(early,monkeypatch,at=issue-timedelta(seconds=25),missing_role=missing)
    backend.transport=SimpleNamespace(opener=lambda *a,**kw:pytest.fail('fixture collector called OpenHAB'))
    def connect(dsn):
        backend.budget.next_request=None
        backend.budget.begin()
    backend._connect=connect
    def collect(**kw):
        assert kw==dict(issue=issue,known_at=now[0]);backend.calls+=1;backend.budget.remaining()
        backend._connect('temperature')
        backend._connect('action journal')
        result=dict(native_source_paths={role:str(query) for role in ('air','mass','outdoor')},
            forecast={'origin':issue.isoformat()})
        if missing is None:
            result['current']={'mass':{'value':99}}
        else:
            result['missing_temperature_role']=missing
        return result
    monkeypatch.setattr(api,'_collect_optional_temperature',lambda original,**kwargs:collect(**kwargs))
    stage=tmp_path/'stage';stage.mkdir(mode=0o700)
    settings=stage/'forecast.json';settings.write_bytes(canonical({'synthetic':'original settings'}));settings.chmod(0o600)
    body=config(stage);body['forecast_config']=str(settings)
    path=stage/'cycle.json';path.write_bytes(canonical(body));path.chmod(0o600)
    evidence=tmp_path/'evidence';evidence.mkdir(mode=0o700)
    runtime_settings=dict(shared_lock=str(tmp_path/'native.lock'),evidence_directory=str(evidence),artifact_sha256='a'*64)
    model=SimpleNamespace(candidate={'fit':{'sensor_epochs':{'outdoor':backend.epochs['outdoor']}}});geometry=object()
    monkeypatch.setattr(live,'load_settings',lambda path:runtime_settings)
    monkeypatch.setattr(serving,'load_serving_selection',lambda *a,**kw:kw['guard']() or None)
    monkeypatch.setattr(serving,'read_serving_model',lambda *a,**kw:model)
    monkeypatch.setattr(live,'read_geometry',lambda *a,**kw:geometry)
    (stage/'issue-geometry.json').write_bytes(b'synthetic prepared geometry')
    monkeypatch.setattr(live,'geometry_path',lambda *a,**kw:stage/'issue-geometry.json')
    monkeypatch.setattr(live,'make_forecast_backend',lambda *a,**kw:backend)
    monkeypatch.setattr(live,'_read_monitoring_report',lambda *a:None)
    class Lock:
        def __init__(self,path):pass
        def __enter__(self):events.append('lock');return self
        def verify(self):pass
        def __exit__(self,*a):events.append('unlock')
    monkeypatch.setattr(locks,'SharedScoreLock',Lock)
    def sleep(seconds):now[0]+=timedelta(seconds=seconds)
    monkeypatch.setattr(api.time,'sleep',sleep)
    original=api.collect_common_thermal
    def detached(**kw):
        result=original(**kw);backend.budget.deadline=backend.budget.clock()-1;return result
    monkeypatch.setattr(api,'collect_common_thermal',detached)
    sources=dict(power_receipt=dict(snapshot=dict(code_revision='c'*40,domains={'energy':{'inverter_output_w':{
        'value':1000,'evidence':{'valid_until':(issue+timedelta(seconds=10)).isoformat()}}}}),runtime_manifest={'synthetic':'d'*64}))
    def physical(**kw):
        kw['guard']();kw['points'].verify(guard=kw['guard'])
        assert issue-timedelta(seconds=15)<=now[0]<issue and backend.budget.deadline<backend.budget.clock()
        assert backend.calls==1 and events[-1]=='unlock';events.append('physical');return sources
    monkeypatch.setattr(api,'collect_selected_physical',physical)
    document={'handoff_id':'a'*64};item={'document':document}
    def retain(result,**kw):
        kw['guard']();assert result['originals'] is sources;events.append('handoff')
    monkeypatch.setattr(handoff,'retain_collection',retain)
    monkeypatch.setattr(api,'read',lambda path:item)
    @contextmanager
    def lease(value):
        assert value is item;events.append('lease');yield;events.append('unlease')
    monkeypatch.setattr(api,'lease',lease)
    intake={'inputs_id':'e'*64}
    frozen=SimpleNamespace(to_dict=lambda:dict(intake));reference={'original':'retention'}
    captures=[]
    def capture(value,**kw):
        kw['guard']();assert value is item
        captures.append(kw)
        if kw['thermal_sources'] is not None:
            intake['thermal_retention']={'original':'thermal'}
            assert kw['thermal_sources']['model'] is model
            assert kw['thermal_sources']['inputs']['current']['mass']['value']==99
            assert kw['thermal_sources']['inputs']['forecast']['origin']==issue.isoformat()
        kw['selection_context'].update(weather_owner=None,component_owner=None,verify_bindings=lambda:None)
        events.append('capture');return frozen,reference,None
    monkeypatch.setattr(api,'capture_selected_inputs',capture)
    class Session:
        def __init__(self,**kw):pass
        def adopt(self,value,**kw):assert value==(frozen,reference,None);events.append('adopt')
        def retain_capture(self,**kw):kw['guard']();events.append('checkpoint')
    monkeypatch.setattr(api,'ForecastIntakePreparation',Session)
    def owners(**kw):
        kw['guard']();events.append('owners');return SimpleNamespace(weather_owner=None)
    monkeypatch.setattr(api,'select_capture_inputs',owners)
    monkeypatch.setattr(forecasts,'_numeric',lambda *a,**kw:pytest.fail('capture ran a forecast'))
    args=dict(selected={'stage':str(stage),'deployment_sha256':'f'*64},profile_path=tmp_path/'profile.json',profile_sha256='b'*64,
        weather_config=None,conditioning_selection=None,producer_revision='b'*40,store=tmp_path/'shared',handoff_store=tmp_path/'handoff',
        maximum_store_bytes=16*1024**2,publication_owner=object(),clock_now=lambda:now[0],guard=lambda:None)
    return SimpleNamespace(api=api,args=args,issue=issue,now=now,events=events,backend=backend,sources=sources,settings=settings,captures=captures)

@pytest.mark.parametrize('case',['mass'],indirect=True)
def test_missing_current_mass_keeps_qualified_weather_and_physical_capture(case):
    from household.codec import loads
    from weather_temperature_sources import replay_temperature_source

    result=case.api.capture_common_opportunity(**case.args)
    assert result['thermal_capture']==dict(geometry_present=True,missing_temperature_role='mass',inputs_retained=False)
    assert result['status']=='common_forecast_inputs_captured'
    assert result['automatic_actuation'] is False and result['models_executed'] is False
    assert result['thermal_capture_io']=={'openhab_request_attempts':0,'database_connection_attempts':2}
    assert {'physical','checkpoint'} <= set(case.events)
    [capture]=case.captures
    assert capture['thermal_sources'] is None
    retained=capture['retained_thermal']
    assert retained.inputs(guard=lambda:None)['forecast']['origin']==case.issue.isoformat()
    packets=loads(retained.packets)
    assert replay_temperature_source(packets['mass'])[0][1] is None
    assert all(replay_temperature_source(packets[role])[0][1] is not None for role in ('air','outdoor'))


def test_capture_phase_detaches_original_budget_and_retains_only_inputs(case):
    result=case.api.capture_common_opportunity(**case.args)
    assert result['thermal_capture']==dict(geometry_present=True,missing_temperature_role=None,inputs_retained=True)
    assert result['status']=='common_forecast_inputs_captured' and result['models_executed'] is False
    assert result['production_states_written'] is False and result['input_retention']=={'original':'retention'}
    assert result['thermal_capture_io']=={'openhab_request_attempts':0,'database_connection_attempts':2}
    assert case.events==['owners','lock','unlock','physical','handoff','lease','capture','adopt','checkpoint','unlease']
    assert case.backend.calls==1 and not (case.args['store']/'current.json').exists()


def test_io_observation_counts_transport_failures_and_restores_bindings(monkeypatch):
    import psycopg2
    from household.source_handoff_worker import _observe_thermal_capture_io
    from thermal_model.capture_readers import ReadBudget
    from thermal_model.installed_shade_live_inputs import LiveBackend,TelemetryTransport

    def refused_open(*args, **kwargs):
        raise OSError('OpenHAB unavailable')
    def refused_connection(dsn):
        raise psycopg2.OperationalError('Database unavailable')
    def refused_preflight():
        raise ValueError('Source expired')

    monotonic=[0]
    def sleep(delay):
        monotonic[0]+=delay
    backend=object.__new__(LiveBackend)
    backend.budget=ReadBudget(30,max_requests=3,clock=lambda:monotonic[0],sleeper=sleep)
    backend.transport=TelemetryTransport(base='http://127.0.0.1:8080/rest',
        token_reader=lambda:'fixture',budget=backend.budget,opener=refused_open)
    monkeypatch.setattr(psycopg2,'connect',refused_connection)
    with _observe_thermal_capture_io(backend) as counts:
        with pytest.raises(ValueError,match='Source expired'):
            backend.transport._request('/fixture',preflight=refused_preflight)
        with pytest.raises(OSError,match='OpenHAB unavailable'):
            backend.transport._request('/fixture')
        with pytest.raises(ValueError,match='source unavailable'):
            backend._connect('fixture')
        with pytest.raises(ValueError,match='request count exceeded'):
            backend._connect('fixture')
    assert counts=={'openhab_request_attempts':1,'database_connection_attempts':1}
    assert backend.transport.opener is refused_open
    assert '_connect' not in vars(backend)


@pytest.mark.parametrize('offset',[-53,-45])
def test_outside_original_preissue_window_cannot_acquire(case,offset):
    case.now[0]=case.issue+timedelta(seconds=offset)
    with pytest.raises(ValueError,match='preissue acquisition window'):case.api.capture_common_opportunity(**case.args)
    assert case.events==[] and case.backend.calls==0


def test_late_power_expiring_before_issue_cannot_become_captured_intake(case):
    case.sources['power_receipt']['snapshot']['domains']['energy']['inverter_output_w']['evidence']['valid_until']=case.issue.isoformat()
    with pytest.raises(ValueError,match='late inverter evidence'):case.api.capture_common_opportunity(**case.args)
    assert 'handoff' not in case.events and 'checkpoint' not in case.events


def test_source_configuration_changed_after_query_cannot_reach_late_collection(case,monkeypatch):
    def sleep(seconds):
        case.now[0]+=timedelta(seconds=seconds)
        if case.backend.calls:case.settings.write_bytes(b'changed original settings')
    monkeypatch.setattr(case.api.time,'sleep',sleep)
    with pytest.raises(ValueError,match='capture configuration changed'):case.api.capture_common_opportunity(**case.args)
    assert case.backend.calls==1 and 'physical' not in case.events and 'checkpoint' not in case.events


def test_runtime_drift_during_capture_cannot_be_recorded_as_one_release(case,monkeypatch,tmp_path):
    from hashlib import sha256
    import weather_learning.production_pv_runtime as runtime
    source=tmp_path/'runtime.py';source.write_bytes(b'original runtime');source.chmod(0o644)
    monkeypatch.setattr(runtime,'ROOT',tmp_path)
    monkeypatch.setattr(runtime,'runtime_manifest',lambda:{'runtime.py':sha256(source.read_bytes()).hexdigest()})
    def sleep(seconds):
        case.now[0]+=timedelta(seconds=seconds);source.write_bytes(b'changed runtime')
    monkeypatch.setattr(case.api.time,'sleep',sleep)
    with pytest.raises(ValueError,match='runtime|source files changed'):case.api.capture_common_opportunity(**case.args)
    assert 'physical' not in case.events and 'checkpoint' not in case.events


@pytest.mark.parametrize('phase',['captured','preparing','prepared'])
@pytest.mark.parametrize('original_extended,requested_extended',[(False,False),(False,True),(True,False),(True,True)])
def test_existing_same_issue_never_reacquires_or_replaces_unknown_started_inputs(case,monkeypatch,phase,original_extended,requested_extended):
    import household.forecast_opportunity as opportunity
    import household.weather_originals as originals
    document={'producer':case.args['selected'],'handoff_id':'a'*64,'sources':{'issue':case.issue.isoformat()}}
    frozen=SimpleNamespace(to_dict=lambda:{'schema':'earthship-frozen-forecast-intake/v3' if original_extended else 'earthship-frozen-forecast-intake/v2',
        'inputs_id':'e'*64,'handoff':document})
    checkpoint={'phase':phase,'input_retention':{'original':'existing receipt'}}
    monkeypatch.setattr(opportunity,'read_head',lambda store:('f'*64,checkpoint))
    monkeypatch.setattr(originals,'read_forecast_inputs',lambda *a:frozen)
    monkeypatch.setattr(opportunity,'read_for_input',lambda store,value:('f'*64,checkpoint,frozen))
    case.args['extended_pv']=requested_extended
    if original_extended!=requested_extended:
        with pytest.raises(ValueError,match='another extended geometry selection'):
            case.api.capture_common_opportunity(**case.args)
        assert case.backend.calls==0 and case.events==[]
        return
    result=case.api.capture_common_opportunity(**case.args)
    assert result['status']=='common_forecast_inputs_already_captured'
    assert 'thermal_capture_io' not in result and 'thermal_capture' not in result
    assert result['input_retention']==checkpoint['input_retention']
    assert case.backend.calls==0 and case.events==[]


@pytest.mark.parametrize('shared_owner',[False,True])
def test_selected_common_weather_avoids_unused_compatibility_original(case,monkeypatch,shared_owner):
    import thermal_weather_source as weather
    context={'original':'compatibility conditioning'};calls=[]
    case.args['weather_config']=case.settings.parent/'selected-weather.json'
    case.args['conditioning_selection']=case.settings.parent/'selection.json'
    def owners(**kw):
        kw['guard']();case.events.append('owners')
        return SimpleNamespace(weather_owner=object() if shared_owner else None)
    monkeypatch.setattr(case.api,'select_capture_inputs',owners)
    def collect(**kw):
        assert not shared_owner, 'selected common weather read a competing publication'
        kw['guard']();calls.append(kw);return context
    monkeypatch.setattr(weather,'collect_context',collect)
    result=case.api.capture_common_opportunity(**case.args)
    assert result['status']=='common_forecast_inputs_captured'
    assert case.captures[0]['thermal_sources']['weather_conditioning']==(None if shared_owner else context)
    assert len(calls)==(0 if shared_owner else 1)
    assert case.backend.calls==1 and result['models_executed'] is False
    assert 'checkpoint' in case.events


def test_optional_weather_absence_keeps_original_raw_capture(case,monkeypatch):
    import thermal_weather_source as weather
    case.args['conditioning_selection']=case.settings.parent/'missing-selection.json'
    monkeypatch.setattr(weather,'collect_context',lambda **kw:(_ for _ in ()).throw(ValueError('optional original context unavailable')))
    result=case.api.capture_common_opportunity(**case.args)
    assert result['status']=='common_forecast_inputs_captured' and case.backend.calls==1


def test_optional_weather_cannot_absorb_one_shot_shared_guard_failure(case,monkeypatch):
    import thermal_weather_source as weather
    case.args['conditioning_selection']=case.settings.parent/'selection.json';armed=[False]
    error=ValueError('original shared source guard refused')
    def guard():
        if armed[0]:armed[0]=False;raise error
    case.args['guard']=guard
    def context(**kw):armed[0]=True;kw['guard']()
    monkeypatch.setattr(weather,'collect_context',context)
    with pytest.raises(ValueError) as caught:case.api.capture_common_opportunity(**case.args)
    assert caught.value is error and 'physical' not in case.events and 'checkpoint' not in case.events


def test_absent_prepared_thermal_geometry_keeps_common_physical_and_forcing_capture(case,monkeypatch):
    import native_thermal_live as live
    import thermal_weather_source as weather
    (case.settings.parent/'issue-geometry.json').unlink()
    monkeypatch.setattr(live,'read_geometry',lambda *a,**kw:pytest.fail('missing geometry was read'))
    monkeypatch.setattr(weather,'collect_context',lambda **kw:pytest.fail('conditioning without geometry'))
    case.args['conditioning_selection']=case.settings.parent/'selection.json'
    result=case.api.capture_common_opportunity(**case.args)
    assert result['thermal_capture']==dict(geometry_present=False,missing_temperature_role=None,inputs_retained=False)
    assert result['status']=='common_forecast_inputs_captured' and case.backend.calls==1
    assert case.captures[0]['thermal_sources'] is None
    retained=case.captures[0]['retained_thermal']
    assert retained.inputs(guard=lambda:None)['forecast']['origin']==case.issue.isoformat()
    assert 'checkpoint' in case.events and result['models_executed'] is False


@pytest.mark.parametrize('error',[ValueError('geometry custody changed'),PermissionError('geometry not readable'),
    FileNotFoundError(2,'geometry dependency missing','/missing/dependency.json')])
def test_invalid_or_unreadable_geometry_is_not_normal_absence(case,monkeypatch,error):
    import native_thermal_live as live
    def refused(*a,**kw):raise error
    monkeypatch.setattr(live,'read_geometry',refused)
    with pytest.raises(type(error)) as caught:case.api.capture_common_opportunity(**case.args)
    assert caught.value is error and case.backend.calls==0 and 'checkpoint' not in case.events


@pytest.mark.parametrize('missing_error',[False,True])
def test_missing_geometry_cannot_absorb_shared_guard_failure(case,monkeypatch,missing_error):
    import native_thermal_live as live
    armed=[False]
    error=(FileNotFoundError(2,'original shared source refused',str(case.settings.parent/'issue-geometry.json'))
        if missing_error else ValueError('original shared source refused'))
    def guard():
        if armed[0]:armed[0]=False;raise error
    case.args['guard']=guard
    path=case.settings.parent/'issue-geometry.json';path.unlink()
    def selected(*a,**kw):
        armed[0]=True;return path
    monkeypatch.setattr(live,'geometry_path',selected)
    with pytest.raises(type(error)) as caught:case.api.capture_common_opportunity(**case.args)
    assert caught.value is error and case.backend.calls==0


def test_geometry_removed_during_qualified_read_is_drift_not_normal_absence(case,monkeypatch):
    import native_thermal_live as live
    path=case.settings.parent/'issue-geometry.json'
    def removed(*a,**kw):
        path.unlink();path.read_bytes()
    monkeypatch.setattr(live,'read_geometry',removed)
    with pytest.raises(FileNotFoundError):case.api.capture_common_opportunity(**case.args)
    assert case.backend.calls==0 and 'checkpoint' not in case.events


def test_late_boundary_crossed_during_guard_never_requests_negative_sleep(case,monkeypatch):
    target=case.issue-timedelta(seconds=15);sleeps=[]
    def guard():
        if target-timedelta(milliseconds=100)<=case.now[0]<target:
            case.now[0]=target+timedelta(milliseconds=1)
    def sleep(seconds):
        if seconds<0:raise ValueError('sleep length must be non-negative')
        sleeps.append(seconds);case.now[0]+=timedelta(seconds=seconds)
    monkeypatch.setattr(case.api.time,'sleep',sleep)
    result=case.api.capture_common_opportunity(**(case.args|dict(guard=guard)))
    assert result['status']=='common_forecast_inputs_captured'
    assert 'physical' in case.events and 'checkpoint' in case.events
    assert all(seconds>=0 for seconds in sleeps)


@pytest.mark.parametrize('fail',[False,True])
def test_prior_checkpoint_and_late_capture_share_one_bounded_input_scope(case,monkeypatch,fail):
    import household.weather_originals as custody
    import household.forecast_opportunity as checkpoints
    scopes=[];capture=case.api.capture_selected_inputs
    def head(store):
        scope=custody._INPUT_READS.get();assert scope is not None;scopes.append(scope)
        if fail:raise ValueError('original checkpoint refused')
        return None
    def late(*args,**kwargs):
        assert custody._INPUT_READS.get() is scopes[0]
        return capture(*args,**kwargs)
    monkeypatch.setattr(checkpoints,'read_head',head)
    monkeypatch.setattr(case.api,'capture_selected_inputs',late)
    assert custody._INPUT_READS.get() is None
    if fail:
        with pytest.raises(ValueError,match='original checkpoint refused'):
            case.api.capture_common_opportunity(**case.args)
    else:
        assert case.api.capture_common_opportunity(**case.args)['status']=='common_forecast_inputs_captured'
        assert case.events[-1]=='unlease'
    assert len(scopes)==1 and custody._INPUT_READS.get() is None


def test_original_history_query_uses_later_cutoff_and_still_runs_once(case,monkeypatch):
    collected=[];original=case.api.collect_common_thermal
    def collect(**kw):
        assert kw['known_at']==case.issue-timedelta(seconds=25)
        collected.append(kw['known_at']);return original(**kw)
    monkeypatch.setattr(case.api,'collect_common_thermal',collect)
    result=case.api.capture_common_opportunity(**case.args)
    assert result['status']=='common_forecast_inputs_captured'
    assert collected==[case.issue-timedelta(seconds=25)] and case.backend.calls==1
    retained=case.captures[0]['retained_thermal']
    assert retained.cutoff==collected[0]
    assert case.events.index('unlock')<case.events.index('physical')
    assert case.now[0]==case.issue-timedelta(seconds=15)


def test_guard_failure_during_history_wait_precedes_raw_acquisition(case):
    failure=ValueError('original guard failed while awaiting history cutoff')
    def guard():
        if case.now[0]>=case.issue-timedelta(seconds=30):raise failure
    with pytest.raises(ValueError) as caught:
        case.api.capture_common_opportunity(**(case.args|dict(guard=guard)))
    assert caught.value is failure
    assert case.backend.calls==0 and 'physical' not in case.events and 'checkpoint' not in case.events


def test_history_wait_uses_actual_cutoff_when_guard_crosses_target(case,monkeypatch):
    target=case.issue-timedelta(seconds=25);sleeps=[];seen=[]
    stopped=ValueError('recorded actual query cutoff')
    def guard():
        if target-timedelta(milliseconds=100)<=case.now[0]<target:
            case.now[0]=target+timedelta(milliseconds=1)
    def sleep(seconds):
        assert seconds>=0;sleeps.append(seconds);case.now[0]+=timedelta(seconds=seconds)
    def collect(**kw):seen.append(kw['known_at']);raise stopped
    monkeypatch.setattr(case.api.time,'sleep',sleep)
    monkeypatch.setattr(case.api,'collect_common_thermal',collect)
    with pytest.raises(ValueError) as caught:
        case.api.capture_common_opportunity(**(case.args|dict(guard=guard)))
    assert caught.value is stopped and seen==[target+timedelta(milliseconds=1)]
    assert sleeps and 'physical' not in case.events


def test_history_cannot_hold_source_lock_into_original_late_power_window(case,monkeypatch):
    original=case.api.collect_common_thermal
    def delayed(**kw):
        result=original(**kw);case.now[0]=case.issue-timedelta(seconds=15);return result
    monkeypatch.setattr(case.api,'collect_common_thermal',delayed)
    with pytest.raises(ValueError,match='early source lock window expired'):
        case.api.capture_common_opportunity(**case.args)
    assert case.backend.calls==1 and 'physical' not in case.events and 'checkpoint' not in case.events
