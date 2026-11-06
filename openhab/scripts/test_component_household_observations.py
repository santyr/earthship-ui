"""Explicit existing-worker route; real disposable acquisition and publication."""
from contextlib import nullcontext
from datetime import datetime,timezone
from hashlib import sha256
import json
import pytest
from test_component_household_worker import cycle
from test_household_cycle_sources import collector_fixture,config
from household.state_publication import read_current


@pytest.fixture
def observation_case(cycle,tmp_path,monkeypatch):
    worker,args,_=cycle
    import household.observation_update_storage as storage
    import household.weather_originals as custody
    # Synthetic forecast fixtures can import this alias while their timestamp
    # shim is active. This fixture requires actual current filesystem custody.
    monkeypatch.setattr(storage,'_input_blob_signature',custody._input_blob_signature)
    acquisition=tmp_path/'acquisition';acquisition.mkdir(mode=0o700)
    collector,raw,calls,connections,_=collector_fixture(acquisition,monkeypatch)
    selected=worker.effective_selection();stage=__import__('pathlib').Path(selected['stage']);stage.mkdir(mode=0o700)
    (stage/'cycle.json').write_text(json.dumps(config(stage)));(stage/'cycle.json').chmod(0o600)
    deployment=json.dumps({'cycle_sha256':sha256((stage/'cycle.json').read_bytes()).hexdigest()}).encode()
    (stage/'deployment.json').write_bytes(deployment);(stage/'deployment.json').chmod(0o600)
    selected['deployment_sha256']=sha256(deployment).hexdigest()
    (stage/'forecast.json').write_bytes(b'{}');(stage/'forecast.json').chmod(0o600)
    import household_cycle_sources,native_thermal_live
    monkeypatch.setattr(household_cycle_sources,'CycleSourceCollector',lambda **kw:collector)
    monkeypatch.setattr(native_thermal_live,'load_settings',lambda path:dict(token_file=acquisition/'token',openhab_base=collector.base))
    import household.native_selection_reader as selection
    monkeypatch.setattr(selection,'NativeSelectionReader',lambda **kw:nullcontext(lambda:dict(selected)))
    def forbidden(*a,**kw):pytest.fail('observation mode entered forecast/model intake')
    import household.source_handoff_worker as forecast
    import household.forecast_opportunity as opportunity
    monkeypatch.setattr(worker,'read_current_originals',forbidden)
    monkeypatch.setattr(forecast,'consume',forbidden)
    monkeypatch.setattr(opportunity,'read_capture_ready',forbidden)
    monkeypatch.setattr(opportunity,'acknowledge_capture_ready',forbidden)
    args.update(publish=True,shared_state_store=tmp_path/'shared',shared_state_revision='c'*40,
        shared_history_store=tmp_path/'history',shared_observations=True,
        clock=lambda:datetime.now(timezone.utc))
    # Native query/source configuration is fixture-bound; publication uses the
    # actual current filesystem clock, so original old fields remain expired.
    return worker,args,collector,calls,connections,selected


def test_existing_worker_acquires_retains_and_publishes_without_forecast_dispatch(observation_case):
    worker,args,collector,calls,connections,_=observation_case
    root=args['shared_state_store'];root.mkdir(mode=0o700)
    ready=root/'forecast-capture-ready.json';ready.write_bytes(b'{"unchanged":"forecast signal fixture"}');ready.chmod(0o600)
    args['source_handoff_store']=root.parent/'unused-handoff'
    result=worker.run(**args);state=read_current(root)
    assert result['status']=='observation_published' and result['production_states_written']
    assert result['models_executed'] is result['forecast_reissued'] is result['automatic_actuation'] is False
    assert result['shared_execution_health']['status']=='observed'
    assert state['forecast'] is state['advisories'] is None
    assert state['snapshot']['snapshot_id']==result['snapshot_id']
    assert result['observation_capture']['original_snapshot_id']==state['snapshot']['operating_context']['original_snapshot_id']
    assert result['shared_state']['publication_retention_status']=='CONFIRMED'
    assert len(calls)==12 and connections and all(c.closed for c in connections)
    assert ready.read_bytes()==b'{"unchanged":"forecast signal fixture"}'
    assert not args['view'].exists() and not args['source_handoff_store'].exists()
    assert all(f['value'] is None for f in state['snapshot']['fields'].values())


