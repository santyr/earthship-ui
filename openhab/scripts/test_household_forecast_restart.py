"""Fresh-owner recovery, actual kernels/storage, synthetic native admission."""
from datetime import timedelta
from hashlib import sha256
from types import SimpleNamespace
import pytest
from test_household_forecast_preparation import supported_inputs,owner_files,geometry,intake
from household.codec import canonical,loads,identity
from household.forecast_graph import ForecastOpportunity
from household.forecast_opportunity import read_head,read_for_input
from household.source_handoff_worker import ForecastIntakePreparation,consume
from household.state_publication import read_current,assemble_household_state,publish_household_state


class Interrupted(BaseException):pass


@pytest.fixture
def restart_case(supported_inputs,tmp_path,monkeypatch):
    from weather_learning.archive import Archive
    from weather_learning.native_forecast import _snapshot,_decode
    from test_household_power_flows import declaration
    import household.source_handoff_worker as worker
    import household.state_publication as publication
    import household.power_snapshot as decoder
    import household_ac_load_model as loads_model
    import weather_learning.production_pv_runtime as pv
    import site_daylight
    owner,load,issue,native=supported_inputs
    archive=Archive(tmp_path/'archive');archive.store_snapshot(_snapshot(_decode(native['source_original'])))
    stage=tmp_path/'stage';stage.mkdir(mode=0o700)
    settings=tmp_path/'native-config.json';raw=canonical(dict(weather_source=dict(schema='earthship-weathernext-native-source/v1',archive_directory=str(archive.root),site=native['site'])))
    settings.write_bytes(raw);settings.chmod(0o600)
    cycle=canonical(dict(forecast_config=str(settings)));(stage/'cycle.json').write_bytes(cycle);(stage/'cycle.json').chmod(0o600)
    deployment=canonical(dict(cycle_sha256=sha256(cycle).hexdigest(),original_bindings={str(settings):sha256(raw).hexdigest()}))
    (stage/'deployment.json').write_bytes(deployment);(stage/'deployment.json').chmod(0o600)
    selected=dict(stage=str(stage),deployment_sha256=sha256(deployment).hexdigest())
    c=intake(tmp_path,monkeypatch,native=native,producer=selected,source_overrides=dict(ac_load_source=load,load_topology_source=declaration(issue)))
    calendar=geometry(c)
    monkeypatch.setattr(site_daylight,'read_selected_calendar_window',lambda *a,**kw:calendar)
    monkeypatch.setattr(worker,'verified_runtime',lambda *a,**kw:c.document['sources']['power_receipt']['runtime_manifest'])
    monkeypatch.setattr(worker,'verify_runtime_files',lambda *a,**kw:None)
    from test_household_source_runtime_custody import synthetic_decoder_boundary
    synthetic_decoder_boundary(monkeypatch,worker)
    publish=publication.publish_household_state
    def commit(state,**kw):
        result=publish(state,**kw)
        if state['forecast'] is None and c.now[0]<issue:c.now[0]=issue+timedelta(seconds=1)
        return result
    monkeypatch.setattr(publication,'publish_household_state',commit)
    counts=dict(decoder=0,pv=0,load=0)
    decode=decoder.replay_power_snapshot;project=pv.ComponentOwner.project;demand=loads_model.project_load
    def replay(*a,**kw):counts['decoder']+=1;return decode(*a,**kw)
    def window(self,*a,**kw):counts['pv']+=1;return project(self,*a,**kw)
    def ac(*a,**kw):counts['load']+=1;return demand(*a,**kw)
    monkeypatch.setattr(decoder,'replay_power_snapshot',replay)
    monkeypatch.setattr(pv.ComponentOwner,'project',window);monkeypatch.setattr(loads_model,'project_load',ac)
    arguments=dict(selected=selected,profile_path=owner.path,profile_sha256=sha256(owner.raw).hexdigest(),weather_config=None,
        producer_revision='e'*40,store=c.store,maximum_store_bytes=16*1024**2,clock_now=c.args['clock_now'],guard=lambda:None)
    def session():return ForecastIntakePreparation(publication_owner=ForecastOpportunity(clock=c.args['clock_now'],guard=lambda:None),clock_now=c.args['clock_now'])
    def run(s):
        return consume(store=c.source,selected=selected,shared_state_store=c.store,producer_revision='e'*40,
            maximum_store_bytes=16*1024**2,history_store=None,project_openhab=False,clock_now=c.args['clock_now'],guard=s.publication_owner.verify,
            capture_inputs=lambda item:s.capture(item,**arguments),preparation=s,publish_forecast=True)
    def forbid_selection():
        import weather_learning.native_forecast as forecasts
        def forbidden(*a,**kw):pytest.fail('new archive or geometry selection during recovery')
        monkeypatch.setattr(forecasts,'load_native_forecast',forbidden)
        monkeypatch.setattr(site_daylight,'read_selected_calendar_window',forbidden)
    return SimpleNamespace(c=c,session=session,run=run,counts=counts,arguments=arguments,forbid_selection=forbid_selection,owner=owner,calendar=calendar)


