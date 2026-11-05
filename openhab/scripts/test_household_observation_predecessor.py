"""Delayed retained observations keep physical context across forecast updates."""
from copy import deepcopy
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
import pytest
from household.codec import canonical,identity
from household.state_publication import read_current,publish_household_state,assemble_household_state
from household.observation_worker import consume
from household.observation_originals import read_snapshot_original
from household import observation_predecessor as context
from test_household_forecast_restart import restart_case,supported_inputs,owner_files
import test_household_forecast_newer_observations as observations


def pending(case,monkeypatch):
    original,_,_=observations.newer_observation(case,monkeypatch)
    import household.observation_update_storage as storage
    retained=[];retain=storage.retain_observation_update
    def record(update,**kwargs):
        ref=retain(update,**kwargs);retained.append((update,ref));return ref
    with monkeypatch.context() as capture:
        capture.setattr(storage,'retain_observation_update',record)
        capture.setattr(observations,'publish_household_state',lambda *a,**k:None)
        observations.newer_observation(case,monkeypatch,captured=False,soc=11)
    update,ref=retained[0]
    witness=context.prepare(case.c.store,ref,previous=original,clock_now=case.c.args['clock_now'],guard=lambda:None)
    proof=context.retain(witness,store=case.c.store,clock_now=case.c.args['clock_now'],guard=lambda:None,maximum_store_bytes=16*1024**2)
    return original,update,ref,proof


def deliver(case,update,ref,proof,**kwargs):
    return consume(store=case.c.store,retention=ref,predecessor_context=proof,
        runtime_manifest=update.to_dict()['power_receipt']['runtime_manifest'],producer_revision='e'*40,
        history_store=None,baseline_advice=False,clock_now=case.c.args['clock_now'],guard=lambda:None,**kwargs)


def test_original_capture_survives_real_forecast_completion_without_reacquisition(restart_case,monkeypatch):
    case=restart_case;original,update,ref,proof=pending(case,monkeypatch);raw=update.content
    assert case.run(case.session())['independent_forecast_preparation']['status']=='published'
    forecast_state=read_current(case.c.store);before=dict(case.counts)
    assert forecast_state['snapshot']==original['snapshot'] and forecast_state['forecast'] is not None
    result=deliver(case,update,ref,proof);current=read_current(case.c.store)
    assert result['status']=='observation_published' and result['models_executed'] is False
    assert current['snapshot']==update.to_dict()['snapshot'] and current['forecast']==forecast_state['forecast']
    assert current['previous_state_id']==forecast_state['state_id'] and current['advisories']['outlook']['status']=='actual_critical'
    assert all(case.counts[k]==before[k] for k in ('pv','load')) and update.content==raw
    marker,retained=read_snapshot_original(case.c.store,current['snapshot']['snapshot_id'])
    assert marker['schema']=='earthship-observation-snapshot-original/v2' and marker['predecessor_context']==proof
    assert retained.content==raw
    wire=(case.c.store/'current.json').read_bytes()
    assert deliver(case,update,ref,proof)['status']=='observation_already_published'
    assert (case.c.store/'current.json').read_bytes()==wire and all(case.counts[k]==before[k] for k in ('pv','load'))


def test_original_root_bytes_are_self_contained_after_forecast_continuation(restart_case,monkeypatch):
    case=restart_case;original,update,ref,proof=pending(case,monkeypatch)
    case.run(case.session());before=read_current(case.c.store)
    (case.c.store/'objects'/(original['state_id']+'.json')).unlink()
    assert deliver(case,update,ref,proof)['status']=='observation_published'
    assert read_current(case.c.store)['forecast']==before['forecast']


@pytest.mark.parametrize('fault',['physical','missing_context','changed_context','wrong_context'])
def test_unknown_or_changed_context_never_overwrites_current_facts(restart_case,monkeypatch,fault):
    case=restart_case;_,update,ref,proof=pending(case,monkeypatch);case.run(case.session())
    if fault=='physical':observations.newer_observation(case,monkeypatch,captured=False,soc=12)
    elif fault=='missing_context':(case.c.store/'weather-blobs'/(proof['blob_sha256']+'.json')).unlink()
    elif fault=='changed_context':(case.c.store/'weather-blobs'/(proof['blob_sha256']+'.json')).write_bytes(b'{}')
    else:proof={**proof,'context_id':'0'*64};proof['receipt_id']=identity({k:v for k,v in proof.items() if k!='receipt_id'})
    wire=(case.c.store/'current.json').read_bytes();before=dict(case.counts)
    with pytest.raises((ValueError,FileNotFoundError)):deliver(case,update,ref,proof)
    assert (case.c.store/'current.json').read_bytes()==wire and all(case.counts[k]==before[k] for k in ('pv','load'))


