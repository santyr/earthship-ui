"""Real native kernels/admission constructors over synthetic original sources."""
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime,timedelta
import sys

import pytest
from test_household_thermal_intake import case,source_context,originals,bind,retain,retained_weather,serving,selected
from test_native_thermal_forecast import ISSUE
from household.codec import canonical,identity
from household.snapshot import HouseholdSnapshot
from household.source_handoff_worker import ForecastIntakePreparation,_qualified_intake
from household.forecast_graph import ForecastOpportunity
from household.thermal_inputs import ThermalForecastOwner,validate_thermal_preparation,replay_thermal_preparation
from household.forecast_originals import original_bundle,validate_original,read_original,replay_original
from household.state_publication import assemble_household_state,publish_household_state,read_current


@contextmanager
def numeric_calls(*,interrupt=False):
    import native_thermal_forecast as native
    def control():pass
    counts={'numeric':0,'control':0};codes={native._numeric.__code__:'numeric',control.__code__:'control'}
    def event(code,*args):
        counts[codes[code]]+=1
        if interrupt and codes[code]=='numeric':raise Interrupted('actual native kernel entry interrupted')
    tool=5;sys.monitoring.use_tool_id(tool,'thermal-qualification')
    try:
        sys.monitoring.register_callback(tool,sys.monitoring.events.PY_START,event)
        for code in codes:sys.monitoring.set_local_events(tool,code,sys.monitoring.events.PY_START)
        control();assert counts['control']==1
        yield counts
    finally:
        for code in codes:sys.monitoring.set_local_events(tool,code,0)
        sys.monitoring.register_callback(tool,sys.monitoring.events.PY_START,None);sys.monitoring.free_tool_id(tool)


def prepared(case,*,checkpoint=False):
    frozen=bind(case);reference=retain(case,frozen);body=frozen.to_dict();c=case[1]
    common=ForecastOpportunity(clock=c.args['clock_now'],guard=lambda:None)
    session=ForecastIntakePreparation(publication_owner=common,clock_now=c.args['clock_now'])
    session.adopt((frozen,reference,None),weather_owner=None,component_owner=None)
    q=_qualified_intake(frozen,reference,store=c.store,snapshot=HouseholdSnapshot(canonical(body['input_snapshot'])),
        runtime=c.document['sources']['power_receipt']['runtime_manifest'],original_replay=None,source_check=lambda:None,
        full_check=lambda:None,now=ISSUE.isoformat())
    physical=assemble_household_state(snapshot=body['input_snapshot'],forecast=None,advisories=None,history={},
        applicability={},previous_state=None,now=ISSUE.isoformat())
    publish_household_state(physical,store=c.store,expected_current_id=None,guard=lambda:None)
    if checkpoint:
        session.retain_capture(store=c.store,maximum_store_bytes=16*1024**2,guard=lambda:None)
        session._physical_state_id=physical['state_id']
    value=session.prepare(q)
    return session,q,frozen,value,physical


def test_actual_native_builder_common_products_cache_and_explicit_replay(case):
    with numeric_calls() as calls:
        session,q,frozen,value,physical=prepared(case)
        assert calls['numeric']==1
        assert value['schema']=='earthship-independent-forecast-preparation/v2'
        assert value['thermal_status']==dict(attempted=True,available=True,reason=None)
        thermal=value['thermal'];assert validate_thermal_preparation(thermal,case[4])==thermal
        bundle=original_bundle(value,frozen,store=case[1].store)
        assert {p['target'] for p in bundle['products']}=={'air_temperature','mass_temperature'}
        assert all(p['input_snapshot_id']==frozen.to_dict()['input_snapshot']['snapshot_id'] for p in bundle['products'])
        assert bundle['component_status']['thermal']==dict(available=True,reason=None)
        assert bundle['computed_at']>=thermal['computed_at']
        case[1].now[0]+=timedelta(seconds=1)
        assert session.prepare(q)==value and calls['numeric']==1
        assert replay_thermal_preparation(thermal,case[4],model=case[0][0])
        assert calls['numeric']==2
        replay_original(value,frozen,thermal_inputs=case[4],thermal_model=case[0][0],store=case[1].store)
        assert calls['numeric']==3


