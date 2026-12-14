"""Numerical custody/publication with real kernels and synthetic native admission."""
from copy import deepcopy
from datetime import timedelta
import pytest
from test_household_forecast_preparation import energy_case,supported_inputs,owner_files,consumer,retained_weather,serving,selected,intake
from household.codec import canonical,identity
from household.forecast_originals import original_bundle,read_original,validate_original,replay_original
from household.state_publication import read_current,assemble_household_state,publish_household_state


def test_actual_writer_flow_retains_selected_original_and_catalog_edges(energy_case,monkeypatch):
    c=energy_case;result=consumer(c.c,c.session,c.capture,monkeypatch,publish_forecast=True)
    state=read_current(c.c.store);bundle=state['forecast']
    assert result['independent_forecast_preparation']['status']=='published'
    assert result['forecast_reissued'] is True and result['shared_state']['source_only'] is False
    assert read_original(c.c.store,bundle)==c.session.prepared
    assert bundle==original_bundle(c.session.prepared,c.session._capture[0])
    assert {'potential_pv','household_demand','reported_soc','captured_pv'}<={p['target'] for p in bundle['products']}
    def forbidden(*a,**kw):pytest.fail('inference during original readback/catalog/publication')
    monkeypatch.setattr(c.owner,'project',forbidden)
    import household_ac_load_model as loads
    monkeypatch.setattr(loads,'project_load',forbidden)
    assert read_original(c.c.store,bundle)==c.session.prepared
    assert c.session.publish(physical_state=state,store=c.c.store,maximum_store_bytes=16*1024**2)==state
    from household.state_archive_catalog import capture
    catalog=capture(c.c.store);row=next(r for r in catalog['objects'] if r['path']=='objects/'+state['state_id']+'.json')
    path='weather-blobs/'+bundle['selection_id']+'.json'
    assert path in row['required_paths']
    original=next(r for r in catalog['objects'] if r['path']==path)
    assert original['required_paths']==['weather-blobs/'+c.session.prepared['input_retention']['blob_sha256']+'.json']
    c.c.now[0]+=timedelta(seconds=1)
    following=assemble_household_state(snapshot=state['snapshot'],forecast=bundle,advisories=None,history={},
        applicability={},previous_state=state,now=c.c.now[0].isoformat())
    publish_household_state(following,store=c.c.store,expected_current_id=state['state_id'],guard=lambda:None)
    assert read_current(c.c.store)['forecast']==bundle
    assert read_original(c.c.store,bundle)==c.session.prepared


def test_output_quota_refusal_preserves_confirmed_physical_pointer(energy_case,monkeypatch):
    c=energy_case;consumer(c.c,c.session,c.capture,monkeypatch);physical=read_current(c.c.store)
    before=(c.c.store/'current.json').read_bytes()
    with pytest.raises(ValueError,match='budget'):
        c.session.publish(physical_state=physical,store=c.c.store,maximum_store_bytes=1)
    assert (c.c.store/'current.json').read_bytes()==before
    assert physical['forecast'] is None


def test_multiday_retention_uses_the_intake_validated_with_the_bundle(energy_case, monkeypatch, tmp_path):
    from types import SimpleNamespace
    from household import multiday_receipt, weather_originals
    from household.independent_multiday import retain_from_independent

    case = energy_case
    consumer(case.c, case.session, case.capture, monkeypatch, publish_forecast=True)
    state = read_current(case.c.store)
    frozen = case.session._capture[0]
    read_inputs = weather_originals.read_forecast_inputs
    reads = []
    receipt = object()
    marker = object()

    def count_inputs(store, reference):
        reads.append(reference)
        return read_inputs(store, reference)

    def prepare(**kwargs):
        assert kwargs['state'] == state
        assert kwargs['forecast_snapshot'] == frozen.to_dict()['input_snapshot']
        return receipt

    def retain(value, **kwargs):
        assert value is receipt
        assert kwargs['store'] == tmp_path
        return marker

    monkeypatch.setattr(weather_originals, 'read_forecast_inputs', count_inputs)
    monkeypatch.setattr(multiday_receipt, 'prepare', prepare)
    monkeypatch.setattr(multiday_receipt, 'retain', retain)
    args = dict(state=state, preparation=case.session.prepared, shared_store=case.c.store,
                owner_store=tmp_path, clock=case.c.args['clock_now'], reserve=lambda size: None,
                guard=lambda: None)
    assert retain_from_independent(frozen=frozen, **args) is marker
    assert reads == [case.session.prepared['input_retention']]

    monkeypatch.setattr(multiday_receipt, 'prepare', lambda **kwargs: pytest.fail('changed intake reached calculation'))
    with pytest.raises(ValueError, match='same original common multiday parents required'):
        retain_from_independent(frozen=SimpleNamespace(content=b'other intake'), **args)


