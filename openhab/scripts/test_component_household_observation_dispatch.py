"""Capture/dispatch/resume uses real private files and the existing worker."""
import os,fcntl
import pytest
from test_component_household_worker import cycle
from test_component_household_observations import observation_case
from household.observation_ready import READY,REQUEST,read_pointer
from household.observation_dispatch import dispatch,FLAG
from household.state_publication import read_current


def test_capture_releases_owner_before_ready_and_does_not_publish(observation_case,monkeypatch):
    worker,args,_,_,_,_=observation_case
    import household.observation_ready as readiness
    import household.observation_worker as consumer
    real=readiness.mark_ready;checked=[]
    def mark(**kwargs):
        fd=os.open(args['state']/worker.STATE_OWNER_LOCK,os.O_RDWR)
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);checked.append(True)
        finally:os.close(fd)
        return real(**kwargs)
    monkeypatch.setattr(readiness,'mark_ready',mark)
    monkeypatch.setattr(consumer,'consume',lambda **kw:pytest.fail('capture-only invocation published facts'))
    result=worker.run(**args,shared_observation_capture=True)
    assert result['status']=='observation_inputs_captured' and result['production_states_written'] is False
    assert result['observation_dispatch']['status']=='ready' and checked==[True]
    assert read_current(args['shared_state_store']) is None and not args['shared_history_store'].exists()
    assert read_pointer(args['shared_state_store'],READY)['request_sha256']==result['observation_capture']['request_sha256']


def test_capture_claim_admitted_worker_and_acknowledgement(observation_case):
    worker,args,collector,calls,connections,_=observation_case
    captured=worker.run(**args,shared_observation_capture=True);pin=captured['observation_capture']['request_sha256']
    before=(len(calls),len(connections));outcomes=[]
    def forbidden(*a,**kw):pytest.fail('delivery reacquired physical inputs')
    collector.collect_observations=forbidden;collector.owner_reader=forbidden
    def launch(command):
        assert command[-2:]==['--shared-observation-request',pin]
        assert read_pointer(args['shared_state_store'],READY) is None
        assert read_pointer(args['shared_state_store'],REQUEST)['request_sha256']==pin
        outcomes.append(worker.run(**args,shared_observation_request=pin));return 0
    argv=[FLAG,'--publish','--shared-observations','--shared-state-store',str(args['shared_state_store'])]
    result=dispatch(argv,launch=launch,clock_now=args['clock'])
    assert result['exit_code']==0 and len(outcomes)==1
    assert outcomes[0]['status']=='observation_published' and outcomes[0]['observation_dispatch']['status']=='acknowledged'
    assert read_current(args['shared_state_store'])['state_id']==outcomes[0]['state_id']
    assert outcomes[0]['shared_state']['publication_retention_status']=='CONFIRMED'
    assert read_pointer(args['shared_state_store'],REQUEST) is None
    assert (len(calls),len(connections))==before
    assert dispatch(argv,launch=launch,clock_now=args['clock'])['status']=='awaiting_observation_dispatch'
    assert len(outcomes)==1


def test_readiness_failure_keeps_exact_capture_without_publication(observation_case,monkeypatch):
    worker,args,_,_,_,_=observation_case
    import household.observation_ready as readiness
    from household.observation_request import read_request
    def fail(**kwargs):raise OSError('metadata unavailable')
    monkeypatch.setattr(readiness,'mark_ready',fail)
    result=worker.run(**args,shared_observation_capture=True)
    assert result['status']=='observation_inputs_captured'
    assert result['observation_dispatch']['status']=='readiness_failed'
    assert read_current(args['shared_state_store']) is None
    assert read_request(args['shared_state_store'],result['observation_capture']['request_sha256'],guard=lambda:None)


def test_acknowledgement_failure_keeps_committed_truth_and_claim(observation_case,monkeypatch):
    worker,args,_,_,_,_=observation_case
    import household.observation_ready as readiness
    captured=worker.run(**args,shared_observation_capture=True)
    pin=captured['observation_capture']['request_sha256'];readiness.claim(store=args['shared_state_store'],guard=lambda:None)
    def fail(**kwargs):raise OSError('acknowledgement unavailable')
    monkeypatch.setattr(readiness,'acknowledge',fail)
    result=worker.run(**args,shared_observation_request=pin)
    assert result['status']=='observation_published' and result['production_states_written']
    assert result['observation_dispatch']['status']=='acknowledgement_failed'
    assert read_current(args['shared_state_store'])['state_id']==result['state_id']
    assert read_pointer(args['shared_state_store'],READY) is None
    assert read_pointer(args['shared_state_store'],REQUEST)['request_sha256']==pin


@pytest.mark.parametrize('flag',[1,None,True])
def test_capture_mode_requires_explicit_observation_owner(cycle,flag):
    worker,args,_=cycle
    with pytest.raises(ValueError,match='observation capture mode'):worker.run(**args,shared_observation_capture=flag)


def test_capture_mode_cannot_resume_an_existing_request(observation_case):
    worker,args,_,_,_,_=observation_case
    with pytest.raises(ValueError,match='observation capture mode'):
        worker.run(**args,shared_observation_capture=True,shared_observation_request='a'*64)
