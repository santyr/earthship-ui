"""Captured forecast inputs and newer physical facts retain separate identities."""
from copy import deepcopy
from datetime import timedelta
from hashlib import sha256
import json
import pytest
from test_household_forecast_restart import restart_case,Interrupted,supported_inputs,owner_files
from household.codec import canonical
from household.forecast_opportunity import read_head
from household.state_publication import read_current,publish_household_state


def newer_observation(case,monkeypatch,*,captured=True,bound=True,soc=10):
    from household.power_snapshot import compile_power_inputs
    from household.energy_configuration import PreparedEnergyConfiguration
    from household.observation_update import prepare_observation_update,assemble_observation_state
    import household.observation_update_storage as storage
    import household.weather_originals as custody
    c=case.c
    if captured:
        initial=case.session();frozen,reference,_=initial.capture(c.item,**case.arguments)
        initial.retain_capture(store=c.store,maximum_store_bytes=16*1024**2,guard=lambda:None)
    else:frozen=reference=None
    c.now[0]=max(c.now[0],c.origin)+timedelta(seconds=1)
    receipt=c.document['sources']['power_receipt'];inputs=deepcopy(receipt['inputs'])
    base=inputs['bundle']['base_inputs'];base['as_of']=base['created_at']=c.now[0].isoformat()
    for source in base['sources']:
        if source['kind']=='battery_soc':
            raw=json.loads(source['raw']);stamp=int(c.now[0].timestamp()*1000)
            raw.update(soc=soc,observedAt=stamp,scaleObservedAt=stamp,recordedAt=stamp,validUntil=stamp+120000)
            source.update(raw=json.dumps(raw),persisted_at=c.now[0].isoformat())
            source['expected_sha256']=sha256(source['raw'].encode()).hexdigest()
    actual=compile_power_inputs(inputs['bundle'],managed=inputs['managed'],ownership=inputs['ownership'],
        code_revision=inputs['code_revision'],runtime_manifest=receipt['runtime_manifest'])
    previous=read_current(c.store)
    update=prepare_observation_update(power_receipt=actual,
        energy_configuration=PreparedEnergyConfiguration(canonical(c.document['sources']['energy_configuration'])),
        runtime_manifest=receipt['runtime_manifest'],producer_revision='e'*40,
        expected_previous_state_id=None if previous is None else previous['state_id'],prepared_at=c.now[0].isoformat())
    # Existing restart fixtures use synthetic clock/signature admission. Apply
    # that same boundary to the new custodian; no live filesystem is involved.
    monkeypatch.setattr(storage,'_input_blob_signature',custody._input_blob_signature)
    ref=storage.retain_observation_update(update,store=c.store,clock_now=c.args['clock_now'],guard=lambda:None)
    state=assemble_observation_state(update,previous_state=previous,advisories=None,history={},now=c.now[0].isoformat())
    if not bound:
        from household.codec import identity
        del state['component_status']['observation_original']
        state['state_id']=identity({k:v for k,v in state.items() if k!='state_id'})
    publish_household_state(state,store=c.store,expected_current_id=state['previous_state_id'],
        observation_retention=ref if bound else None,guard=lambda:None)
    assert state['snapshot']['operating_context']['original_snapshot_id']!=receipt['snapshot']['snapshot_id']
    return state,frozen,reference


def test_newer_observations_do_not_discard_or_recenter_captured_forecast(restart_case,monkeypatch):
    case=restart_case;physical,frozen,reference=newer_observation(case,monkeypatch)
    case.forbid_selection();before=dict(case.counts);session=case.session();result=case.run(session)
    assert result is not None,'newer retained physical state discarded the original forecast opportunity'
    assert result['status']=='source_state_retained_for_forecast'
    assert result['independent_forecast_preparation']['status']=='published'
    assert case.counts['pv']==before['pv']+1 and case.counts['load']==before['load']+1
    current=read_current(case.c.store)
    assert current['previous_state_id']==physical['state_id'] and current['snapshot']==physical['snapshot']
    assert session.prepared['input_retention']==reference
    original=frozen.to_dict()['input_snapshot']
    assert current['forecast']['input_snapshot_id']==original['snapshot_id']!=current['snapshot']['snapshot_id']
    storage=next(p for p in current['forecast']['products'] if p['target']=='reported_soc')
    assert storage['initial_value']==original['fields']['energy/battery_bank/reported_soc/bms_aggregate']['value']
    assert current['snapshot']['fields']['energy/battery_bank/reported_soc/bms_aggregate']['value']==10
    assert storage['initial_value']!=10
    assert current['component_status']['observation_original']==dict(available=True,reason=None)


