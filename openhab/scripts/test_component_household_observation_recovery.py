"""Original request recovery through the same worker, never a new acquisition."""
from datetime import datetime,timezone,timedelta
from pathlib import Path
import os
import pytest
from test_component_household_worker import cycle
from test_component_household_observations import observation_case
from household.state_publication import read_current


class Interrupted(BaseException):pass


def pending(case,monkeypatch):
    worker,args,collector,calls,connections,_=case
    import household.observation_request as requests
    import household.observation_worker as consumer
    real=requests.retain_request;captured=[];consume=consumer.consume
    def retain(**kwargs):
        result=real(**kwargs);captured.append(result);return result
    def stop(**kwargs):raise Interrupted('original request retained before consumption')
    monkeypatch.setattr(requests,'retain_request',retain);monkeypatch.setattr(consumer,'consume',stop)
    with pytest.raises(Interrupted):worker.run(**args)
    monkeypatch.setattr(consumer,'consume',consume)
    assert len(captured)==1
    return captured[0]


def forbid_acquisition(collector):
    def forbidden(*a,**kw):pytest.fail('exact request recovery reacquired physical inputs')
    collector.collect_observations=forbidden
    collector.owner_reader=forbidden


def test_exact_pending_request_resumes_without_source_queries(observation_case,monkeypatch):
    from household.observation_request import read_request
    worker,args,collector,calls,connections,_=observation_case
    pin,request=pending(observation_case,monkeypatch);before=(len(calls),len(connections))
    _,update=read_request(args['shared_state_store'],pin,guard=lambda:None)
    forbid_acquisition(collector)
    result=worker.run(**args,shared_observation_request=pin)
    assert result['status']=='observation_published' and result['production_states_written']
    assert result['models_executed'] is result['forecast_reissued'] is False
    assert read_current(args['shared_state_store'])['snapshot']==update.to_dict()['snapshot']
    assert (len(calls),len(connections))==before
    assert result['observation_request']['request_id']==request['request_id']


def test_unpublished_request_deadline_is_not_extended_by_restart(observation_case,monkeypatch):
    worker,args,collector,calls,connections,_=observation_case
    pin,request=pending(observation_case,monkeypatch);before=(len(calls),len(connections))
    forbid_acquisition(collector)
    args['clock']=lambda:datetime.fromisoformat(request['expires_at'])
    with pytest.raises(ValueError,match='opportunity elapsed or future'):worker.run(**args,shared_observation_request=pin)
    assert read_current(args['shared_state_store']) is None
    assert (len(calls),len(connections))==before


@pytest.mark.parametrize('continued',[False,True])
def test_expired_committed_request_returns_truth_without_interpretation(observation_case,monkeypatch,continued):
    from household.observation_request import read_request
    from household.state_publication import assemble_household_state,publish_household_state
    import household.action_history as history
    import household.advisories as advice
    worker,args,collector,calls,connections,_=observation_case
    initial=worker.run(**args);pin=initial['observation_capture']['request_sha256']
    request,_=read_request(args['shared_state_store'],pin,guard=lambda:None)
    previous=read_current(args['shared_state_store'])
    if continued:
        state=assemble_household_state(snapshot=previous['snapshot'],forecast=None,advisories=None,
            history=previous['history'],applicability={},previous_state=previous,now=args['clock']().isoformat(),producer_revision='d'*40)
        publish_household_state(state,store=args['shared_state_store'],expected_current_id=previous['state_id'],guard=lambda:None)
        previous=state
    before=(len(calls),len(connections));forbid_acquisition(collector)
    def forbidden(*a,**kw):pytest.fail('committed request reran history/advice')
    monkeypatch.setattr(history,'record_snapshot_facts',forbidden);monkeypatch.setattr(advice,'coordinate_advice',forbidden)
    args['clock']=lambda:datetime.fromisoformat(request['expires_at'])+timedelta(seconds=1)
    result=worker.run(**args,shared_observation_request=pin)
    assert result['status']=='observation_already_published' and not result['production_states_written']
    assert read_current(args['shared_state_store'])==previous
    assert (len(calls),len(connections))==before