def test_observation_acquisition_holds_state_owner_exclusion(observation_case):
    import fcntl,os
    worker,args,collector,_,_,_=observation_case;real=collector.collect_observations;seen=[]
    def collect(**kwargs):
        fd=os.open(args['state']/worker.STATE_OWNER_LOCK,os.O_RDWR)
        try:
            with pytest.raises(BlockingIOError):fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            seen.append(True)
        finally:os.close(fd)
        return real(**kwargs)
    collector.collect_observations=collect
    assert worker.run(**args)['status']=='observation_published' and seen==[True]


def test_observation_can_run_while_forecast_job_exclusion_is_held(observation_case):
    from weather_learning.worker import collector_lock
    worker,args,_,_,_,_=observation_case
    with collector_lock(args['state']/'worker.lock'):
        assert worker.run(**args)['status']=='observation_published'


def test_busy_state_owner_refuses_observation_before_acquisition(observation_case):
    from weather_learning.worker import collector_lock
    worker,args,_,calls,connections,_=observation_case
    before=(len(calls),len(connections))
    with collector_lock(args['state']/worker.STATE_OWNER_LOCK):
        with pytest.raises(BlockingIOError):worker.run(**args)
    assert (len(calls),len(connections))==before


def test_native_selection_change_after_acquisition_refuses_publication(observation_case,monkeypatch):
    import household.native_selection_reader as selection
    worker,args,collector,calls,_,selected=observation_case
    def current():
        return {**selected,'deployment_sha256':'e'*64} if len(calls)>=12 else selected
    monkeypatch.setattr(selection,'NativeSelectionReader',lambda **kw:nullcontext(current))
    with pytest.raises(ValueError,match='selected observation owner changed'):worker.run(**args)
    assert read_current(args['shared_state_store']) is None


def test_cycle_source_change_after_collection_refuses_publication(observation_case):
    worker,args,collector,_,_,selected=observation_case;real=collector.collect_observations
    def collect(**kwargs):
        result=real(**kwargs)
        (__import__('pathlib').Path(selected['stage'])/'cycle.json').write_bytes(b'{}')
        return result
    collector.collect_observations=collect
    with pytest.raises(ValueError,match='source configuration changed'):worker.run(**args)
    assert read_current(args['shared_state_store']) is None


def test_cycle_changed_after_outer_stage_verification_refuses_before_acquisition(observation_case):
    worker,args,_,calls,_,selected=observation_case
    path=__import__('pathlib').Path(selected['stage'])/'cycle.json'
    value=json.loads(path.read_bytes());value['parameters_sha256']='b'*64
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError,match='cycle differs from deployment'):worker.run(**args)
    assert calls==[] and read_current(args['shared_state_store']) is None


def test_resource_refusal_during_collection_refuses_publication(observation_case):
    worker,args,collector,calls,_,_=observation_case
    def guard():
        if calls:raise TimeoutError('existing resource opportunity elapsed')
    with pytest.raises(TimeoutError):worker.run(**{**args,'guard':guard})
    assert read_current(args['shared_state_store']) is None


