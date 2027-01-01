"""Actual kernels after retained-input/source gates; native admission is synthetic."""
from datetime import datetime,timedelta
from pathlib import Path
from hashlib import sha256
from types import SimpleNamespace
import pytest
from test_production_pv_runtime import owner_files
from test_household_independent_component_energy import supported_inputs
from test_household_forecast_intake import intake
from household.codec import canonical,identity
from household.forecast_graph import ForecastOpportunity
from household.source_handoff_worker import ForecastIntakePreparation,QualifiedForecastIntake,capture_forecast_inputs,consume
from test_independent_weather_custody import retained_weather,serving,selected


def geometry(c,*,days=None,prepared_at=None,site=None):
    from test_native_calendar_geometry import packet,PRODUCER
    from site_daylight import CALENDAR_SCHEMA
    from zoneinfo import ZoneInfo
    zone=ZoneInfo('America/Denver');at=c.now[0] if prepared_at is None else prepared_at;origin=c.origin
    first=origin.astimezone(zone).date();last=(origin+timedelta(hours=24)).astimezone(zone).date()
    if days is not None:last=first+timedelta(days=days-1)
    root=c.store.parent/('geometry' if days is None else 'geometry-'+str(days));root.mkdir(mode=0o700)
    refs=[]
    for i in range((last-first).days+1):
        day=(first+timedelta(days=i)).isoformat();series=packet(day,now=at,site=site);body=series.to_dict()
        value=dict(schema=CALENDAR_SCHEMA,day=day,artifact_sha256='a'*64,runtime_sha256='b'*64,producer_sources=PRODUCER,
            geometry=body,geometry_sha256=series.sha256,geometry_bytes_sha256=sha256(canonical(body)).hexdigest(),prepared_at=at.isoformat(),custody_kind='native_prepared')
        value['preparation_sha256']=identity(value);raw=canonical(value);path=root/(day+'.json');path.write_bytes(raw);path.chmod(0o600)
        refs.append(dict(day=day,path=str(path),original_file_sha256=sha256(raw).hexdigest(),preparation_sha256=value['preparation_sha256'],
            geometry_sha256=series.sha256,geometry_bytes_sha256=value['geometry_bytes_sha256'],requested_at=body['request']['requested_at'],
            available_at=series.descriptor()['available_at'],prepared_at=value['prepared_at']))
    source=dict(schema='earthship-selected-native-calendar-input/v1',requested_at=at.isoformat(),selection=c.document['producer'],
        cycle_sha256='c'*64,config_path=str(c.store.parent/'native-config'),config_sha256='d'*64,artifact_sha256='a'*64,
        runtime_sha256='b'*64,producer_sources=PRODUCER,packets=refs,automatic_actuation=False)
    source['source_id']=identity(source);return dict(source=source)


def consumer(c,session,capture,monkeypatch,*,events=None,after_publication=None,decoder_failure=False,publish_forecast=False,maximum_store_bytes=16*1024**2):
    import household.source_handoff_worker as worker
    import household.power_snapshot as decoder
    import household.state_publication as publication
    events=events if events is not None else []
    monkeypatch.setattr(worker,'verified_runtime',lambda *a,**kw:c.document['sources']['power_receipt']['runtime_manifest'])
    monkeypatch.setattr(worker,'verify_runtime_files',lambda *a,**kw:None)
    from test_household_source_runtime_custody import synthetic_decoder_boundary
    synthetic_decoder_boundary(monkeypatch,worker)
    decode=decoder.replay_power_snapshot
    def replay(*a,**kw):
        events.append('decode')
        if decoder_failure:raise ValueError('original decoder refused')
        return decode(*a,**kw)
    monkeypatch.setattr(decoder,'replay_power_snapshot',replay)
    publish=publication.publish_household_state
    def commit(*a,**kw):
        result=publish(*a,**kw);events.append('physical_publication');c.now[0]=c.origin+timedelta(seconds=1)
        if after_publication is not None:after_publication()
        return result
    monkeypatch.setattr(publication,'publish_household_state',commit)
    return consume(store=c.source,selected=c.document['producer'],shared_state_store=c.store,producer_revision=c.args['producer_revision'],
        maximum_store_bytes=maximum_store_bytes,history_store=None,project_openhab=False,clock_now=c.args['clock_now'],guard=session.publication_owner.verify,
        capture_inputs=capture,preparation=session,publish_forecast=publish_forecast)