def test_interrupted_output_retries_without_recomputing_or_removing_originals(energy_case,monkeypatch):
    import household.state_publication as publication
    c=energy_case;consumer(c.c,c.session,c.capture,monkeypatch);physical=read_current(c.c.store)
    write=publication._write
    def interrupted(path,raw):
        if path.name.startswith('.state-'):raise OSError('before pointer commit')
        return write(path,raw)
    monkeypatch.setattr(publication,'_write',interrupted)
    with pytest.raises(OSError,match='before pointer'):
        c.session.publish(physical_state=physical,store=c.c.store,maximum_store_bytes=16*1024**2)
    assert read_current(c.c.store)==physical
    original=original_bundle(c.session.prepared,c.session._capture[0])
    retained=c.c.store/'weather-blobs'/(original['selection_id']+'.json');raw=retained.read_bytes()
    monkeypatch.setattr(publication,'_write',write)
    def forbidden(*a,**kw):pytest.fail('recomputed during publication recovery')
    monkeypatch.setattr(c.owner,'project',forbidden)
    state=c.session.publish(physical_state=physical,store=c.c.store,maximum_store_bytes=16*1024**2)
    assert state['forecast']==original and retained.read_bytes()==raw


@pytest.mark.parametrize('damage',['output','inputs'])
def test_missing_original_cannot_be_kept_alive_by_a_new_state(energy_case,monkeypatch,damage):
    c=energy_case;consumer(c.c,c.session,c.capture,monkeypatch,publish_forecast=True)
    state=read_current(c.c.store);bundle=state['forecast'];before=(c.c.store/'current.json').read_bytes()
    pin=bundle['selection_id'] if damage=='output' else c.session.prepared['input_retention']['blob_sha256']
    (c.c.store/'weather-blobs'/(pin+'.json')).unlink()
    with pytest.raises((ValueError,FileNotFoundError)):read_original(c.c.store,bundle)
    next_state=assemble_household_state(snapshot=state['snapshot'],forecast=bundle,advisories=None,history={},
        applicability={},previous_state=state,now=c.c.now[0].isoformat())
    with pytest.raises((ValueError,FileNotFoundError)):
        publish_household_state(next_state,store=c.c.store,expected_current_id=state['state_id'],guard=lambda:None)
    assert (c.c.store/'current.json').read_bytes()==before


@pytest.mark.parametrize('damage',['qualification','private_snapshot','selection','native_parent','weather_status'])
def test_reidentifying_output_does_not_hide_changed_lineage(energy_case,monkeypatch,damage):
    c=energy_case;consumer(c.c,c.session,c.capture,monkeypatch);value=deepcopy(c.session.prepared)
    if damage=='qualification':
        q=value['source_qualification'];q['source_receipt_sha256']='f'*64
        q['qualification_id']=identity({k:v for k,v in q.items() if k!='qualification_id'})
    elif damage=='private_snapshot':value['energy_snapshot']['source_receipt_sha256']='f'*64
    elif damage=='selection':value['energy']['model_selection_id']='f'*64
    elif damage=='native_parent':value['energy']['original_native_forecast_id']='f'*64
    else:value['weather_status']['available']=True
    value['energy']['receipt_sha256']=identity({k:v for k,v in value['energy'].items() if k!='receipt_sha256'})
    value['preparation_id']=identity({k:v for k,v in value.items() if k!='preparation_id'})
    with pytest.raises(ValueError):validate_original(value,c.session._capture[0])


def test_newer_state_wins_without_rebasing_original_forecast(energy_case,monkeypatch):
    c=energy_case;consumer(c.c,c.session,c.capture,monkeypatch);physical=read_current(c.c.store)
    c.c.now[0]+=timedelta(seconds=1)
    newer=assemble_household_state(snapshot=physical['snapshot'],forecast=None,advisories=None,history={},
        applicability={},previous_state=physical,now=c.c.now[0].isoformat())
    publish_household_state(newer,store=c.c.store,expected_current_id=physical['state_id'],guard=lambda:None)
    with pytest.raises(ValueError,match='predecessor'):
        c.session.publish(physical_state=physical,store=c.c.store,maximum_store_bytes=16*1024**2)
    assert read_current(c.c.store)==newer