def test_publication_readback_catalog_and_retry_never_reinfer(case):
    with numeric_calls() as calls:
        session,q,frozen,value,physical=prepared(case,checkpoint=True)
        state=session.publish(physical_state=physical,store=case[1].store,maximum_store_bytes=16*1024**2)
        assert read_current(case[1].store)==state
        assert read_original(case[1].store,state['forecast'])==value
        assert session.publish(physical_state=state,store=case[1].store,maximum_store_bytes=16*1024**2)==state
        assert calls['numeric']==1
        from household.state_archive_catalog import capture
        catalog=capture(case[1].store);rows={r['path']:r for r in catalog['objects']}
        parent='weather-blobs/'+value['input_retention']['blob_sha256']+'.json'
        thermal=case[5];paths={'weather-blobs/'+thermal['capsule']['blob_sha256']+'.json',
            *('weather-blobs/'+r['blob']['blob_sha256']+'.json' for r in thermal['sources'])}
        assert paths<=set(rows[parent]['required_paths'])
        assert set(rows['weather-blobs/'+thermal['capsule']['blob_sha256']+'.json']['required_paths'])==paths-{'weather-blobs/'+thermal['capsule']['blob_sha256']+'.json'}
        handoff='weather-blobs/'+value['thermal']['handoff']['blob_sha256']+'.json'
        result_parent='weather-blobs/'+state['forecast']['selection_id']+'.json'
        assert handoff in rows[result_parent]['required_paths']
        assert rows[handoff]['required_paths']==['weather-blobs/'+thermal['capsule']['blob_sha256']+'.json']
        assert calls['numeric']==1


def test_resealed_prediction_requires_original_handoff_and_independent_replay(case):
    session,q,frozen,value,physical=prepared(case)
    changed=deepcopy(value);thermal=changed['thermal'];capture=thermal['capture']
    capture['output']['trajectory'][0]['air_f']+=1
    from native_thermal_forecast import digest
    capture['capture_sha256']=digest(capture,'capture_sha256')
    thermal.pop('thermal_id');thermal['thermal_id']=identity(thermal)
    changed.pop('preparation_id');changed['preparation_id']=identity(changed)
    with pytest.raises(ValueError,match='original thermal result handoff'):
        validate_original(changed,frozen,thermal_inputs=case[4],store=case[1].store)
    # Historical v1 records still distinguish structural acceptance from an
    # explicit independent numerical audit; no fabricated handoff is granted.
    from household.thermal_inputs import thermal_before_handoff
    bare=thermal_before_handoff(thermal)
    validate_thermal_preparation(bare,case[4])
    with pytest.raises(ValueError,match='thermal numerical replay differs'):
        replay_thermal_preparation(bare,case[4],model=case[0][0])


def test_source_change_after_preparation_cannot_reuse_owned_result(case):
    session,q,frozen,value,physical=prepared(case)
    from pathlib import Path
    path=Path(case[4].source_buffers[0][0]);path.write_bytes(path.read_bytes()+b' ')
    with pytest.raises(ValueError):session.prepare(q)


def test_owner_rejects_caller_boolean_and_another_opportunity(case):
    owner=ThermalForecastOwner(case[0][0],clock_now=lambda:ISSUE)
    with pytest.raises(ValueError):owner.prepare(case[4],qualified=True,common={})
    with pytest.raises((ValueError,TypeError)):ThermalForecastOwner(case[0][0].candidate,clock_now=lambda:ISSUE)


def restore_session(case,checkpoint):
    c=case[1];fresh=ForecastIntakePreparation(publication_owner=ForecastOpportunity(clock=c.args['clock_now'],guard=lambda:None),clock_now=c.args['clock_now'])
    fresh._restore_capture(c.item,checkpoint,selected=c.document['producer'],producer_revision=c.args['producer_revision'],store=c.store,
        profile_path=None,profile_sha256=None,weather_config=None,guard=fresh.publication_owner.verify)
    body=fresh._capture[0].to_dict()
    qualified=_qualified_intake(fresh._capture[0],fresh._capture[1],store=c.store,snapshot=HouseholdSnapshot(canonical(body['input_snapshot'])),
        runtime=c.document['sources']['power_receipt']['runtime_manifest'],original_replay=None,source_check=lambda:None,
        full_check=lambda:None,now=c.now[0].isoformat())
    return fresh,qualified


class Interrupted(BaseException):pass