@pytest.fixture
def energy_case(supported_inputs,tmp_path,monkeypatch):
    from weather_learning.native_forecast import make_native_component_forecast,_snapshot,_decode
    from weather_learning.config import Site
    from test_household_power_flows import declaration
    owner,load,issue,native=supported_inputs
    native=make_native_component_forecast(_snapshot(_decode(native['source_original'])),origin=issue,available_by=issue-timedelta(seconds=1),horizon_hours=24,site=Site(**native['site']))
    c=intake(tmp_path,monkeypatch,native=native,source_overrides=dict(ac_load_source=load,load_topology_source=declaration(issue)))
    owner.clock=c.args['clock_now'];common=ForecastOpportunity(clock=c.args['clock_now'],guard=lambda:None)
    session=ForecastIntakePreparation(publication_owner=common,clock_now=c.args['clock_now']);calendar=geometry(c)
    def capture(item):
        captured=capture_forecast_inputs(item,**(c.args|dict(component_owner=owner,calendar=calendar)))
        session.adopt(captured,component_owner=owner,weather_owner=None)
        return captured
    return SimpleNamespace(c=c,owner=owner,session=session,capture=capture)


def test_qualification_is_not_a_caller_boolean_and_unqualified_inputs_cannot_run(energy_case):
    case=energy_case
    with pytest.raises(TypeError):QualifiedForecastIntake()
    with pytest.raises(ValueError):case.session.prepare(True)
    assert case.session.prepared is None and case.session.publication_owner.numerical_cache=={}


@pytest.mark.parametrize('message',[
    'current native origin receipt expired before publication',
    'current native origin receipt unavailable',
    'native thermal query changed during capture',
])
def test_thermal_capture_failure_preserves_only_supported_domains(energy_case,monkeypatch,message):
    from household import thermal_inputs
    from household.source_handoff_worker import THERMAL_SOURCE_FIELDS
    from household.state_publication import read_current

    case=energy_case
    thermal_sources=dict.fromkeys(THERMAL_SOURCE_FIELDS)
    thermal_sources['inputs']={'forecast':case.c.args['native_forecast']}
    case.c.args['thermal_sources']=thermal_sources

    def refuse(**kwargs):
        raise ValueError(message)

    monkeypatch.setattr(thermal_inputs,'freeze_thermal_inputs',refuse)
    if message=='native thermal query changed during capture':
        with pytest.raises(ValueError,match=message):
            case.capture(case.c.item)
        return
    result=consumer(case.c,case.session,case.capture,monkeypatch,publish_forecast=True)
    assert result['independent_forecast_preparation']['forecast_published']
    assert case.session.prepared['thermal_status']==dict(
        attempted=False,available=False,reason='selected_thermal_inputs_unavailable')
    forecast=read_current(case.c.store)['forecast']
    assert forecast['origin']==case.c.origin.isoformat()
    assert all(forecast['component_status'][key]['available'] for key in ('pv','load','storage'))
    assert not forecast['component_status']['thermal']['available']