def test_exception_after_atomic_swap_keeps_actual_numerical_publication(energy_case,monkeypatch):
    import household.state_publication as publication
    c=energy_case;consumer(c.c,c.session,c.capture,monkeypatch);physical=read_current(c.c.store)
    publish=publication.publish_household_state
    def interrupted(*a,**kw):
        publish(*a,**kw);raise OSError('after pointer commit')
    monkeypatch.setattr(publication,'publish_household_state',interrupted)
    state=c.session.publish(physical_state=physical,store=c.c.store,maximum_store_bytes=16*1024**2)
    assert state==read_current(c.c.store) and state['forecast'] is not None
    assert read_original(c.c.store,state['forecast'])==c.session.prepared


def test_independent_replay_uses_original_files_and_fresh_cache(energy_case,monkeypatch):
    from pathlib import Path
    import weather_learning.production_pv_runtime as runtime
    c=energy_case;consumer(c.c,c.session,c.capture,monkeypatch,publish_forecast=True)
    state=read_current(c.c.store);value=read_original(c.c.store,state['forecast']);frozen=c.session._capture[0]
    for path in (c.owner.path,c.owner.model_path,*[v[0] for v in c.owner.configurations.values()]):path.unlink()
    for path in frozen.to_dict()['geometry']['originals']:Path(path).unlink()
    project=runtime.ComponentOwner.project;calls=[]
    def numerical(self,*a,**kw):calls.append(True);return project(self,*a,**kw)
    monkeypatch.setattr(runtime.ComponentOwner,'project',numerical)
    first=replay_original(value,frozen);second=replay_original(value,frozen)
    assert first==second and first['numerical_values_identical'] is True
    assert first['replay_completion_clocks_substituted'] is False and len(calls)==2
    assert read_original(c.c.store,state['forecast'])==value


def test_reidentified_numerical_output_is_detected_by_explicit_replay(energy_case,monkeypatch):
    c=energy_case;consumer(c.c,c.session,c.capture,monkeypatch);value=c.session.prepared
    load=value['energy']['load_forecast'];load['total_ac_kwh']+=1
    load['forecast_sha256']=identity({k:v for k,v in load.items() if k!='forecast_sha256'})
    value['energy']['receipt_sha256']=identity({k:v for k,v in value['energy'].items() if k!='receipt_sha256'})
    value['preparation_id']=identity({k:v for k,v in value.items() if k!='preparation_id'})
    validate_original(value,c.session._capture[0])  # Structural validation runs no inference.
    with pytest.raises(ValueError,match='numerical replay differs'):replay_original(value,c.session._capture[0])


def test_weather_numerical_failure_still_publishes_capable_admitted_demand(retained_weather,tmp_path,monkeypatch):
    from datetime import datetime,time,timezone
    from zoneinfo import ZoneInfo
    from test_household_ac_load_sources import packet,raw
    from household.source_handoff_worker import ForecastIntakePreparation,capture_forecast_inputs
    from household.forecast_graph import ForecastOpportunity
    import household_ac_load_store as loads
    retained=retained_weather;weather=retained['owner'];native=retained['frozen'].to_dict()['native_forecast']
    issue=datetime.fromisoformat(native['origin']);zone=ZoneInfo(native['site']['timezone'])
    cutoff=datetime.combine(issue.astimezone(zone).date(),time.min,zone).astimezone(timezone.utc)
    def capture_day(**kw):
        start,end=kw['start'],kw['end'];count=int((end-start).total_seconds()) if start>=cutoff-timedelta(days=3) else 1
        rows=[(start+timedelta(seconds=i),raw(start+timedelta(seconds=i),n+1)) for n,i in enumerate(range(0,count,30))]
        return packet(start=start,end=end,rows=rows)[1]
    monkeypatch.setattr(loads,'capture_day',capture_day)
    root=tmp_path/'admitted-load';root.mkdir(mode=0o700)
    loads.refresh_profile(root=root,connect=None,cutoff=cutoff,clock=lambda:issue-timedelta(minutes=1),remaining=lambda:10.,guard=lambda:None)
    load=loads.read_current(root,assessed_at=issue,guard=lambda:None)
    assert load['artifact']['profile']['status']=='profiled'
    c=intake(tmp_path,monkeypatch,native=native,source_overrides=dict(power_receipt=retained['receipt'],ac_load_source=load))
    c.args['producer_revision']=retained['snapshot']['code_revision'];weather.clock=c.args['clock_now'];weather.owner.clock=weather.clock
    session=ForecastIntakePreparation(publication_owner=ForecastOpportunity(clock=weather.clock,guard=lambda:None),clock_now=weather.clock)
    def capture(item):
        captured=capture_forecast_inputs(item,**(c.args|dict(weather_owner=weather)))
        session.adopt(captured,weather_owner=weather,component_owner=None)
        return captured
    def fail(*a,**kw):raise ArithmeticError('local weather calculation failure')
    monkeypatch.setattr(weather,'prepare_inputs',fail)
    result=consumer(c,session,capture,monkeypatch,publish_forecast=True);state=read_current(c.store)
    assert result['independent_forecast_preparation']['status']=='published'
    assert [p['target'] for p in state['forecast']['products']]==['household_demand']
    assert state['forecast']['component_status']['weather_detail']['available'] is False
    assert state['forecast'].get('weather') is None
    assert read_original(c.store,state['forecast'])==session.prepared
    assert replay_original(session.prepared,session._capture[0],weather_inputs=session._capture[2])['numerical_values_identical']