def interrupt_before_preparation(case,monkeypatch):
    first=case.session()
    def stop(*a,**kw):raise Interrupted('after physical state')
    monkeypatch.setattr(first,'prepare',stop)
    with pytest.raises(Interrupted):case.run(first)
    assert read_head(case.c.store)[1]['phase']=='captured'
    return read_current(case.c.store)


def test_new_owner_recovers_original_capture_after_physical_commit(restart_case,monkeypatch):
    case=restart_case;physical=interrupt_before_preparation(case,monkeypatch)
    assert case.counts==dict(decoder=1,pv=0,load=0)
    original=read_head(case.c.store)[1]['input_retention'];case.forbid_selection()
    case.c.now[0]+=timedelta(seconds=2);fresh=case.session();result=case.run(fresh)
    assert result['independent_forecast_preparation']['status']=='published'
    assert case.counts==dict(decoder=2,pv=1,load=1)
    report=result['shared_execution_health']
    assert report['status']=='observed'
    assert report['references']['forecast_bundle_id']==result['forecast_bundle_id']
    assert report['opportunity']['numerical']['counts']['inference_attempts']>=2
    state=read_current(case.c.store)
    assert state['previous_state_id']==physical['state_id'] and state['generation_sequence']==physical['generation_sequence']+1
    assert fresh.prepared['input_retention']==original
    assert read_head(case.c.store)[1]['phase']=='prepared'
    from household.state_archive_catalog import capture
    assert capture(case.c.store)['internal_paths_closed'] is True


def test_recovery_confirms_current_physical_root_at_actual_retry_time(restart_case,monkeypatch):
    import household.state_confirmation as confirmation
    case=restart_case
    def refuse(*a,**kw):raise OSError('simulated marker write failure')
    with monkeypatch.context() as first:
        first.setattr(confirmation,'confirm_committed_state',refuse)
        physical=interrupt_before_preparation(case,first)
    marker_path=case.c.store/'state-emissions'/(physical['state_id']+'.json')
    assert not marker_path.exists()
    original=(case.c.store/'current.json').read_bytes()
    case.c.now[0]+=timedelta(seconds=2);retry_at=case.c.now[0].isoformat()
    # Stop before numerical preparation again so custody of this same source
    # root is tested independently of a later numerical publication.
    recovered=interrupt_before_preparation(case,monkeypatch)
    marker,confirmed=confirmation.read_confirmed_state(case.c.store,physical['state_id'],guard=lambda:None)
    assert confirmed==recovered==physical
    assert marker['confirmed_at']==retry_at
    assert (case.c.store/'current.json').read_bytes()==original
    assert case.counts==dict(decoder=2,pv=0,load=0)


def test_started_unknown_execution_is_never_recomputed(restart_case,monkeypatch):
    import household_ac_load_model as loads_model
    case=restart_case
    def stopped(*a,**kw):raise Interrupted('during load kernel')
    monkeypatch.setattr(loads_model,'project_load',stopped)
    with pytest.raises(Interrupted):case.run(case.session())
    head=read_head(case.c.store);before=(case.c.store/'current.json').read_bytes()
    assert head[1]['phase']=='preparing';case.forbid_selection()
    case.c.now[0]+=timedelta(seconds=2);result=case.run(case.session())
    assert result['independent_forecast_preparation']['status']=='failed_after_source_publication'
    assert result['production_states_written'] is False
    assert case.counts==dict(decoder=2,pv=0,load=0)
    assert read_head(case.c.store)==head and (case.c.store/'current.json').read_bytes()==before