@pytest.mark.parametrize('maximum',[16*1024**2,4*1024**3,8*1024**3])
def test_missing_thermal_inputs_publish_capable_energy_with_explicit_thermal_unavailability(energy_case,monkeypatch,maximum):
    from household.state_publication import read_current
    from household.forecast_originals import read_original
    case=energy_case;case.c.args['thermal_capture']=True;case.c.args['maximum_store_bytes']=maximum
    result=consumer(case.c,case.session,case.capture,monkeypatch,publish_forecast=True,maximum_store_bytes=maximum)
    assert result['independent_forecast_preparation']['forecast_published'] is True
    original=case.session.prepared
    assert original['schema']=='earthship-independent-forecast-preparation/v2'
    assert original['thermal'] is None
    assert original['thermal_status']==dict(attempted=False,available=False,reason='selected_thermal_inputs_unavailable')
    state=read_current(case.c.store)
    assert state['forecast']['component_status']['thermal']==dict(available=False,reason='selected_thermal_inputs_unavailable')
    assert all(state['forecast']['component_status'][key]['available'] for key in ('pv','load','storage'))
    targets={product['target'] for product in state['forecast']['products']}
    assert {'potential_pv','household_demand','reported_soc','captured_pv'}<=targets
    assert not {'air_temperature','mass_temperature'}&targets
    assert read_original(case.c.store,state['forecast'])==original
    from household.forecast_originals import replay_original
    from household.weather_originals import read_forecast_inputs
    frozen=read_forecast_inputs(case.c.store,original['input_retention'])
    replay=replay_original(original,frozen,store=case.c.store)
    assert replay['numerical_values_identical'] is True and replay['independent_cache'] is True
    assert read_current(case.c.store)==state
    assert result['shared_state']['publication_retention_status']=='CONFIRMED'


@pytest.mark.parametrize('damage',['bytes','replacement'])
def test_point_checks_keep_live_source_and_file_checks_without_decoding_capsule(energy_case,monkeypatch,damage):
    import os
    import household.source_handoff_worker as worker
    from household.source_handoff import FrozenForecastIntake
    case=energy_case;result=consumer(case.c,case.session,case.capture,monkeypatch)
    assert result['independent_forecast_preparation']['status']=='prepared'
    qualified=case.session._qualified;calls=[];unchanged=worker.unchanged
    def source(item):calls.append(1);return unchanged(item)
    def forbidden(*a,**kw):pytest.fail('point verification decoded the bulk immutable capsule')
    monkeypatch.setattr(worker,'unchanged',source)
    monkeypatch.setattr(FrozenForecastIntake,'to_dict',forbidden)
    exposed=qualified.reference;exposed['blob_signature'][2]+=1
    assert qualified.verify_source() and qualified.verify_source()
    assert calls==[1,1]
    path=case.c.store/'weather-blobs'/(qualified.reference['blob_sha256']+'.json')
    if damage=='bytes':path.write_bytes(path.read_bytes()+b'\n')
    else:
        replacement=path.with_name('replacement');replacement.write_bytes(path.read_bytes());replacement.chmod(0o600)
        os.replace(replacement,path)
    with pytest.raises(ValueError,match='qualified pre-issue inputs changed'):qualified.verify_source()
    assert calls==[1,1,1]


def test_real_admitted_demand_source_cannot_enter_an_earlier_capture(supported_inputs,tmp_path,monkeypatch):
    from weather_learning.native_forecast import make_native_component_forecast,_snapshot,_decode
    from weather_learning.config import Site
    _,load,issue,native=supported_inputs
    forcing=make_native_component_forecast(_snapshot(_decode(native['source_original'])),origin=issue,
        available_by=issue-timedelta(minutes=3),horizon_hours=24,site=Site(**native['site']))
    c=intake(tmp_path,monkeypatch,native=forcing,source_at=issue-timedelta(minutes=2),source_overrides=dict(ac_load_source=load))
    with pytest.raises(ValueError,match='demand model unavailable at source capture'):
        capture_forecast_inputs(c.item,**c.args)
    assert not (c.store/'current.json').exists()


