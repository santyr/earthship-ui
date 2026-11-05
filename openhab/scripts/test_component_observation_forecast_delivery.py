"""Actual request reconstruction across a same-frame forecast publication."""
from datetime import timedelta
import pytest
from test_component_household_observations import observation_case
from test_component_household_worker import cycle
from household.state_publication import read_current,assemble_household_state,publish_household_state
from household.observation_request import read_request
from household.state_fields import clock


def pending(observation_case):
    worker,args,collector,calls,connections,_=observation_case
    assert worker.run(**args)['status']=='observation_published'
    original=read_current(args['shared_state_store'])
    captured=worker.run(**args,shared_observation_capture=True)
    pin=captured['observation_capture']['request_sha256']
    request,update=read_request(args['shared_state_store'],pin,guard=lambda:None)
    assert request['schema']=='earthship-observation-request/v2'
    return original,pin,request,update


def forecast_continuation(args,original):
    from test_household_state_openhab_views import forecast_state
    state=assemble_household_state(snapshot=original['snapshot'],forecast=forecast_state()['forecast'],
        advisories=None,history=original['history'],applicability={},previous_state=original,now=args['clock']().isoformat())
    publish_household_state(state,store=args['shared_state_store'],expected_current_id=original['state_id'],guard=lambda:None)
    return state


def test_request_reconstructs_original_context_after_forecast_without_source_queries(observation_case):
    worker,args,collector,calls,connections,_=observation_case
    original,pin,request,update=pending(observation_case)
    forecast=forecast_continuation(args,original)
    path=args['shared_state_store']/'weather-blobs'/(pin+'.json');raw=path.read_bytes()
    before=(len(calls),len(connections))
    def forbidden(*a,**kw):pytest.fail('request delivery acquired new physical inputs')
    collector.collect_observations=collector.owner_reader=forbidden
    result=worker.run(**args,shared_observation_request=pin);current=read_current(args['shared_state_store'])
    assert result['status']=='observation_published' and result['models_executed'] is result['forecast_reissued'] is False
    assert current['snapshot']==update.to_dict()['snapshot'] and current['forecast']==forecast['forecast']
    assert path.read_bytes()==raw and (len(calls),len(connections))==before
    request_after,update_after=read_request(args['shared_state_store'],pin,guard=lambda:None)
    assert request_after==request and update_after.content==update.content


def test_forecast_continuation_does_not_extend_original_request_deadline(observation_case):
    worker,args,_,_,_,_=observation_case
    original,pin,request,_=pending(observation_case);forecast_continuation(args,original)
    wire=(args['shared_state_store']/'current.json').read_bytes()
    args['clock']=lambda:clock(request['expires_at'])+timedelta(seconds=1)
    with pytest.raises(ValueError,match='original observation publication opportunity elapsed or future'):
        worker.run(**args,shared_observation_request=pin)
    assert (args['shared_state_store']/'current.json').read_bytes()==wire


def test_new_physical_capture_keeps_delayed_request_refused(observation_case):
    worker,args,_,_,_,_=observation_case
    _,pin,_,_=pending(observation_case)
    assert worker.run(**args)['status']=='observation_published'
    wire=(args['shared_state_store']/'current.json').read_bytes()
    with pytest.raises(ValueError,match='physical snapshot changed'):worker.run(**args,shared_observation_request=pin)
    assert (args['shared_state_store']/'current.json').read_bytes()==wire


def test_rebased_observation_marker_survives_next_forecast_continuation(observation_case):
    worker,args,_,_,_,_=observation_case
    original,pin,_,update=pending(observation_case);forecast_continuation(args,original)
    worker.run(**args,shared_observation_request=pin)
    root=args['shared_state_store'];marker=root/'observation-originals'/(update.snapshot().snapshot_id+'.json')
    raw=marker.read_bytes();current=read_current(root)
    continued=forecast_continuation(args,current)
    assert read_current(root)==continued and marker.read_bytes()==raw


def test_contextual_request_preserves_original_source_binding(observation_case,monkeypatch):
    import household_cycle_sources as sources
    worker,args,collector,_,_,_=observation_case
    original,pin,_,_=pending(observation_case);forecast_continuation(args,original)
    wire=(args['shared_state_store']/'current.json').read_bytes()
    token=collector.paths['token'];token.write_text('changed-test-only-origin-marker')
    fresh=type(collector)(token_file=token,openhab_base=collector.base,code_revision='c'*40,
        clock=collector.clock,owner_reader=collector.owner_reader,rule_reader=collector.rule_reader,policy_reader=collector.policy_reader)
    def forbidden(*a,**kw):pytest.fail('changed source request acquired new inputs')
    fresh.collect_observations=fresh.owner_reader=forbidden
    monkeypatch.setattr(sources,'CycleSourceCollector',lambda **kw:fresh)
    with pytest.raises(ValueError,match='original observation source binding differs'):
        worker.run(**args,shared_observation_request=pin)
    assert (args['shared_state_store']/'current.json').read_bytes()==wire


def test_context_catalog_keeps_originals_without_pinning_entire_old_state_graph(observation_case,tmp_path):
    from household.state_archive_catalog import capture
    from household.state_archive_catalog_pages import write_catalog,open_catalog
    worker,args,_,_,_,_=observation_case
    original,pin,request,update=pending(observation_case);forecast_continuation(args,original)
    assert worker.run(**args,shared_observation_request=pin)['status']=='observation_published'
    # The old root also has an independent confirmed-emission dependency.
    # Keep it; assert this new context's own dependency edges separately.
    root=args['shared_state_store']
    flat=capture(root);proof=request['predecessor_context']
    row=next(r for r in flat['objects'] if r['path']=='weather-blobs/'+proof['blob_sha256']+'.json')
    assert row['required_paths']==['weather-blobs/'+request['retention']['blob_sha256']+'.json']
    assert row['historical_paths']==['objects/'+original['state_id']+'.json']
    pages=write_catalog(flat,directory=tmp_path/'pages',page_rows=2)
    assert open_catalog(tmp_path/'pages')['catalog_id']==flat['catalog_id']==pages['catalog_id']
    marker=next(r for r in flat['objects'] if r['path']=='observation-originals/'+update.snapshot().snapshot_id+'.json')
    assert 'weather-blobs/'+proof['blob_sha256']+'.json' in marker['required_paths']
    (root/'weather-blobs'/(proof['blob_sha256']+'.json')).unlink()
    with pytest.raises(FileNotFoundError):capture(root)