def test_missing_preparation_runtime_does_not_suppress_physical_facts(energy_case,monkeypatch):
    import weather_learning.production_pv_runtime as runtime
    c=energy_case
    def missing():raise ValueError('independent runtime unavailable')
    monkeypatch.setattr(runtime,'runtime_manifest',missing)
    result=consumer(c.c,c.session,c.capture,monkeypatch,publish_forecast=True)
    assert result['production_states_written'] is True
    assert result['independent_forecast_inputs']['status']=='unavailable'
    assert result['independent_forecast_preparation']['forecast_published'] is False
    assert c.session.prepared is None and read_current(c.c.store)['forecast'] is None


def test_encoding_compares_actual_bundle_with_one_full_validation(energy_case,monkeypatch):
    import household.forecast_originals as originals
    c=energy_case;consumer(c.c,c.session,c.capture,monkeypatch,publish_forecast=True)
    value=c.session.prepared;frozen=c.session._capture[0];bundle=read_current(c.c.store)['forecast']
    expected=originals.encode_original(value,frozen,store=c.c.store)
    validate=originals.validate_original;calls=[]
    def checked(*a,**kw):calls.append(True);return validate(*a,**kw)
    monkeypatch.setattr(originals,'validate_original',checked)
    assert originals.encode_original(value,frozen,store=c.c.store,expected_bundle=bundle)==expected
    assert calls==[True]
    changed=deepcopy(bundle);changed['selection_id']='0'*64
    with pytest.raises(ValueError,match='differs from publication'):
        originals.encode_original(value,frozen,store=c.c.store,expected_bundle=changed)
    damaged=deepcopy(value);damaged['energy']['assembled_at']='invalid'
    with pytest.raises(ValueError):originals.encode_original(damaged,frozen,store=c.c.store,expected_bundle=bundle)


def test_draft_uses_preparation_and_rederives_twice_under_writer_lock(energy_case, monkeypatch):
    """Retain the full encode and independent readback checks on opposite sides of storage."""
    from household import forecast_originals as originals
    from household import state_publication as writer
    case=energy_case
    consumer(case.c,case.session,case.capture,monkeypatch)
    physical=read_current(case.c.store)
    captures=[]
    acquire=writer._acquire_publication_lock
    original=originals.original_bundle
    def record_lock(*a,**kw):
        result=acquire(*a,**kw)
        captures.append('locked')
        return result
    def rebuild(value,frozen,**kwargs):
        result=original(value,frozen,**kwargs)
        captures.append(result['bundle_id'])
        return result
    monkeypatch.setattr(writer,'_acquire_publication_lock',record_lock)
    monkeypatch.setattr(originals,'original_bundle',rebuild)
    prior=case.session.bundle
    committed=case.session.publish(physical_state=physical,store=case.c.store,maximum_store_bytes=16*1024**2)
    pin=committed['forecast']['bundle_id']
    assert captures==['locked',pin,pin]
    assert case.session.bundle==prior
    assert committed==read_current(case.c.store)
    assert read_original(case.c.store,committed['forecast'])==case.session.prepared


@pytest.mark.parametrize('damage',['draft','original'])
def test_draft_cannot_replace_independent_original_validation(energy_case,monkeypatch,damage):
    from household.forecast_contracts import seal_bundle
    case=energy_case
    consumer(case.c,case.session,case.capture,monkeypatch)
    physical=read_current(case.c.store)
    if damage=='draft':
        draft=case.session.bundle
        draft.pop('bundle_id')
        assert len(draft['products'])>1
        draft['products'].reverse()
        case.session._bundle=seal_bundle(draft)
    else:
        case.session._prepared['inputs_id']='b'*64
    with pytest.raises(ValueError):
        case.session.publish(physical_state=physical,store=case.c.store,maximum_store_bytes=16*1024**2)
    assert read_current(case.c.store)==physical