def test_retry_after_retaining_new_facts_uses_original_capture(restart_case,monkeypatch):
    case=restart_case;physical,_,reference=newer_observation(case,monkeypatch)
    session=case.session()
    def stop(*args,**kwargs):raise Interrupted('before original numerical preparation')
    monkeypatch.setattr(session,'prepare',stop)
    with pytest.raises(Interrupted):case.run(session)
    assert read_current(case.c.store)==physical and read_head(case.c.store)[1]['phase']=='captured'
    case.forbid_selection();case.c.now[0]+=timedelta(seconds=2);before=dict(case.counts);fresh=case.session()
    result=case.run(fresh)
    assert result['independent_forecast_preparation']['status']=='published'
    assert fresh.prepared['input_retention']==reference
    assert case.counts['pv']==before['pv']+1 and case.counts['load']==before['load']+1
    assert read_current(case.c.store)['snapshot']==physical['snapshot']


def test_unknown_prior_execution_never_restarts_from_new_observations(restart_case,monkeypatch):
    import household_ac_load_model as demand
    case=restart_case;physical,_,_=newer_observation(case,monkeypatch)
    def stop(*args,**kwargs):raise Interrupted('during original demand kernel')
    monkeypatch.setattr(demand,'project_load',stop)
    with pytest.raises(Interrupted):case.run(case.session())
    assert read_head(case.c.store)[1]['phase']=='preparing'
    before=dict(case.counts);case.forbid_selection();case.c.now[0]+=timedelta(seconds=1)
    result=case.run(case.session())
    assert result['independent_forecast_preparation']['status']=='failed_after_source_publication'
    assert case.counts['pv']==before['pv'] and case.counts['load']==before['load']
    assert read_current(case.c.store)==physical


def test_snapshot_update_not_new_provider_fetch(restart_case,monkeypatch):
    case=restart_case;newer_observation(case,monkeypatch)
    result=case.run(case.session());assert result['independent_forecast_preparation']['status']=='published'
    forecast=read_current(case.c.store)['forecast']
    case.forbid_selection()  # The observation update itself must also avoid acquisition.
    later,_,_=newer_observation(case,monkeypatch,captured=False,soc=11)
    before=dict(case.counts);wire=(case.c.store/'current.json').read_bytes();case.forbid_selection()
    result=case.run(case.session())
    assert result['status']=='independent_forecast_already_published'
    assert result['models_executed'] is False
    assert all(case.counts[key]==before[key] for key in ('pv','load'))
    assert (case.c.store/'current.json').read_bytes()==wire
    assert read_current(case.c.store)==later and later['forecast']==forecast


def test_prepared_candidate_recovers_against_the_newer_physical_predecessor(restart_case,monkeypatch):
    import household.state_publication as publication
    case=restart_case;physical,_,_=newer_observation(case,monkeypatch)
    publish=publication.publish_household_state
    def stopped(state,**arguments):
        original=arguments.get('before_pointer')
        def checkpoint(candidate):
            if original is not None:original(candidate)
            raise Interrupted('after durable original candidate, before pointer')
        arguments['before_pointer']=checkpoint
        return publish(state,**arguments)
    with monkeypatch.context() as first:
        first.setattr(publication,'publish_household_state',stopped)
        with pytest.raises(Interrupted):case.run(case.session())
    head=read_head(case.c.store)[1]
    assert head['phase']=='prepared' and head['physical_state_id']==physical['state_id']
    assert read_current(case.c.store)==physical
    before=dict(case.counts);case.forbid_selection();case.c.now[0]+=timedelta(seconds=2)
    result=case.run(case.session());state=read_current(case.c.store)
    assert result['independent_forecast_preparation']['status']=='published'
    assert state['state_id']==head['candidate_state_id'] and state['snapshot']==physical['snapshot']
    assert all(case.counts[key]==before[key] for key in ('pv','load'))