def test_fresh_owner_restores_completed_checkpoint_without_inference(case,monkeypatch):
    import household.state_publication as publication
    from household.forecast_opportunity import read_for_input
    with numeric_calls() as calls:
        session,q,frozen,value,physical=prepared(case,checkpoint=True)
        replace=publication.os.replace
        def stop(source,target):
            if target.name=='current.json':raise Interrupted('completed originals before pointer swap')
            return replace(source,target)
        monkeypatch.setattr(publication.os,'replace',stop)
        with pytest.raises(Interrupted):session.publish(physical_state=physical,store=case[1].store,maximum_store_bytes=16*1024**2)
        checkpoint=read_for_input(case[1].store,case[1].document)
        assert checkpoint[1]['phase']=='prepared' and read_current(case[1].store)==physical
        originals={p:p.read_bytes() for p in (case[1].store/'weather-blobs').iterdir()}
        monkeypatch.setattr(publication.os,'replace',replace);case[1].now[0]+=timedelta(seconds=2)
        fresh,qualified=restore_session(case,checkpoint)
        assert fresh.recovered_preparation and fresh.prepare(qualified)==value
        state=fresh.publish(physical_state=physical,store=case[1].store,maximum_store_bytes=16*1024**2)
        assert read_original(case[1].store,state['forecast'])==value and calls['numeric']==1
        assert all(p.read_bytes()==raw for p,raw in originals.items())


def test_numerical_failure_sticks_and_only_withholds_thermal(case,monkeypatch):
    import native_thermal_forecast as native
    # A synthetic model arithmetic fault; all original model constructors and
    # source checks remain active. Separate positive tests execute the real kernel.
    calls=[]
    def failed(*args,**kwargs):calls.append(1);raise ArithmeticError('synthetic numerical fault')
    monkeypatch.setattr(native,'build_serving_capture',failed)
    session,q,frozen,value,physical=prepared(case)
    assert value['thermal'] is None and value['thermal_status']==dict(attempted=True,available=False,reason='selected_thermal_numerical_preparation_unavailable')
    assert value['energy'] is not None and value['weather_status']['available'] is False
    failure=session.thermal_failure
    assert failure['phase']=='thermal_preparation' and failure['code']=='unclassified'
    assert failure['frames'][-1]['function']=='failed'
    assert 'synthetic numerical fault' not in str(failure)
    assert 'thermal_failure' not in value
    assert session.prepare(q)==value and calls==[1]
    validate_original(value,frozen,store=case[1].store)


def test_original_authority_failure_cannot_become_a_local_numerical_result(case,monkeypatch):
    import native_thermal_forecast as native
    from pathlib import Path
    def failed(*args,**kwargs):
        path=Path(case[4].source_buffers[0][0]);path.write_bytes(path.read_bytes()+b' ')
        raise ArithmeticError('source changed during numeric execution')
    monkeypatch.setattr(native,'build_serving_capture',failed)
    with pytest.raises(ValueError,match='query'):prepared(case)


def test_conditioned_original_executes_and_replays(case,monkeypatch):
    from test_household_thermal_inputs import freeze
    import test_thermal_weather_conditioning as fixture
    from thermal_weather_source import collect_context
    from household.weather_originals import retain_thermal_inputs
    c=case[0];monkeypatch.setattr(fixture,'ISSUE',ISSUE)
    args,_=fixture.bound_fixture(c[3]/'conditioned',monkeypatch,forecast=c[1]['forecast'],geometry=c[2],
        sensor_epoch=c[0].candidate['fit']['sensor_epochs']['outdoor'])
    conditioning=collect_context(**args);thermal=freeze(c,**(case[6]|dict(weather_conditioning=conditioning)))
    reference=retain_thermal_inputs(thermal,store=case[1].store,clock_now=lambda:ISSUE,guard=lambda:None)
    modified=(*case[:4],thermal,reference,case[6])
    session,q,frozen,value,physical=prepared(modified)
    assert value['thermal']['capture']['weather_conditioning']==conditioning
    assert replay_thermal_preparation(value['thermal'],thermal,model=c[0])
    from household.state_archive_catalog import capture
    catalog=capture(case[1].store)
    row=next(r for r in catalog['objects'] if r['path']=='weather-blobs/'+reference['capsule']['blob_sha256']+'.json')
    actual={(ref['kind'],ref['id']) for ref in row['external_references']}
    assert ('thermal_conditioning_original',conditioning['admission_ref']['sha256']) in actual
    assert {('thermal_conditioning_runtime',pin) for pin in conditioning['admission']['runtime_manifest'].values()}<=actual