def test_retained_outputs_survive_new_owner_without_any_inference(restart_case,monkeypatch):
    import household.state_publication as publication
    case=restart_case;replace=publication.os.replace
    def stop(source,target):
        if target.name=='current.json' and loads(source.read_bytes())['forecast'] is not None:raise Interrupted('after retained output')
        return replace(source,target)
    monkeypatch.setattr(publication.os,'replace',stop)
    with pytest.raises(Interrupted):case.run(case.session())
    head=read_head(case.c.store);assert head[1]['phase']=='prepared'
    candidate=loads((case.c.store/'objects'/(head[1]['candidate_state_id']+'.json')).read_bytes())
    counts=dict(case.counts);physical=read_current(case.c.store)
    monkeypatch.setattr(publication.os,'replace',replace);case.forbid_selection();case.c.now[0]+=timedelta(seconds=3)
    fresh=case.session();result=case.run(fresh)
    assert result['independent_forecast_preparation']['status']=='published'
    assert case.counts==dict(counts,decoder=counts['decoder']+1)
    assert result['models_executed'] is False
    observation=result['shared_execution_health']
    assert observation['status']=='observed'
    assert observation['references']['forecast_bundle_id']==result['forecast_bundle_id']
    assert observation['opportunity']['numerical']['counts']['inference_attempts']==0
    assert observation['opportunity']['numerical']['counts']['graph_calls']==0
    assert read_current(case.c.store)['previous_state_id']==physical['state_id']
    assert read_current(case.c.store)['forecast']['bundle_id']==head[1]['candidate_bundle_id']
    assert read_current(case.c.store)==candidate
    from household.state_advice_originals import read_confirmed_advice
    assert read_confirmed_advice(case.c.store,candidate['state_id'])[1]==candidate['advisories']
    assert fresh.prepared['prepared_at']<case.c.now[0].isoformat()
    before=(case.c.store/'current.json').read_bytes();again=case.run(case.session())
    assert again['status']=='independent_forecast_already_published' and again['models_executed'] is False
    assert (case.c.store/'current.json').read_bytes()==before


def test_exception_after_pointer_swap_is_coalesced_on_restart(restart_case,monkeypatch):
    import household.state_publication as publication
    case=restart_case;publish=publication.publish_household_state
    def stop(state,**kw):
        result=publish(state,**kw)
        if state['forecast'] is not None:raise Interrupted('after pointer swap')
        return result
    monkeypatch.setattr(publication,'publish_household_state',stop)
    with pytest.raises(Interrupted):case.run(case.session())
    before=(case.c.store/'current.json').read_bytes();counts=dict(case.counts);case.forbid_selection()
    result=case.run(case.session())
    assert result['status']=='independent_forecast_already_published' and case.counts==counts
    assert (case.c.store/'current.json').read_bytes()==before


@pytest.mark.parametrize('change',['profile','model','new_profile_pin'])
def test_cycle_freezes_model_selection(restart_case,monkeypatch,change):
    case=restart_case;physical=interrupt_before_preparation(case,monkeypatch);case.forbid_selection()
    retained=read_head(case.c.store)[1]['input_retention']
    path=case.owner.model_path if change=='model' else case.owner.path;path.write_bytes(path.read_bytes()+b'\n')
    if change=='new_profile_pin':case.arguments['profile_sha256']=sha256(path.read_bytes()).hexdigest()
    result=case.run(case.session())
    assert result['independent_forecast_inputs']['status']=='unavailable'
    assert read_head(case.c.store)[1]['input_retention']==retained
    assert read_current(case.c.store)==physical and case.counts['pv']==case.counts['load']==0