def test_observation_commit_during_numerics_is_retained_without_recentering_or_recomputation(restart_case,monkeypatch):
    import weather_learning.production_pv_runtime as pv
    case=restart_case;newer_observation(case,monkeypatch);before=dict(case.counts)
    project=pv.ComponentOwner.project;advanced=[]
    def concurrent(self,*args,**kwargs):
        result=project(self,*args,**kwargs)
        if not advanced:
            state,_,_=newer_observation(case,monkeypatch,captured=False,soc=11)
            advanced.append(state)
        return result
    monkeypatch.setattr(pv.ComponentOwner,'project',concurrent)
    result=case.run(case.session())
    assert result['independent_forecast_preparation']['status']=='published'
    current=read_current(case.c.store)
    assert current['previous_state_id']==advanced[0]['state_id'] and current['snapshot']==advanced[0]['snapshot']
    assert read_head(case.c.store)[1]['physical_state_id']==advanced[0]['state_id']
    assert case.counts['pv']==before['pv']+1 and case.counts['load']==before['load']+1
    storage=next(p for p in current['forecast']['products'] if p['target']=='reported_soc')
    assert storage['initial_value']!=11
    assert current['advisories']['outlook']['status']=='actual_critical'
    before=dict(case.counts);case.forbid_selection()
    assert case.run(case.session())['status']=='independent_forecast_already_published'
    assert all(case.counts[key]==before[key] for key in ('pv','load'))
    assert read_current(case.c.store)==current


def test_first_observation_during_normal_forecast_uses_original_unmarked_predecessor(restart_case,monkeypatch):
    import weather_learning.production_pv_runtime as pv
    case=restart_case;project=pv.ComponentOwner.project;advanced=[];initial=[];before=dict(case.counts)
    def concurrent(self,*args,**kwargs):
        result=project(self,*args,**kwargs)
        if not advanced:
            previous=read_current(case.c.store)
            assert 'observation_original' not in previous['component_status']
            initial.append(previous)
            advanced.append(newer_observation(case,monkeypatch,captured=False,soc=11)[0])
        return result
    monkeypatch.setattr(pv.ComponentOwner,'project',concurrent)
    result=case.run(case.session());current=read_current(case.c.store)
    assert result['independent_forecast_preparation']['status']=='published'
    assert current['snapshot']==advanced[0]['snapshot'] and current['previous_state_id']==advanced[0]['state_id']
    assert read_head(case.c.store)[1]['observation_predecessor_ids']==[initial[0]['state_id'],advanced[0]['state_id']]
    assert case.counts['pv']==before['pv']+1 and case.counts['load']==before['load']+1


def test_rebased_prepared_checkpoint_recovers_exact_candidate_without_models(restart_case,monkeypatch):
    import weather_learning.production_pv_runtime as pv
    import household.state_publication as publication
    case=restart_case;newer_observation(case,monkeypatch)
    project=pv.ComponentOwner.project;publish=publication.publish_household_state;advanced=[]
    def concurrent(self,*args,**kwargs):
        result=project(self,*args,**kwargs)
        if not advanced:advanced.append(newer_observation(case,monkeypatch,captured=False,soc=11)[0])
        return result
    def interrupted(state,**arguments):
        original=arguments.get('before_pointer')
        def checkpoint(candidate):
            if original is not None:original(candidate)
            raise Interrupted('rebased candidate durable before pointer')
        arguments['before_pointer']=checkpoint
        return publish(state,**arguments)
    with monkeypatch.context() as first:
        first.setattr(pv.ComponentOwner,'project',concurrent)
        first.setattr(publication,'publish_household_state',interrupted)
        with pytest.raises(Interrupted):case.run(case.session())
    record=read_head(case.c.store)[1]
    assert record['phase']=='prepared' and record['physical_state_id']==advanced[0]['state_id']
    assert read_current(case.c.store)==advanced[0]
    before=dict(case.counts);case.forbid_selection();case.c.now[0]+=timedelta(seconds=1)
    result=case.run(case.session());current=read_current(case.c.store)
    assert result['independent_forecast_preparation']['status']=='published'
    assert current['state_id']==record['candidate_state_id'] and current['snapshot']==advanced[0]['snapshot']
    assert all(case.counts[key]==before[key] for key in ('pv','load'))