def test_actual_demand_pv_storage_wait_for_original_decode_and_physical_commit(energy_case,monkeypatch):
    import household_ac_load_model as load
    case=energy_case;events=[];project=case.owner.project;demand=load.project_load
    def pv(**kw):events.append('pv');return project(**kw)
    def ac(*a,**kw):events.append('load');return demand(*a,**kw)
    monkeypatch.setattr(case.owner,'project',pv);monkeypatch.setattr(load,'project_load',ac)
    def capture(item):events.append('capture');return case.capture(item)
    result=consumer(case.c,case.session,capture,monkeypatch,events=events)
    assert events[:3]==['capture','decode','physical_publication']
    assert events.count('pv')==events.count('load')==1
    assert result['independent_forecast_preparation']['status']=='prepared'
    assert result['models_executed'] is True and result['forecast_reissued'] is False
    value=case.session.prepared;asserted={p['target']:p for p in case.session.bundle['products']}
    assert {'potential_pv','household_demand','reported_soc','captured_pv'}<=set(asserted)
    assert sum(r['value'] for r in asserted['household_demand']['intervals'])==value['energy']['load_forecast']['total_ac_kwh']
    assert value['source_qualification']['source_receipt_sha256']==case.c.document['sources']['power_receipt']['receipt_sha256']
    assert result['independent_forecast_preparation']['forecast_published'] is False
    from household.state_publication import read_current
    assert read_current(case.c.store)['forecast'] is None
    before=case.session.prepared;bundle=case.session.bundle;calls=list(events)
    case.c.now[0]+=timedelta(seconds=1)
    assert case.session.prepare(case.session._qualified)==before
    assert case.session.bundle==bundle and events==calls


def test_failed_original_decode_never_runs_any_model(energy_case,monkeypatch):
    case=energy_case
    def forbidden(**kw):pytest.fail('model before original decoding succeeded')
    monkeypatch.setattr(case.owner,'project',forbidden)
    with pytest.raises(ValueError,match='original decoder refused'):
        consumer(case.c,case.session,case.capture,monkeypatch,decoder_failure=True)
    assert case.session.prepared is None and not (case.c.store/'current.json').exists()


def test_post_capture_model_change_preserves_confirmed_physical_publication(energy_case,monkeypatch):
    case=energy_case
    result=consumer(case.c,case.session,case.capture,monkeypatch,
        after_publication=lambda:case.owner.path.write_bytes(case.owner.raw+b'\n'))
    assert result['status']=='source_state_published' and result['production_states_written'] is True
    assert result['independent_forecast_preparation']['status']=='failed_after_source_publication'
    assert result['forecast_reissued'] is False and case.session.prepared is None
    from household.state_publication import read_current
    state=read_current(case.c.store)
    assert state['forecast'] is None
    from household.state_confirmation import read_confirmed_state
    marker,confirmed=read_confirmed_state(case.c.store,state['state_id'],guard=lambda:None)
    assert confirmed==state
    assert result['shared_state']['publication_retention_status']=='CONFIRMED'
    assert result['shared_state']['publication_confirmation_id']==marker['confirmation_id']