def test_late_model_cannot_mutate_issue(restart_case,monkeypatch):
    from weather_learning.production_pv_runtime import ComponentOwner
    case=restart_case
    physical=interrupt_before_preparation(case,monkeypatch)
    path=case.c.store/'objects'/(physical['state_id']+'.json')
    before=path.read_bytes()
    project=ComponentOwner.project
    def late(self,*args,**kwargs):
        output=project(self,*args,**kwargs)
        case.c.now[0]=case.c.origin+timedelta(seconds=86)
        return output
    case.forbid_selection()
    monkeypatch.setattr(ComponentOwner,'project',late)
    attempt=case.session()
    result=case.run(attempt)
    assert case.counts['pv']==1
    assert read_current(case.c.store)==physical
    assert path.read_bytes()==before
    assert attempt.prepared is None
    assert result is None or result.get('forecast_reissued') is not True


def test_deadline_does_not_publish_mixed_issue(restart_case,monkeypatch):
    case=restart_case;physical=interrupt_before_preparation(case,monkeypatch);case.forbid_selection()
    original_head=read_head(case.c.store)
    case.c.now[0]+=timedelta(seconds=85)
    assert case.run(case.session()) is None and read_current(case.c.store)==physical
    assert read_head(case.c.store)==original_head
    assert case.counts==dict(decoder=1,pv=0,load=0)


def test_newer_input_state_wins_over_original_opportunity(restart_case,monkeypatch):
    from copy import deepcopy
    case=restart_case;physical=interrupt_before_preparation(case,monkeypatch);case.forbid_selection()
    snapshot=deepcopy(physical['snapshot']);snapshot['operating_context']['original_snapshot_id']='f'*64
    snapshot['snapshot_id']=identity({k:v for k,v in snapshot.items() if k!='snapshot_id'})
    case.c.now[0]+=timedelta(seconds=1)
    newer=assemble_household_state(snapshot=snapshot,forecast=None,advisories=None,history={},applicability={},previous_state=physical,now=case.c.now[0].isoformat())
    publish_household_state(newer,store=case.c.store,expected_current_id=physical['state_id'],guard=lambda:None)
    head=read_head(case.c.store)
    assert case.run(case.session()) is None
    assert read_current(case.c.store)==newer and read_head(case.c.store)==head
    assert case.counts==dict(decoder=1,pv=0,load=0)


def test_missing_retained_output_cannot_trigger_recomputation(restart_case,monkeypatch):
    import household.state_publication as publication
    case=restart_case;replace=publication.os.replace
    def stop(src,dst):
        if dst.name=='current.json' and loads(src.read_bytes())['forecast'] is not None:raise Interrupted('before pointer')
        return replace(src,dst)
    monkeypatch.setattr(publication.os,'replace',stop)
    with pytest.raises(Interrupted):case.run(case.session())
    head=read_head(case.c.store);physical=read_current(case.c.store);counts=dict(case.counts)
    (case.c.store/'weather-blobs'/(head[1]['numerical_original']+'.json')).unlink()
    monkeypatch.setattr(publication.os,'replace',replace);case.forbid_selection()
    result=case.run(case.session())
    assert result['independent_forecast_inputs']['status']=='unavailable'
    assert case.counts==dict(counts,decoder=counts['decoder']+1) and read_current(case.c.store)==physical


def test_real_process_exit_and_new_interpreter_resume_without_inference(restart_case,tmp_path):
    import subprocess,sys,json
    case=restart_case;parameters=dict(case.arguments)
    parameters.pop('clock_now');parameters.pop('guard')
    parameters={k:str(v) if hasattr(v,'__fspath__') else v for k,v in parameters.items()}
    parameters.update(source=str(case.c.source),issue=case.c.origin.isoformat(),events=str(tmp_path/'child-events'),calendar=case.calendar)
    settings=tmp_path/'child-parameters.json';settings.write_text(json.dumps(parameters));settings.chmod(0o600)
    child=tmp_path/'restart-child.py';child.write_text(CHILD)
    first=subprocess.run([sys.executable,'-B',str(child),str(settings),'stop'],capture_output=True,text=True,timeout=30)
    assert first.returncode==73,first.stderr
    head=read_head(case.c.store);assert head[1]['phase']=='prepared'
    physical=read_current(case.c.store);assert physical['forecast'] is None
    second=subprocess.run([sys.executable,'-B',str(child),str(settings),'resume'],capture_output=True,text=True,timeout=30)
    assert second.returncode==0,second.stderr
    result=json.loads(second.stdout.strip().splitlines()[-1]);state=read_current(case.c.store)
    assert result['models_executed'] is False and result['production_states_written'] is True
    assert result['shared_execution_health']['opportunity']['numerical']['counts']['inference_attempts']==0
    assert result['shared_execution_health']['references']['state_id']==result['state_id']
    assert state['forecast']['bundle_id']==head[1]['candidate_bundle_id'] and state['previous_state_id']==physical['state_id']
    events=(tmp_path/'child-events').read_text().splitlines()
    assert events.count('decoder')==2 and events.count('load')==events.count('pv')==1