def test_new_current_source_binding_cannot_replace_original_request_binding(observation_case,monkeypatch):
    import household_cycle_sources as sources
    worker,args,collector,calls,connections,_=observation_case
    pin,_=pending(observation_case,monkeypatch)
    token=collector.paths['token'];token.write_text('changed-test-only-origin-marker')
    # Reconstruct a genuine current collector so its own checks succeed. The
    # request's original private-file/configuration fingerprint must still fail.
    fresh=type(collector)(token_file=token,openhab_base=collector.base,code_revision='c'*40,
        clock=collector.clock,owner_reader=collector.owner_reader,rule_reader=collector.rule_reader,policy_reader=collector.policy_reader)
    forbid_acquisition(fresh);monkeypatch.setattr(sources,'CycleSourceCollector',lambda **kw:fresh)
    with pytest.raises(ValueError,match='original observation source binding differs'):
        worker.run(**args,shared_observation_request=pin)
    assert read_current(args['shared_state_store']) is None


@pytest.mark.parametrize('change',['producer','selection'])
def test_request_cannot_cross_selected_producer_or_deployment(observation_case,monkeypatch,change):
    worker,args,collector,_,_,selected=observation_case;pin,_=pending(observation_case,monkeypatch)
    forbid_acquisition(collector)
    if change=='producer':args['shared_state_revision']='d'*40
    else:selected['deployment_sha256']='e'*64
    with pytest.raises(ValueError,match='request selected owner differs'):worker.run(**args,shared_observation_request=pin)
    assert read_current(args['shared_state_store']) is None


@pytest.mark.parametrize('after_pointer',[False,True])
def test_actual_process_exit_recovers_exact_request_and_history(observation_case,monkeypatch,after_pointer):
    import household.observation_request as requests
    import household.state_publication as publication
    import household.observation_update_storage as storage
    import household.weather_originals as custody
    from local_measurement_test_support import NOW
    worker,args,collector,_,_,_=observation_case
    # Established synthetic native/file-clock boundary for this software case;
    # retain real identities/sizes while admitting historical fixture timestamps.
    signature=custody._input_blob_signature
    def admitted(path):return [*signature(path)[:3],0,0]
    monkeypatch.setattr(custody,'_input_blob_signature',admitted)
    monkeypatch.setattr(storage,'_input_blob_signature',admitted)
    args['clock']=lambda:NOW
    read_fd,write_fd=os.pipe();child=os.fork()
    if child==0:
        os.close(read_fd)
        try:
            real=requests.retain_request
            def retain(**kwargs):
                result=real(**kwargs);os.write(write_fd,result[0].encode());return result
            requests.retain_request=retain
            if after_pointer:
                real_replace=publication.os.replace
                def replace(src,dst):
                    result=real_replace(src,dst)
                    if Path(dst).name=='current.json':os._exit(74)
                    return result
                publication.os.replace=replace
            else:
                real_write=publication._write
                def write(path,raw):
                    result=real_write(path,raw)
                    if path.name.startswith('.state-'):os._exit(73)
                    return result
                publication._write=write
            worker.run(**args)
            os._exit(1)
        except BaseException:os._exit(2)
    os.close(write_fd)
    try:pin=os.read(read_fd,64).decode()
    finally:os.close(read_fd)
    _,status=os.waitpid(child,0)
    assert os.waitstatus_to_exitcode(status)==(74 if after_pointer else 73) and len(pin)==64
    from test_household_observation_request import files
    before=files(args['shared_history_store']);assert before
    forbid_acquisition(collector)
    result=worker.run(**args,shared_observation_request=pin)
    assert result['status']==('observation_already_published' if after_pointer else 'observation_published')
    assert result['shared_state']['publication_retention_status']=='CONFIRMED'
    assert files(args['shared_history_store'])==before


@pytest.mark.parametrize('pin',[True,'invalid','a'*63])
def test_request_identity_is_explicit_and_bounded(cycle,tmp_path,pin):
    worker,args,_=cycle
    with pytest.raises(ValueError,match='explicit observation request'):
        worker.run(**args,publish=True,shared_state_store=tmp_path/'shared',shared_state_revision='c'*40,
            shared_observations=True,shared_observation_request=pin)


def test_request_cannot_select_recovery_without_observation_mode(cycle,tmp_path):
    worker,args,_=cycle
    with pytest.raises(ValueError,match='explicit observation request'):
        worker.run(**args,publish=True,shared_state_store=tmp_path/'shared',shared_state_revision='c'*40,
            shared_observation_request='a'*64)