@pytest.mark.parametrize('failure',[None,'numerical','authority','cycle_authority','source_authority','confirmation'])
def test_retained_weather_prepares_without_archive_reads_and_preserves_refusals(retained_weather,tmp_path,monkeypatch,failure):
    retained=retained_weather;owner=retained['owner'];native=retained['frozen'].to_dict()['native_forecast']
    c=intake(tmp_path,monkeypatch,native=native,source_overrides=dict(power_receipt=retained['receipt']))
    c.args['producer_revision']=retained['snapshot']['code_revision']
    owner.clock=c.args['clock_now'];owner.owner.clock=owner.clock
    session=ForecastIntakePreparation(publication_owner=ForecastOpportunity(clock=owner.clock,guard=lambda:None),clock_now=owner.clock)
    def forbidden(*args,**kwargs):pytest.fail('mutable archive read after original input capture')
    def capture(item):
        try:captured=capture_forecast_inputs(item,**(c.args|dict(weather_owner=owner)))
        except (OSError,ValueError,TimeoutError) as error:raise AssertionError('weather fixture must pass pre-issue capture') from error
        session.adopt(captured,weather_owner=owner,component_owner=None)
        monkeypatch.setattr(owner.archive,'read',forbidden)
        monkeypatch.setattr(owner.archive,'eligible_snapshot',forbidden)
        if failure=='numerical':
            def prepare(*a,**kw):raise ArithmeticError('local weather calculation failed')
            monkeypatch.setattr(owner,'prepare_inputs',prepare)
        elif failure in ('authority','cycle_authority','source_authority'):
            error=ValueError('one shot selected weather authority refusal');calls=[]
            def guard():
                calls.append(True)
                if len(calls)==1:raise error
            prepare=owner.owner.prepare if failure=='source_authority' else owner.prepare_inputs
            def failed_prepare(*a,**kw):
                if failure=='authority':owner.owner.guard=guard
                else:owner.guard=guard
                return prepare(*a,**kw)
            if failure=='source_authority':monkeypatch.setattr(owner.owner,'prepare',failed_prepare)
            else:monkeypatch.setattr(owner,'prepare_inputs',failed_prepare)
        return captured
    import household.weather_originals as originals
    confirm=originals.confirm_weather_publication
    if failure=='confirmation':
        def unavailable(*a,**kw):raise OSError('weather confirmation unavailable after commit')
        monkeypatch.setattr(originals,'confirm_weather_publication',unavailable)
    result=consumer(c,session,capture,monkeypatch,publish_forecast=True)
    status=result['independent_forecast_preparation']['status']
    assert result['production_states_written'] is True
    if failure in ('authority','cycle_authority','source_authority'):
        assert status=='failed_after_source_publication' and session.prepared is None
    else:
        available=failure in (None,'confirmation')
        assert status==('published' if available else 'prepared')
        assert session.prepared['weather_status']['available'] is available
        if available:
            assert session.weather_evidence['schema']=='earthship-cycle-weather-original/v2'
            assert session.bundle['weather']==session.prepared['weather']
            from household.forecast_originals import read_original
            from household.state_publication import read_current
            current=read_current(c.store)
            assert read_original(c.store,current['forecast'])==session.prepared
            if failure=='confirmation':
                assert not (c.store/'weather-emissions').exists()
                raw=(c.store/'current.json').read_bytes()
                original_clock=c.now[0];c.now[0]+=timedelta(seconds=3)
                monkeypatch.setattr(originals,'confirm_weather_publication',confirm)
                assert session.publish(physical_state=current,store=c.store,maximum_store_bytes=16*1024**2)==current
                assert (c.store/'current.json').read_bytes()==raw and owner.clock()>original_clock
            from household.shared_weather_emissions import read_shared_weather_emission
            from household.shared_weather_queue import SharedWeatherQueue
            from weather_learning.shadow import ShadowStore
            markers=list((c.store/'weather-emissions').glob('*.json'))
            assert len(markers)==1
            emission,published,original=read_shared_weather_emission(c.store,markers[0].stem)
            assert published==current and original==session.weather_evidence
            assert emission['confirmed_at']==owner.clock().isoformat()
            assert emission['published_rows']
            queue=SharedWeatherQueue(ShadowStore(tmp_path/'weather-outcomes'),c.store)
            assert queue.register_shared(emission['emission_id'])
            with queue.connect() as db:
                assert db.execute('SELECT COUNT(*) FROM shared_weather_targets').fetchone()[0]==len(emission['score_rows'])
            from household.forecast_originals import replay_original
            assert replay_original(session.prepared,session._capture[0],weather_evidence=session.weather_evidence)['numerical_values_identical']
            # Both immutable bindings must remain guarded, including weather.
            qualified=session._qualified;assert len(qualified._input_bindings)==2
            path=qualified._input_bindings[1][0];path.write_bytes(path.read_bytes()+b'\n')
            with pytest.raises(ValueError,match='qualified pre-issue inputs changed'):qualified.verify_source()
        else:
            assert session.weather_evidence is None
            assert result['models_executed'] is None  # Failure before a product does not prove kernel execution.


@pytest.mark.parametrize('message,code',[
    ('source handoff opportunity expired or future','source_opportunity_expired'),
    ('private token and /private/config/path','unclassified'),
])
def test_publication_failure_keeps_bounded_operator_location_without_private_text(energy_case,monkeypatch,message,code):
    case=energy_case
    def refused(**kw):raise ValueError(message)
    monkeypatch.setattr(case.session,'publish',refused)
    result=consumer(case.c,case.session,case.capture,monkeypatch,publish_forecast=True)
    failure=result['independent_forecast_preparation']['failure']
    assert failure['phase']=='publication' and failure['code']==code
    assert 1<=len(failure['frames'])<=4
    assert failure['frames'][-1]['function']=='refused'
    assert all('/' not in frame['module'] for frame in failure['frames'])
    assert message not in str(failure)
    assert result['production_states_written'] is True