CHILD=r'''
import sys,json,os
from pathlib import Path
from datetime import datetime,timedelta
from household.codec import loads
from household.forecast_graph import ForecastOpportunity
from household.source_handoff_worker import ForecastIntakePreparation,consume
import household.source_handoff_worker as worker
import household.state_publication as publication
import household.weather_originals as custody
import household.power_snapshot as decoder
import household_ac_load_model as load
import weather_learning.production_pv_runtime as pv
import weather_learning.native_forecast as forcing
import site_daylight
settings=json.loads(Path(sys.argv[1]).read_text());mode=sys.argv[2]
origin=datetime.fromisoformat(settings.pop('issue'));source=Path(settings.pop('source'));events=Path(settings.pop('events'))
calendar=settings.pop('calendar')
now=[origin+timedelta(seconds=4) if mode=='resume' else origin-timedelta(seconds=1)]
from household.source_handoff import read
item=read(source);document=item['document']
def event(name):
 with events.open('a') as out:out.write(name+'\n')
real_signature=custody._input_blob_signature
def signature(path):
 row=real_signature(path);row[-2:]=[int((origin-timedelta(seconds=1)).timestamp()*1_000_000_000)]*2;return row
custody._input_blob_signature=signature
worker.verified_runtime=lambda *a,**kw:document['sources']['power_receipt']['runtime_manifest']
worker.verify_runtime_files=lambda *a,**kw:None
# Match the parent's explicit synthetic decoder boundary in the fresh process.
from types import SimpleNamespace
from test_household_source_runtime_custody import synthetic_decoder_boundary
synthetic_decoder_boundary(SimpleNamespace(setattr=setattr),worker)
decode=decoder.replay_power_snapshot
def replay(*a,**kw):event('decoder');return decode(*a,**kw)
decoder.replay_power_snapshot=replay
publish=publication.publish_household_state
def commit(state,**kw):
 result=publish(state,**kw)
 if state['forecast'] is None and now[0]<origin:now[0]=origin+timedelta(seconds=1)
 return result
publication.publish_household_state=commit
if mode=='stop':
 site_daylight.read_selected_calendar_window=lambda *a,**kw:calendar
 project=pv.ComponentOwner.project;demand=load.project_load
 def window(self,*a,**kw):event('pv');return project(self,*a,**kw)
 def ac(*a,**kw):event('load');return demand(*a,**kw)
 pv.ComponentOwner.project=window;load.project_load=ac
 replace=publication.os.replace
 def stop(src,dst):
  if dst.name=='current.json' and loads(src.read_bytes())['forecast'] is not None:os._exit(73)
  return replace(src,dst)
 publication.os.replace=stop
else:
 def forbidden(*a,**kw):raise AssertionError('inference or source selection after process restart')
 pv.ComponentOwner.project=forbidden;load.project_load=forbidden
 forcing.load_native_forecast=forbidden;site_daylight.read_selected_calendar_window=forbidden
clock=lambda:now[0]
session=ForecastIntakePreparation(publication_owner=ForecastOpportunity(clock=clock,guard=lambda:None),clock_now=clock)
arguments=dict(settings,clock_now=clock,guard=lambda:None)
result=consume(store=source,selected=settings['selected'],shared_state_store=settings['store'],producer_revision=settings['producer_revision'],
 maximum_store_bytes=settings['maximum_store_bytes'],history_store=None,project_openhab=False,clock_now=clock,guard=session.publication_owner.verify,
 capture_inputs=lambda item:session.capture(item,**arguments),preparation=session,publish_forecast=True)
print(json.dumps(result),flush=True)
'''