def test_segmented_original_executes_and_replays(case,monkeypatch):
    from test_household_thermal_inputs import freeze
    from test_native_temperature_segmented_integration import retained_inputs
    from household.weather_originals import retain_thermal_inputs
    c=case[0];retained_inputs(c[3]/'segmented',c[1],monkeypatch)
    thermal=freeze(c,**(case[6]|dict(source_profile='segmented-v1')))
    reference=retain_thermal_inputs(thermal,store=case[1].store,clock_now=lambda:ISSUE,guard=lambda:None)
    modified=(*case[:4],thermal,reference,case[6])
    session,q,frozen,value,physical=prepared(modified)
    assert value['thermal'] is not None
    assert value['thermal']['capture']['schema']=='earthship-provisional-thermal-origin/v4'
    assert replay_thermal_preparation(value['thermal'],thermal,model=c[0])


def test_segmented_common_owner_propagates_original_source_deadline(case,monkeypatch):
    """Dense original queries must use the factory's bounded guard cadence."""
    import native_thermal_forecast as native
    from test_household_thermal_inputs import freeze
    from test_native_temperature_segmented_integration import retained_inputs
    from household.weather_originals import retain_thermal_inputs
    c=case[0];retained_inputs(c[3]/'budgeted-segments',c[1],monkeypatch)
    thermal=freeze(c,**(case[6]|dict(source_profile='segmented-v1')))
    reference=retain_thermal_inputs(thermal,store=case[1].store,clock_now=lambda:ISSUE,guard=lambda:None)
    original=native.build_serving_capture;budgets=[]
    source_end=datetime.fromisoformat(case[1].document['sources']['captured_at'])+timedelta(seconds=85)
    def observe(*args,**kwargs):
        remaining=kwargs['check_budget']()
        assert type(remaining) in (int,float), 'common thermal adapter lost original numeric source budget'
        assert 0<remaining<=(source_end-case[1].now[0]).total_seconds()
        before=case[1].now[0];case[1].now[0]+=timedelta(seconds=1)
        assert kwargs['check_budget']()<=remaining-1
        case[1].now[0]=before
        budgets.append(remaining)
        return original(*args,**kwargs)
    monkeypatch.setattr(native,'build_serving_capture',observe)
    modified=(*case[:4],thermal,reference,case[6])
    session,q,frozen,value,physical=prepared(modified)
    assert value['thermal'] is not None and len(budgets)==1
    monkeypatch.setattr(native,'build_serving_capture',original)
    assert replay_thermal_preparation(value['thermal'],thermal,model=c[0])


def test_common_thermal_budget_cannot_renew_expired_source(case,monkeypatch):
    import native_thermal_forecast as native
    source_end=datetime.fromisoformat(case[1].document['sources']['captured_at'])+timedelta(seconds=85)
    def expire(*args,**kwargs):
        case[1].now[0]=source_end
        with pytest.raises(ValueError,match='original common thermal source opportunity expired'):
            kwargs['check_budget']()
        raise ArithmeticError('synthetic builder cannot continue after expired budget')
    monkeypatch.setattr(native,'build_serving_capture',expire)
    session,q,frozen,value,physical=prepared(case)
    assert value['thermal'] is None


def test_unknown_started_thermal_checkpoint_refuses_recomputation(case):
    from household.forecast_opportunity import read_for_input
    with numeric_calls(interrupt=True) as calls:
        with pytest.raises(Interrupted):prepared(case,checkpoint=True)
        assert calls['numeric']==1
    checkpoint=read_for_input(case[1].store,case[1].document)
    assert checkpoint[1]['phase']=='preparing'
    before=(case[1].store/'current.json').read_bytes();case[1].now[0]+=timedelta(seconds=2)
    with numeric_calls() as calls:
        fresh,qualified=restore_session(case,checkpoint)
        with pytest.raises(ValueError,match='execution outcome unknown'):fresh.prepare(qualified)
        assert calls['numeric']==0
    assert (case[1].store/'current.json').read_bytes()==before
    assert read_for_input(case[1].store,case[1].document)[0]==checkpoint[0]