@pytest.mark.parametrize('fault',['missing_marker','same_frame_continuation'])
def test_unqualified_change_during_numerics_preserves_current_and_never_retries_models(restart_case,monkeypatch,fault):
    import weather_learning.production_pv_runtime as pv
    from household.state_publication import assemble_household_state
    case=restart_case;newer_observation(case,monkeypatch)
    project=pv.ComponentOwner.project;advanced=[]
    def concurrent(self,*args,**kwargs):
        result=project(self,*args,**kwargs)
        if not advanced:
            state=newer_observation(case,monkeypatch,captured=False,soc=11)[0]
            if fault=='missing_marker':
                (case.c.store/'observation-originals'/(state['snapshot']['snapshot_id']+'.json')).unlink()
            else:
                later=assemble_household_state(snapshot=state['snapshot'],forecast=state['forecast'],advisories=None,
                    history=state['history'],applicability={},previous_state=state,now=case.c.now[0].isoformat())
                publish_household_state(later,store=case.c.store,expected_current_id=state['state_id'],guard=lambda:None)
                state=later
            advanced.append(state)
        return result
    monkeypatch.setattr(pv.ComponentOwner,'project',concurrent)
    result=case.run(case.session())
    assert result['independent_forecast_preparation']['status']=='failed_after_source_publication'
    assert read_current(case.c.store)==advanced[0] and read_head(case.c.store)[1]['phase']=='preparing'
    before=dict(case.counts);case.forbid_selection()
    if fault=='missing_marker':
        with pytest.raises(FileNotFoundError):case.run(case.session())
    else:assert case.run(case.session()) is None
    assert all(case.counts[key]==before[key] for key in ('pv','load'))


def test_durable_candidate_does_not_rebase_again_after_another_observation(restart_case,monkeypatch):
    import household.state_publication as publication
    case=restart_case;newer_observation(case,monkeypatch)
    publish=publication.publish_household_state
    def interrupted(state,**arguments):
        original=arguments.get('before_pointer')
        def checkpoint(candidate):
            if original is not None:original(candidate)
            raise Interrupted('candidate already durable')
        arguments['before_pointer']=checkpoint
        return publish(state,**arguments)
    with monkeypatch.context() as first:
        first.setattr(publication,'publish_household_state',interrupted)
        with pytest.raises(Interrupted):case.run(case.session())
    record=read_head(case.c.store)
    advanced=newer_observation(case,monkeypatch,captured=False,soc=11)[0]
    before=dict(case.counts);case.forbid_selection()
    assert case.run(case.session()) is None
    assert read_current(case.c.store)==advanced and read_head(case.c.store)==record
    assert all(case.counts[key]==before[key] for key in ('pv','load'))


def test_observation_chain_bound_and_exact_originals_are_enforced(restart_case,monkeypatch):
    import household.observation_originals as originals
    case=restart_case;first,_,_=newer_observation(case,monkeypatch)
    newer_observation(case,monkeypatch,captured=False,soc=11)
    latest,_,_=newer_observation(case,monkeypatch,captured=False,soc=12)
    assert originals.verify_observation_successors(case.c.store,first['state_id'],latest['state_id'])==latest
    with monkeypatch.context() as bounded:
        bounded.setattr(originals,'MAX_FORECAST_OBSERVATION_ADVANCES',1)
        with pytest.raises(ValueError,match='bounded observation continuation'):
            originals.verify_observation_successors(case.c.store,first['state_id'],latest['state_id'])
    (case.c.store/'objects'/(first['state_id']+'.json')).write_bytes(b'{}')
    with pytest.raises((ValueError,KeyError)):
        originals.verify_observation_successors(case.c.store,first['state_id'],latest['state_id'])