@pytest.mark.parametrize('message,code',[
    ('private specialist detail /private/config','unclassified'),
    ('current native origin receipt expired before publication','thermal_initial_receipt_expired'),
])
def test_specialist_diagnostic_is_operator_only_and_preserves_numerical_receipt(energy_case,monkeypatch,message,code):
    from household.source_handoff_worker import _preparation_failure
    case=energy_case;original=case.session.prepare
    def prepare(qualified):
        value=original(qualified)
        try:raise ValueError(message)
        except ValueError as error:case.session.thermal_failure=_preparation_failure(error,'thermal_preparation')
        return value
    monkeypatch.setattr(case.session,'prepare',prepare)
    result=consumer(case.c,case.session,case.capture,monkeypatch,publish_forecast=True)
    failure=result['independent_forecast_preparation']['thermal_failure']
    assert failure['phase']=='thermal_preparation' and failure['code']==code
    assert result['independent_forecast_preparation']['forecast_published']
    assert message not in str(result) and '/private/config' not in str(result)
    assert 'thermal_failure' not in case.session.prepared


@pytest.mark.parametrize('case', ['success','timeout','superseded','expired','wrong_delivery','budget','unconfirmed'])
def test_delivery_can_confirm_only_current_forecast_once(energy_case,monkeypatch,case):
    from household import state_confirmation_writer as confirmation, state_projection_transport as transport
    from household.state_publication import read_current
    from household import source_handoff_worker as worker
    c=energy_case.c
    original=confirmation.confirm_committed_state
    attempts=[]
    delivered=[]
    def intermittent(store,state,**kwargs):
        if state['forecast'] is not None:
            if not delivered:
                raise TimeoutError('prior guard')
            attempts.append(state['state_id'])
            if case=='budget':
                kwargs['maximum_store_bytes']=1
        return original(store,state,**kwargs)
    def deliver(store,**kwargs):
        state=read_current(store)
        delivered.append(state)
        if case=='expired':
            c.now[0]=datetime.fromisoformat(state['forecast']['valid_until'])
        if case=='superseded':
            monkeypatch.setattr('household.state_publication.read_current',lambda store:None)
        return dict(status='superseded' if case=='unconfirmed' else 'confirmed',
                    state_id='a'*64 if case=='wrong_delivery' else state['state_id'])
    def guard():
        if case=='timeout':
            raise TimeoutError('private guard detail')
    def with_delivery(**kwargs):
        return worker.consume(**dict(kwargs,project_openhab=True,delivery_guard=guard))
    monkeypatch.setattr(confirmation,'confirm_committed_state',intermittent)
    monkeypatch.setattr(transport,'attempt_committed_projection',deliver)
    monkeypatch.setitem(consumer.__globals__,'consume',with_delivery)
    result=consumer(c,energy_case.session,energy_case.capture,monkeypatch,publish_forecast=True)
    shared=result['shared_state']
    assert len(delivered)==1 and delivered[0]==read_current(c.store)
    assert attempts==([result['state_id']] if case in ('success','budget') else [])
    if case=='success':
        marker,state=confirmation.read_confirmed_state(c.store,result['state_id'],guard=lambda:None)
        assert marker['confirmation_id']==shared['publication_confirmation_id']
        assert state==delivered[0] and shared['publication_retention_status']=='CONFIRMED'
        assert shared['confirmation_retry']=='confirmed'
    else:
        assert shared['publication_retention_status']=='FAILED_AFTER_PUBLICATION'
        assert shared.get('confirmation_retry')==dict(timeout='timeout',superseded='superseded',
            expired='validation_refused',budget='validation_refused').get(case)