def test_completed_result_requires_original_thermal_adapter_runtime(case):
    session,q,frozen,value,physical=prepared(case)
    from household.thermal_inputs import ThermalForecastOwner
    owner=ThermalForecastOwner(case[0][0],clock_now=lambda:ISSUE)
    owner._runtime={**owner._runtime,'openhab/scripts/household/thermal_inputs.py':'f'*64}
    with pytest.raises(ValueError,match='completed thermal execution runtime'):
        owner.verify_result(value['thermal'],case[4],guard=lambda:None)


def test_consumer_reports_real_thermal_only_execution(case,monkeypatch):
    import household.source_handoff_worker as worker
    c=case[1];frozen=bind(case);reference=retain(case,frozen)
    # Native/source deployment admission is synthetic here, matching the legacy
    # consumer fixtures. The temperature decoder and thermal kernel stay real.
    monkeypatch.setattr(worker,'verified_runtime',lambda *a,**kw:c.document['sources']['power_receipt']['runtime_manifest'])
    monkeypatch.setattr(worker,'verify_runtime_files',lambda *a,**kw:None)
    from test_household_source_runtime_custody import synthetic_decoder_boundary
    synthetic_decoder_boundary(monkeypatch,worker)
    common=ForecastOpportunity(clock=c.args['clock_now'],guard=lambda:None)
    session=ForecastIntakePreparation(publication_owner=common,clock_now=c.args['clock_now'])
    session.adopt((frozen,reference,None),weather_owner=None,component_owner=None)
    with numeric_calls() as calls:
        result=worker.consume(store=c.source,selected=c.document['producer'],shared_state_store=c.store,
            producer_revision=c.args['producer_revision'],maximum_store_bytes=16*1024**2,history_store=None,
            project_openhab=False,clock_now=c.args['clock_now'],guard=common.verify,
            capture_inputs=lambda item:(frozen,reference,None),preparation=session,publish_forecast=True)
        assert result['independent_forecast_preparation']['status']=='published'
        assert result['models_executed'] is True and calls['numeric']==1


@pytest.mark.parametrize('failure',[None,'weather','thermal'])
def test_coupled_weather_and_thermal_keep_supported_domains(originals,tmp_path,monkeypatch,request,failure):
    from test_household_thermal_intake import weather_thermal_case
    model,thermal,c,frozen,reference,weather,weather_owner=weather_thermal_case(originals,tmp_path,monkeypatch,request)
    common=ForecastOpportunity(clock=c.args['clock_now'],guard=lambda:None)
    session=ForecastIntakePreparation(publication_owner=common,clock_now=c.args['clock_now'])
    session.adopt((frozen,reference,weather),weather_owner=weather_owner,component_owner=None)
    def failed(*args,**kwargs):raise ArithmeticError('synthetic specialist failure')
    if failure=='weather':monkeypatch.setattr(weather_owner,'prepare_inputs',failed)
    if failure=='thermal':
        monkeypatch.setattr('native_thermal_forecast.build_serving_capture',failed)
        monkeypatch.setattr('household.common_thermal_weather.build_capture',failed)
    body=frozen.to_dict();q=_qualified_intake(frozen,reference,store=c.store,snapshot=HouseholdSnapshot(canonical(body['input_snapshot'])),
        runtime=c.document['sources']['power_receipt']['runtime_manifest'],original_replay=None,source_check=lambda:None,full_check=lambda:None,now=c.now[0].isoformat())
    physical=assemble_household_state(snapshot=body['input_snapshot'],forecast=None,advisories=None,history={},
        applicability={},previous_state=None,now=c.now[0].isoformat())
    publish_household_state(physical,store=c.store,expected_current_id=None,guard=lambda:None)
    value=session.prepare(q)
    assert value['weather_status']['available']==(failure!='weather')
    assert value['thermal_status']['available']==(failure!='thermal')
    assert (session.thermal_failure is not None)==(failure=='thermal')
    state=session.publish(physical_state=physical,store=c.store,maximum_store_bytes=16*1024**2)
    assert read_original(c.store,state['forecast'])==value
    assert state['forecast']['component_status']['thermal']['available']==(failure!='thermal')
    assert state['forecast']['component_status']['weather_detail']['available']==(failure!='weather')