def test_rebased_checkpoint_catalog_retains_every_intermediate_state(restart_case,monkeypatch):
    import weather_learning.production_pv_runtime as pv
    from household.state_archive_catalog import capture
    from household.forecast_opportunity import read_checkpoint
    case=restart_case;first,_,_=newer_observation(case,monkeypatch)
    project=pv.ComponentOwner.project;advanced=[]
    def concurrent(self,*args,**kwargs):
        result=project(self,*args,**kwargs)
        if not advanced:
            for soc in (11,12):advanced.append(newer_observation(case,monkeypatch,captured=False,soc=soc)[0])
        return result
    monkeypatch.setattr(pv.ComponentOwner,'project',concurrent)
    assert case.run(case.session())['independent_forecast_preparation']['status']=='published'
    head=read_head(case.c.store)
    assert head[1]['schema']=='earthship-forecast-opportunity/v2'
    assert head[1]['observation_predecessor_ids']==[s['state_id'] for s in [first,*advanced]]
    assert read_checkpoint(case.c.store,head[1]['previous_checkpoint'])['physical_state_id']==first['state_id']
    assert head[1]['physical_state_id']==advanced[-1]['state_id']
    catalog=capture(case.c.store)
    row=next(r for r in catalog['objects'] if r['path']=='weather-blobs/'+head[0]+'.json')
    for state in [first,*advanced]:assert 'objects/'+state['state_id']+'.json' in row['required_paths']
    assert read_current(case.c.store)['snapshot']==advanced[-1]['snapshot']
    (case.c.store/'objects'/(advanced[0]['state_id']+'.json')).unlink()
    with pytest.raises(FileNotFoundError):capture(case.c.store)


def test_observation_chain_cannot_hide_a_competing_forecast(restart_case,monkeypatch):
    from household.observation_originals import verify_observation_successors
    from household.state_publication import assemble_household_state
    from household.codec import identity
    from household.state_fields import clock
    from test_household_state_openhab_views import forecast_state
    case=restart_case;first,_,_=newer_observation(case,monkeypatch)
    latest,_,_=newer_observation(case,monkeypatch,captured=False,soc=11)
    forecast=forecast_state()['forecast']
    available=max(clock(latest['published_at']),clock(forecast['available_at'])).isoformat()
    foreign=assemble_household_state(snapshot=latest['snapshot'],forecast=forecast,advisories=None,
        history=latest['history'],applicability={},previous_state=first,now=available)
    foreign['component_status']['observation_original']=latest['component_status']['observation_original']
    foreign['state_id']=identity({k:v for k,v in foreign.items() if k!='state_id'})
    path=case.c.store/'objects'/(foreign['state_id']+'.json');path.write_bytes(canonical(foreign));path.chmod(0o600)
    with pytest.raises(ValueError,match='only newer observations'):
        verify_observation_successors(case.c.store,first['state_id'],foreign['state_id'])


def test_resealed_v1_checkpoint_cannot_claim_a_changed_physical_predecessor(restart_case,monkeypatch):
    import weather_learning.production_pv_runtime as pv
    from household.forecast_opportunity import _blob,read_for_input,HEAD,POINTER
    from household.codec import identity
    case=restart_case;newer_observation(case,monkeypatch)
    project=pv.ComponentOwner.project;advanced=[]
    def concurrent(self,*args,**kwargs):
        result=project(self,*args,**kwargs)
        if not advanced:advanced.append(newer_observation(case,monkeypatch,captured=False,soc=11)[0])
        return result
    monkeypatch.setattr(pv.ComponentOwner,'project',concurrent)
    assert case.run(case.session())['independent_forecast_preparation']['status']=='published'
    value=read_head(case.c.store)[1]
    assert value['schema']=='earthship-forecast-opportunity/v2'
    del value['observation_predecessor_ids'];value['schema']='earthship-forecast-opportunity/v1'
    value['checkpoint_id']=identity({k:v for k,v in value.items() if k!='checkpoint_id'})
    pin,raw=_blob(value);path=case.c.store/'weather-blobs'/(pin+'.json');path.write_bytes(raw);path.chmod(0o600)
    pointer=dict(schema=POINTER,checkpoint_sha256=pin);pointer['pointer_id']=identity(pointer)
    (case.c.store/HEAD).write_bytes(canonical(pointer))
    with pytest.raises(ValueError,match='exact retained observation predecessor chain'):
        read_for_input(case.c.store,case.c.document)


@pytest.mark.parametrize('fault',['uncaptured','unbound','missing_marker'])
def test_unqualified_newer_frame_never_starts_forecast_work(restart_case,monkeypatch,fault):
    case=restart_case;physical,_,_=newer_observation(case,monkeypatch,captured=fault!='uncaptured',bound=fault!='unbound')
    if fault=='missing_marker':(case.c.store/'observation-originals'/(physical['snapshot']['snapshot_id']+'.json')).unlink()
    before=dict(case.counts)
    if fault=='missing_marker':
        with pytest.raises(FileNotFoundError):case.run(case.session())
    else:assert case.run(case.session()) is None
    assert case.counts==before and read_current(case.c.store)==physical