def test_prepared_context_marker_recovers_without_changing_its_originals(restart_case,monkeypatch):
    import household.state_publication as publication
    from test_household_forecast_restart import Interrupted
    case=restart_case;_,update,ref,proof=pending(case,monkeypatch);case.run(case.session())
    publish=publication.publish_household_state
    def stopped(state,**kwargs):
        def stop(candidate):raise Interrupted('observation marker durable before pointer')
        kwargs['before_pointer']=stop;return publish(state,**kwargs)
    with monkeypatch.context() as interrupted:
        interrupted.setattr(publication,'publish_household_state',stopped)
        with pytest.raises(Interrupted):deliver(case,update,ref,proof)
    marker_path=case.c.store/'observation-originals'/(update.snapshot().snapshot_id+'.json')
    raw=marker_path.read_bytes();current=read_current(case.c.store)
    later=assemble_household_state(snapshot=current['snapshot'],forecast=current['forecast'],advisories=current['advisories'],
        history=current['history'],applicability={},previous_state=current,now=case.c.now[0].isoformat())
    publish_household_state(later,store=case.c.store,expected_current_id=current['state_id'],guard=lambda:None)
    assert deliver(case,update,ref,proof)['status']=='observation_published'
    assert marker_path.read_bytes()==raw


def test_existing_v1_marker_is_not_rewritten_after_forecast_advances(restart_case,monkeypatch):
    import household.state_publication as publication
    from test_household_forecast_restart import Interrupted
    case=restart_case;_,update,ref,proof=pending(case,monkeypatch);publish=publication.publish_household_state
    def stopped(state,**kwargs):
        def stop(candidate):raise Interrupted('ordinary marker durable')
        kwargs['before_pointer']=stop;return publish(state,**kwargs)
    with monkeypatch.context() as interrupted:
        interrupted.setattr(publication,'publish_household_state',stopped)
        with pytest.raises(Interrupted):deliver(case,update,ref,proof)
    marker_path=case.c.store/'observation-originals'/(update.snapshot().snapshot_id+'.json');raw=marker_path.read_bytes()
    case.run(case.session());wire=(case.c.store/'current.json').read_bytes()
    with pytest.raises(ValueError,match='immutable observation publication context'):
        deliver(case,update,ref,proof)
    assert marker_path.read_bytes()==raw and (case.c.store/'current.json').read_bytes()==wire


@pytest.mark.parametrize('fault',['quota','guard','disk'])
def test_context_retention_refusal_preserves_existing_archive(restart_case,monkeypatch,fault):
    case=restart_case;original,update,ref,proof=pending(case,monkeypatch)
    witness=context.prepare(case.c.store,ref,previous=original,clock_now=case.c.args['clock_now'],guard=lambda:None)
    case.c.now[0]+=timedelta(seconds=1)
    value=witness.to_dict();value['prepared_at']=case.c.now[0].isoformat();value['context_id']=identity({k:v for k,v in value.items() if k!='context_id'})
    witness=context.PredecessorContext(canonical(value));kwargs={}
    if fault=='quota':kwargs['maximum_store_bytes']=1
    elif fault=='guard':
        def refused():raise TimeoutError('original worker opportunity expired')
        kwargs['guard']=refused
    else:monkeypatch.setattr(context.shutil,'disk_usage',lambda root:SimpleNamespace(free=0))
    before={str(p):p.read_bytes() for p in case.c.store.rglob('*') if p.is_file()}
    with pytest.raises((ValueError,TimeoutError)):
        context.retain(witness,store=case.c.store,clock_now=case.c.args['clock_now'],
            guard=kwargs.get('guard',lambda:None),maximum_store_bytes=kwargs.get('maximum_store_bytes',16*1024**2))
    assert {str(p):p.read_bytes() for p in case.c.store.rglob('*') if p.is_file()}==before