@pytest.mark.parametrize('physical_changed',[False,True])
def test_predecessor_change_during_acquisition_keeps_winning_root(observation_case,physical_changed):
    from household.codec import identity
    from household.observation_originals import read_snapshot_original
    from household.observation_predecessor import read as read_predecessor
    from test_household_observation_publication import fixture
    from household.state_publication import assemble_household_state,publish_household_state
    worker,args,collector,_,_,_=observation_case
    root=args['shared_state_store'];previous,_,_,_=fixture(root)
    real=collector.collect_observations;winner=[]
    def collect(**kwargs):
        result=real(**kwargs)
        at=args['clock']().isoformat();snapshot=dict(previous['snapshot'])
        if physical_changed:
            snapshot.update(as_of=at,known_at=at)
            snapshot['snapshot_id']=identity({k:v for k,v in snapshot.items() if k!='snapshot_id'})
        state=assemble_household_state(snapshot=snapshot,forecast=None,advisories=None,
            history={},applicability={},previous_state=previous,now=at)
        publish_household_state(state,store=root,expected_current_id=previous['state_id'],guard=lambda:None)
        winner.append(state);return result
    collector.collect_observations=collect
    if physical_changed:
        with pytest.raises(ValueError,match='physical snapshot changed'):worker.run(**args)
        assert read_current(root)==winner[0] and not args['shared_history_store'].exists()
    else:
        result=worker.run(**args);current=read_current(root)
        assert result['status']=='observation_published' and result['production_states_written']
        assert result['models_executed'] is result['forecast_reissued'] is result['automatic_actuation'] is False
        assert current['previous_state_id']==winner[0]['state_id']
        assert current['generation_sequence']==winner[0]['generation_sequence']+1
        assert current['forecast']==winner[0]['forecast']
        marker,update=read_snapshot_original(root,current['snapshot']['snapshot_id'])
        assert current['snapshot']==update.to_dict()['snapshot']
        context=read_predecessor(root,marker['predecessor_context'])
        assert context.to_dict()['original_state']==previous


def test_original_decoder_change_refuses_observation_publication(observation_case):
    worker,args,collector,calls,_,_=observation_case;real=collector.runtime_reader
    collector.runtime_reader=lambda:{'changed.py':'e'*64} if len(calls)>=12 else real()
    with pytest.raises(ValueError,match='source execution or registry changed'):worker.run(**args)
    assert read_current(args['shared_state_store']) is None


def test_original_ten_second_acquisition_deadline_is_not_renewed(observation_case,monkeypatch):
    from types import SimpleNamespace
    import household.observation_capture as capture
    worker,args,collector,_,_,_=observation_case;real=collector.collect_observations;elapsed=[0.]
    monkeypatch.setattr(capture,'time',SimpleNamespace(monotonic=lambda:elapsed[0]))
    def collect(**kwargs):
        result=real(**kwargs);elapsed[0]=10.;return result
    collector.collect_observations=collect
    with pytest.raises(ValueError,match='acquisition deadline elapsed'):worker.run(**args)
    assert read_current(args['shared_state_store']) is None


def test_projection_delivery_remains_inside_native_selection_guard(observation_case,monkeypatch):
    worker,args,collector,_,_,selected=observation_case
    import household.state_projection_transport as transport
    import household.native_selection_reader as selection
    changed=[]
    def current():return {**selected,'deployment_sha256':'e'*64} if changed else selected
    monkeypatch.setattr(selection,'NativeSelectionReader',lambda **kw:nullcontext(current))
    def deliver(store,*,guard,clock_now):
        changed.append(True);guard()
        pytest.fail('projection transport ignored the changed selection')
    monkeypatch.setattr(transport,'publish_committed_projection',deliver)
    result=worker.run(**args,shared_openhab_projection=True)
    assert result['shared_state']['openhab_projection']['status']=='FAILED_AFTER_STATE_PUBLICATION'
    assert read_current(args['shared_state_store'])['state_id']==result['state_id']


@pytest.mark.parametrize('flag',[1,None,'yes'])
def test_observation_mode_requires_explicit_boolean(cycle,flag):
    worker,args,_=cycle
    with pytest.raises(ValueError,match='observation mode'):worker.run(**args,shared_observations=flag)


def test_observation_mode_requires_published_common_owner(cycle):
    worker,args,_=cycle
    with pytest.raises(ValueError,match='observation mode'):worker.run(**args,shared_observations=True)


@pytest.mark.parametrize('extra',[dict(shared_independent_capture=True,source_handoff_store='/tmp/unused'),
    dict(shared_extended_pv=True),dict(shared_common_capture=True,shared_independent_capture=True,source_handoff_store='/tmp/unused')])
def test_observation_mode_refuses_mixed_forecast_invocations(cycle,tmp_path,extra):
    worker,args,_=cycle
    with pytest.raises(ValueError):worker.run(**args,publish=True,shared_state_store=tmp_path/'shared',
        shared_state_revision='c'*40,shared_observations=True,**extra)
