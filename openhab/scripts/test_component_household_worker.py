"""Publication truth, retained originals and bounded private preparation."""
from datetime import datetime,timezone,timedelta
from pathlib import Path
from hashlib import sha256
from types import SimpleNamespace
import pytest
import json
from household.codec import canonical,identity
from household_native_training import directory

ISSUE=datetime(2026,6,21,12,tzinfo=timezone.utc)

def output():
 return dict(issued_at=ISSUE.isoformat(),profiled_storage=dict(status='unavailable',reason='load_model_unavailable'),
  uncalibrated_profiled_storage=None,raw_potential_kwh=5.,calibrated_potential_kwh=4.,calibration_model_sha256='a'*64,
  calibration_policy_sha256='b'*64,calibration_sha256='c'*64,procedure_sha256='d'*64,baseline_rule='fixture_native_components',
  measurement_cohort_sha256='c'*64,calibration_scope='native_components_only',calibration_mode='experimental_production',source_support={'fixture':True},
  confidence='experimental_native_component_model',status='projected_provisional_calibrated_potential',reason=None)

@pytest.fixture
def cycle(tmp_path,monkeypatch):
 import component_household_worker as worker
 import household_cycle_pressure
 # Publication behavior is independent of a runner's cgroup. Resource-policy
 # refusals have their own lower-level tests and the real managed preview.
 monkeypatch.setattr(household_cycle_pressure,'PublicationHeadroom',lambda:SimpleNamespace(check=lambda:None))
 state=directory(tmp_path/'state');view=tmp_path/'view.json';profile=tmp_path/'profile.json';profile.write_bytes(b'{}');profile.chmod(0o600)
 energy=dict(receipt_sha256='e'*64,output={'array_pv':{'origin':ISSUE.isoformat()}})
 current=dict(energy=energy,plan={},profiled=None,energy_path=tmp_path/'energy',profiled_path=None,originals=(None,None,tmp_path/'plan',None))
 selected=dict(stage=str(tmp_path/'stage'),deployment_sha256='f'*64)
 monkeypatch.setattr(worker,'effective_selection',lambda:selected)
 monkeypatch.setattr(worker,'verify_stage',lambda *a,**k:None)
 monkeypatch.setattr(worker,'read_current_originals',lambda *a,**k:current)
 monkeypatch.setattr(worker,'unchanged_current',lambda value:None)
 monkeypatch.setattr(worker,'prepare_component_inputs',lambda **k:SimpleNamespace(to_dict=lambda:dict(prepared={'issued_at':ISSUE.isoformat(),'load_forecast':None,'load_model':None})))
 class Owner:
  def __init__(self,*a,**k):self.body={'calibration_sha256':'c'*64};self.raw=b'{}'
  def verify(self):return True
 monkeypatch.setattr(worker,'ComponentOwner',Owner)
 receipt=dict(schema='earthship-household-calibrated-energy-receipt/v2',issued=False,inputs=dict(source_freshness_basis='qualified_original_issue_with_85_second_publication_deadline',original_energy_receipt_sha256='e'*64,
   outcome_cohort_id='f'*64,assessed_at=(ISSUE+timedelta(seconds=30)).isoformat(),owner_profile={'bytes_sha256':sha256(b'{}').hexdigest()},context={'prepared':{'load_forecast':None,'load_model':None}}),
  output=output(),native_forecast={},runtime_manifest={},automatic_actuation=False)
 receipt['receipt_sha256']=identity(receipt)
 monkeypatch.setattr(worker,'seal',lambda *a,**k:receipt)
 args=dict(state=state,view=view,profile_path=profile,profile_sha256=sha256(b'{}').hexdigest(),observation_path=tmp_path/'observation',clock=lambda:ISSUE+timedelta(seconds=30),guard=lambda:None)
 return worker,args,receipt

def test_default_worker_is_private_and_retains_original_before_any_cache(cycle):
 worker,args,receipt=cycle;result=worker.run(**args)
 assert result['status']=='component_household_prepared' and result['production_states_written'] is False
 assert not args['view'].exists() and len(list((args['state']/'forecasts').glob('*.component-energy-v2.json')))==1
 assert not list((args['state']/'forecasts').glob('*.component-emission-v1.json'))


@pytest.mark.parametrize('flag',[True,1,None])
def test_independent_capture_requires_explicit_published_intake_owner(cycle,flag):
 worker,args,_=cycle
 with pytest.raises(ValueError,match='independent capture'):
  worker.run(**args,shared_independent_capture=flag)


@pytest.mark.parametrize('flag',[True,1,None])
def test_independent_preparation_requires_explicit_capture(cycle,flag):
 worker,args,_=cycle
 with pytest.raises(ValueError,match='independent prepar'):
  worker.run(**args,shared_independent_prepare=flag)


@pytest.mark.parametrize('flag',[True,1,None])
def test_common_raw_capture_requires_its_own_explicit_phase(cycle,flag):
 worker,args,_=cycle
 with pytest.raises(ValueError,match='common raw capture'):
  worker.run(**args,shared_common_capture=flag)


@pytest.mark.parametrize('refuse',[False,True])
def test_common_capture_uses_existing_worker_lock_and_skips_completed_predictions(cycle,monkeypatch,refuse):
 from household.weather_originals import _INPUT_READS,retained_input_reads
 assert _INPUT_READS.get() is None
 scopes=[]
 worker,args,_=cycle
 import household.source_handoff_worker as source
 import household.native_selection_reader as selected
 import household.source_handoff as handoff
 import household.forecast_opportunity as opportunities
 from contextlib import nullcontext
 import fcntl,os
 calls=[];selection=worker.effective_selection()
 class Reader:
  def __init__(self,*,expected):assert expected==selection
  def __enter__(self):calls.append('selection_open');return lambda:selection
  def __exit__(self,*a):calls.append('selection_closed')
 monkeypatch.setattr(selected,'NativeSelectionReader',Reader)
 def forbidden(*a,**kw):pytest.fail('common capture consumed completed native predictions or inferred')
 monkeypatch.setattr(worker,'read_current_originals',forbidden)
 monkeypatch.setattr(source,'consume',forbidden)
 def capture(**kw):
  with retained_input_reads():
   scopes.append(_INPUT_READS.get())
  kw['guard']();calls.append('raw_capture')
  assert kw['selected']==selection and kw['store']==args['state']/'shared'
  assert kw['handoff_store']==args['state']/'handoff'
  assert kw['conditioning_selection']==args['state']/'conditioning.json'
  assert kw['extended_pv'] is True
  assert (args['state']/'worker.lock').exists()
  fd=os.open(args['state']/'worker.lock',os.O_RDWR)
  try:
   with pytest.raises(BlockingIOError):fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
  finally:os.close(fd)
  return dict(status='common_forecast_inputs_captured',handoff_id='a'*64,models_executed=False,production_states_written=False)
 monkeypatch.setattr(source,'capture_common_opportunity',capture)
 monkeypatch.setattr(handoff,'read',lambda path:{'document':{'handoff_id':'a'*64}})
 monkeypatch.setattr(handoff,'lease',lambda item:nullcontext())
 def ready(**kw):
  kw['guard']();fd=os.open(args['state']/'worker.lock',os.O_RDWR)
  try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
  finally:os.close(fd)
  assert _INPUT_READS.get() is scopes[0]
  calls.append('capture_ready')
  if refuse:raise ValueError('input custody changed')
  return {'status':'ready'}
 monkeypatch.setattr(opportunities,'mark_capture_ready',ready)
 with pytest.raises(ValueError,match='input custody changed') if refuse else nullcontext():
  result=worker.run(**args,publish=True,shared_state_store=args['state']/'shared',shared_state_revision='b'*40,
  source_handoff_store=args['state']/'handoff',shared_independent_capture=True,shared_common_capture=True,
  shared_thermal_weather_selection=args['state']/'conditioning.json',shared_extended_pv=True)
 assert _INPUT_READS.get() is None
 if not refuse:assert result['status']=='common_forecast_inputs_captured'
 assert calls==['selection_open','raw_capture','capture_ready','selection_closed']
 assert not args['view'].exists()


def test_common_capture_cannot_share_an_invocation_with_numerical_preparation(cycle):
 worker,args,_=cycle
 with pytest.raises(ValueError,match='separate explicit preissue phase'):
  worker.run(**args,publish=True,shared_state_store=args['state']/'shared',shared_state_revision='b'*40,
   source_handoff_store=args['state']/'handoff',shared_independent_capture=True,shared_common_capture=True,
   shared_independent_prepare=True)


@pytest.mark.parametrize('flag',[True,1,None])
def test_common_numerical_mode_requires_explicit_separate_retained_input_phase(cycle,flag):
 worker,args,_=cycle
 with pytest.raises(ValueError,match='common numerical preparation'):
  worker.run(**args,shared_common_prepare=flag)


@pytest.mark.parametrize('phase',['missing','raw_only','different','ready','expired','claimed'])
@pytest.mark.parametrize('ack_failure',[None,'deadline','io','selection'])
def test_common_numerical_mode_never_falls_back_to_completed_native_predictions(cycle,monkeypatch,phase,ack_failure):
 worker,args,_=cycle
 import household.native_selection_reader as selected
 import household.forecast_opportunity as opportunities
 import household.source_handoff as handoff
 import household.source_handoff_worker as source
 elapsed=[0.]
 monkeypatch.setattr(worker,'time',SimpleNamespace(monotonic=lambda:elapsed[0]))
 selection=worker.effective_selection();calls=[]
 class Reader:
  def __init__(self,**kw):pass
  def __enter__(self):return lambda:selection
  def __exit__(self,*a):pass
 monkeypatch.setattr(selected,'NativeSelectionReader',Reader)
 document={'handoff_id':'a'*64,'producer':selection}
 ready=('b'*64,{'handoff_id':'c'*64 if phase=='different' else 'a'*64},SimpleNamespace(to_dict=lambda:{'handoff':document}))
 monkeypatch.setattr(opportunities,'read_capture_ready',lambda path:None if phase in ('missing','raw_only') else ready)
 def claimed(store,pin):
  assert phase=='claimed' and pin=='d'*64
  return ready
 monkeypatch.setattr(opportunities,'read_capture_checkpoint',claimed)
 def acknowledge(**kw):
  if phase in ('ready','expired','claimed') and ack_failure=='deadline':
   monkeypatch.setattr(worker.time,'monotonic',lambda:float('inf'))
  kw['guard']()
  if phase in ('ready','expired','claimed') and ack_failure in ('io','selection'):
   raise (OSError if ack_failure=='io' else ValueError)('private failure details must not be exposed')
  return {'status':'acknowledged'}
 monkeypatch.setattr(opportunities,'acknowledge_capture_ready',acknowledge)
 monkeypatch.setattr(handoff,'read',lambda path:None if phase=='missing' else {'document':document})
 monkeypatch.setattr(worker,'read_current_originals',lambda *a,**kw:pytest.fail('common numerical fallback read native predictions'))
 def consume(**kw):
  calls.append('consume');assert kw['preparation'].require_captured is True
  assert kw['preparation'].baseline_advice is True
  assert kw['preparation'].multiday_candidates is True
  # Only the numerical phase may share pure decoding. A failed attempt
  # must restore the decoder before any acknowledgement or next job.
  import household_score_report_reuse as reuse
  import weather_temperature_segmented_binding as binding
  original=binding._source_operation
  assert reuse._job_temperature_frame.get() is None
  from contextlib import nullcontext
  abort=phase=='expired'
  outcome=pytest.raises(RuntimeError,match='synthetic abort') if abort else nullcontext()
  with outcome:
   with kw['preparation']._numerical_scope():
    assert reuse._job_temperature_frame.get() is not None
    assert binding._source_operation is not original
    if abort:raise RuntimeError('synthetic abort')
  assert binding._source_operation is original
  assert reuse._job_temperature_frame.get() is None
  for seconds in (80.01,84.):
   elapsed[0]=seconds
   with pytest.raises(TimeoutError,match='publication opportunity elapsed'):kw['preparation'].publication_owner.guard()
   kw['delivery_guard']()
  elapsed[0]=84.01
  with pytest.raises(TimeoutError,match='publication opportunity elapsed'):kw['delivery_guard']()
  elapsed[0]=0.
  # A completed preparation can expire before observational delivery/ack.
  owner=kw['preparation'].publication_owner
  owner._verification_refusal=ValueError('original numerical opportunity expired')
  with pytest.raises(ValueError,match='original numerical opportunity expired'):kw['guard']()
  kw['delivery_guard']()
  with monkeypatch.context() as bounded:
   bounded.setattr(worker.time,'monotonic',lambda:float('inf'))
   with pytest.raises(TimeoutError,match='publication opportunity elapsed'):kw['delivery_guard']()
  kw['delivery_guard']()
  return None if phase=='expired' else dict(status='published_common',state_id='e'*64,
   production_states_written=True,independent_forecast_preparation=dict(
    status='failed_after_source_publication',forecast_published=False,reason='TimeoutError'))
 monkeypatch.setattr(source,'consume',consume)
 result=worker.run(**args,publish=True,shared_state_store=args['state']/'shared',shared_state_revision='b'*40,
  source_handoff_store=args['state']/'handoff',shared_independent_capture=True,shared_independent_prepare=True,shared_common_prepare=True,
  shared_common_request_checkpoint='d'*64 if phase=='claimed' else None,shared_baseline_advice=True,shared_multiday_candidates=True,shared_extended_pv=True)
 assert calls==(['consume'] if phase in ('ready','expired','claimed') else [])
 assert result['status']==('published_common' if phase in ('ready','claimed') else 'awaiting_fresh_common_capture' if phase=='expired' else 'awaiting_completed_common_capture')
 if phase in ('ready','expired','claimed') and ack_failure is not None:
  assert result['capture_dispatch']==dict(status='acknowledgement_failed',reason={'deadline':'TimeoutError','io':'OSError','selection':'ValueError'}[ack_failure])
 if phase in ('ready','claimed'):
  assert result['state_id']=='e'*64 and result['production_states_written'] is True
  assert result['independent_forecast_preparation']==dict(status='failed_after_source_publication',forecast_published=False,reason='TimeoutError')
 assert not args['view'].exists()


def test_optional_weather_cannot_absorb_a_shared_source_guard_refusal(cycle,monkeypatch,tmp_path):
 worker,args,_=cycle
 import household.cycle_weather as weather
 error=ValueError('shared source changed during optional weather');armed=[False];calls=[]
 def source_guard():
  if armed[0]:
   armed[0]=False;calls.append(1);raise error
 class Weather:
  def __init__(self,*a,**kw):
   armed[0]=True;kw['guard']()
 monkeypatch.setattr(weather,'CycleWeather',Weather)
 with pytest.raises(ValueError) as caught:
  worker.run(**(args|dict(guard=source_guard)),publish=True,shared_state_store=tmp_path/'shared',
      shared_state_revision='a'*40,shared_weather_config=tmp_path/'weather-config')
 assert caught.value is error and calls==[1]
 assert not args['view'].exists()
 assert not list((args['state']/'forecasts').glob('*.component-emission-v1.json'))

def test_confirmed_worker_publication_records_actual_cache_bytes_and_does_not_reissue(cycle):
 worker,args,receipt=cycle;result=worker.run(**args,publish=True)
 assert result['status']=='component_household_published' and result['production_retention_status']=='CONFIRMED'
 raw=args['view'].read_bytes();view=json.loads(raw)
 assert view['schema']=='earthship-household-calibrated-energy-observation/v4'
 assert view['procedure_sha256']=='d'*64 and view['confidence']=='experimental_native_component_model'
 emissions=list((args['state']/'forecasts').glob('*.component-emission-v1.json'));assert len(emissions)==1
 emission=__import__('json').loads(emissions[0].read_bytes())
 assert emission['view_bytes_sha256']==sha256(raw).hexdigest() and emission['published_at']==args['clock']().isoformat()
 assert emission['receipt_sha256']==receipt['receipt_sha256'] and emission['issued'] is True
 assert worker.run(**args,publish=True)['status']=='component_household_already_published'
 assert args['view'].read_bytes()==raw and len(list((args['state']/'forecasts').glob('*.component-emission-v1.json')))==1

def test_failed_emission_preserves_truth_that_cache_was_published(cycle,monkeypatch):
 worker,args,_=cycle;original=worker._immutable
 def fail(path,raw):
  if str(path).endswith('.component-emission-v1.json'):raise OSError('test retention failure')
  return original(path,raw)
 monkeypatch.setattr(worker,'_immutable',fail)
 result=worker.run(**args,publish=True)
 assert result['status']=='PUBLISHED' and result['production_states_written'] is True
 assert result['production_retention_status']=='FAILED_AFTER_PUBLICATION'
 assert args['view'].exists()

def test_uncertain_cache_readback_reports_unknown_instead_of_claiming_preservation(cycle,monkeypatch):
 worker,args,_=cycle;save=worker.save
 def uncertain(path,value):
  save(path,value)
  if Path(path)==args['view']:raise OSError('test readback uncertainty')
 monkeypatch.setattr(worker,'save',uncertain)
 result=worker.run(**args,publish=True)
 assert result['status']=='PUBLICATION_UNCERTAIN' and result['production_states_written'] is None
 assert result['production_retention_status']=='UNKNOWN_PARTIAL'
 assert args['view'].exists()

def test_capacity_or_changed_originals_refuse_before_public_cache(cycle,monkeypatch):
 worker,args,_=cycle
 def refuse(*a,**k):raise ValueError('originals changed')
 monkeypatch.setattr(worker,'unchanged_current',refuse)
 with pytest.raises(ValueError):worker.run(**args,publish=True)
 assert not args['view'].exists()

def test_expired_original_is_not_reissued_using_a_new_clock(cycle):
 worker,args,_=cycle;args['clock']=lambda:ISSUE+timedelta(seconds=86)
 result=worker.run(**args,publish=True)
 assert result['status']=='awaiting_fresh_origin' and not args['view'].exists()


def test_confirmed_inventory_requires_the_exact_emitted_view_and_original_receipt(cycle):
 from component_household_confirmation import read_confirmed_forecast,confirmed_inventory
 worker,args,receipt=cycle
 worker.run(**args,publish=True);store=args['state']/'forecasts'
 path=next(store.glob('*.component-energy-v2.json'))
 assert read_confirmed_forecast(path)==receipt
 assert len(confirmed_inventory(store,now=args['clock'](),guard=lambda:None))==1
 emission_path=next(store.glob('*.component-emission-v1.json'))
 emission=__import__('json').loads(emission_path.read_bytes())
 emission['view']['calibrated_potential_kwh']+=1
 emission['view_bytes_sha256']=sha256(canonical(emission['view'])).hexdigest()
 emission['emission_sha256']=identity({k:v for k,v in emission.items() if k!='emission_sha256'})
 raw=canonical(emission);emission_path.unlink()
 other=store/(sha256(raw).hexdigest()+'.component-emission-v1.json');other.write_bytes(raw);other.chmod(0o600)
 with pytest.raises(ValueError,match='view/clock/profile'):read_confirmed_forecast(path)


def test_emission_time_cannot_be_resealed_after_the_original_publication_deadline(cycle):
 from component_household_confirmation import confirmed_inventory
 worker,args,_=cycle;worker.run(**args,publish=True);store=args['state']/'forecasts'
 path=next(store.glob('*.component-emission-v1.json'));value=__import__('json').loads(path.read_bytes())
 value['published_at']=(ISSUE+timedelta(seconds=86)).isoformat()
 value['emission_sha256']=identity({k:v for k,v in value.items() if k!='emission_sha256'})
 raw=canonical(value);path.unlink();path=store/(sha256(raw).hexdigest()+'.component-emission-v1.json');path.write_bytes(raw);path.chmod(0o600)
 with pytest.raises(ValueError,match='view/clock/profile'):confirmed_inventory(store,now=ISSUE+timedelta(seconds=90),guard=lambda:None)


def test_cli_monitoring_failure_after_confirmed_publication_returns_nonzero_with_publication_truth(tmp_path,monkeypatch,capsys):
 import component_household_worker as worker
 published=dict(status='component_household_published',production_states_written=True,production_retention_status='CONFIRMED',automatic_actuation=False)
 monkeypatch.setattr(worker,'run',lambda **k:published)
 def fail(*a,**k):raise OSError('test monitor failure')
 monkeypatch.setattr(worker,'save',fail)
 import os
 previous_mask=os.umask(0o077)
 try:result=worker.main(['--state',str(tmp_path/'state'),'--profile',str(tmp_path/'profile'),'--profile-sha256','a'*64])
 finally:os.umask(previous_mask)
 assert result==1
 value=__import__('json').loads(capsys.readouterr().out)
 assert value['production_states_written'] is True and value['production_retention_status']=='CONFIRMED'
 assert value['status']=='PUBLISHED' and value['monitoring_status']=='FAILED_AFTER_PUBLICATION'


@pytest.mark.parametrize('policy,gib', [
 ('legacy-v1',2),
 ('expanded-4g-20k-20261107-v1',4),
 ('expanded-8g-32k-forecast20k-20261114-v1',8),
])
def test_full_archive_withholds_new_cache_without_deleting_originals(cycle,monkeypatch,policy,gib):
 monkeypatch.setenv('EARTHSHIP_CALIBRATED_ARCHIVE_POLICY',policy)
 worker,args,_=cycle;path=args['state']/'retained-original'
 import os
 fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
 try:os.ftruncate(fd,gib*1024**3)
 finally:os.close(fd)
 with pytest.raises(ValueError,match='capacity'):worker.run(**args,publish=True)
 assert not args['view'].exists() and path.stat().st_size==gib*1024**3


def test_disk_reserve_is_checked_before_any_public_cache(cycle,monkeypatch):
 worker,args,_=cycle
 monkeypatch.setattr(worker.shutil,'disk_usage',lambda *a:SimpleNamespace(free=32*1024**2))
 with pytest.raises(ValueError,match='disk reserve'):worker.run(**args,publish=True)
 assert not args['view'].exists()


def test_current_family_interpreter_follows_initial_and_daily_replacement_stage(cycle,tmp_path,monkeypatch):
 worker,args,_=cycle
 from weather_learning.retained_scenarios import PRODUCER_V2
 binary=tmp_path/'retained-python3.12';binary.write_bytes(b'explicit retained test interpreter');binary.chmod(0o500)
 ref=dict(path=str(binary),sha256=sha256(binary.read_bytes()).hexdigest())
 active=[dict(stage=str(tmp_path/'initial-stage'),deployment_sha256='a'*64)]
 contexts=[];family_checks=[];prepare=worker.prepare_component_inputs
 monkeypatch.setattr(worker,'effective_selection',lambda:dict(active[0]))
 def family(stage,*,deployment_sha256,guard):
  assert str(stage)==active[0]['stage'] and deployment_sha256==active[0]['deployment_sha256']
  family_checks.append((str(stage),deployment_sha256));guard();return ref
 monkeypatch.setattr(worker,'selected_interpreter',family,raising=False)
 def inputs(**kwargs):
  producer=kwargs['producer'];contexts.append(dict(producer))
  assert producer==dict(schema=PRODUCER_V2,**active[0],python_path=ref['path'],python_sha256=ref['sha256'])
  return prepare(**kwargs)
 monkeypatch.setattr(worker,'prepare_component_inputs',inputs)
 assert worker.run(**args)['status']=='component_household_prepared'
 active[0]=dict(stage=str(tmp_path/'daily-replacement-stage'),deployment_sha256='b'*64)
 assert worker.run(**args)['status']=='component_household_prepared'
 assert len(contexts)==len(family_checks)==2 and contexts[0]['stage']!=contexts[1]['stage']
 assert not args['view'].exists()


def test_explicit_original_producer_is_not_silently_retargeted_to_a_new_selection(cycle,tmp_path):
 worker,args,_=cycle
 from weather_learning.retained_scenarios import PRODUCER_SCHEMA
 original=dict(schema=PRODUCER_SCHEMA,stage=str(tmp_path/'original-stage'),deployment_sha256='c'*64)
 with pytest.raises(ValueError,match='current original household producer'):worker.run(**args,producer=original)
 assert not args['view'].exists()

@pytest.mark.parametrize('projection',['disabled','success','failure'])
def test_selected_worker_can_commit_one_shared_state_after_confirmed_emission(cycle,monkeypatch,tmp_path,projection):
 worker,args,receipt=cycle
 from household.state_fields import build_household_snapshot
 from household.state_publication import assemble_household_state,read_current
 import household.state_cycle as shared
 at=args['clock']().isoformat()
 snap=build_household_snapshot(observations=[],estimates=[],entity_registry={'epoch':'synthetic'},operating_context={},as_of=at,known_at=at,temporal_policy={'groups':{}},code_revision='a'*40,config_revision='b'*64)
 state=assemble_household_state(snapshot=snap,forecast=None,advisories=None,history={'event_count':0},applicability={},previous_state=None,now=at)
 calls=[]
 def assemble(**kw):
  if 'component' in kw:assert kw['component']==receipt
  assert kw['energy']['receipt_sha256']=='e'*64
  assert kw['history_directory']==tmp_path/'history'
  assert callable(kw['history_guard'])
  calls.append(kw)
  return assemble_household_state(snapshot=snap,forecast=None,advisories=None,history={'event_count':0},applicability={},previous_state=kw['previous_state'],now=at)
 monkeypatch.setattr(shared,'assemble_cycle_state',assemble)
 import household.state_publication as publication
 publish=publication.publish_household_state;budgets=[]
 def observed_publish(*a,**kw):
  budgets.append(kw['maximum_store_bytes']);return publish(*a,**kw)
 monkeypatch.setattr(publication,'publish_household_state',observed_publish)
 projection_calls=[]
 import household.state_projection_transport as transport
 def delivery(store,**kw):
  kw['guard']();committed=read_current(store);projection_calls.append(committed['state_id'])
  if projection=='failure':raise TimeoutError('synthetic delivery uncertainty')
  return dict(status='confirmed',state_id=committed['state_id'],automatic_actuation=False)
 monkeypatch.setattr(transport,'publish_committed_projection',delivery)
 target=tmp_path/'shared';result=worker.run(**args,publish=True,shared_state_store=target,shared_state_revision='a'*40,shared_state_max_bytes=2*1024**3,shared_history_store=tmp_path/'history',shared_openhab_projection=projection!='disabled')
 assert result['production_retention_status']=='CONFIRMED'
 if projection=='disabled':
  assert projection_calls==[] and 'openhab_projection' not in result['shared_state']
 else:
  assert projection_calls==[result['shared_state']['state_id']]
  assert result['shared_state']['openhab_projection']['status']==('confirmed' if projection=='success' else 'FAILED_AFTER_STATE_PUBLICATION')
  if projection=='failure':assert result['shared_state']['openhab_projection']['failure']['code']=='timeout'
 assert result['shared_state']['status']=='published'
 assert len(calls)==2 and read_current(target)['generation_sequence']==2
 assert read_current(target)['state_id']==result['shared_state']['state_id']
 assert budgets==[2*1024**3,2*1024**3]

def test_optional_shared_failure_does_not_relabel_confirmed_component_emission(cycle,monkeypatch,tmp_path):
 worker,args,_=cycle
 import household.state_cycle as shared
 def fail(**kw):raise ValueError('synthetic shared contract refusal')
 monkeypatch.setattr(shared,'assemble_cycle_state',fail)
 result=worker.run(**args,publish=True,shared_state_store=tmp_path/'shared',shared_state_revision='a'*40)
 assert result['production_retention_status']=='CONFIRMED'
 assert result['shared_state']['status']=='unavailable'


@pytest.mark.parametrize('mode',['success','prepare_failure','preparation_timeout','confirmation_failure'])
def test_shared_weather_is_prepared_once_and_failures_preserve_publication_truth(cycle,monkeypatch,tmp_path,mode):
 worker,args,_=cycle
 import household.cycle_weather as weather
 import household.weather_originals as originals
 import household.state_cycle as shared
 import household.state_publication as publication
 from household.state_fields import build_household_snapshot
 elapsed=[0.]
 if mode=='preparation_timeout':
  monkeypatch.setattr(worker,'time',SimpleNamespace(monotonic=lambda:elapsed[0]))
  args=dict(args,clock=lambda:ISSUE+timedelta(seconds=30+elapsed[0]))
 unavailable=mode in ('prepare_failure','preparation_timeout')
 at=args['clock']().isoformat();calls=[];assemblies=[]
 snap=build_household_snapshot(observations=[],estimates=[],entity_registry={'epoch':'synthetic'},operating_context={},as_of=at,
  known_at=at,temporal_policy={'groups':{}},code_revision='a'*40,config_revision='b'*64)
 class Weather:
  def __init__(self,*a,**kw):self.guard=kw['guard']
  def verify(self):pass
  def prepare(self,record,*,producer_revision):
   calls.append(producer_revision)
   if mode=='prepare_failure':raise ValueError('synthetic weather-only failure')
   if mode=='preparation_timeout':elapsed[0]=46.;self.guard()
   return {'weather_id':'c'*64},{'original_evidence':'synthetic_interface_fixture'}
 monkeypatch.setattr(weather,'CycleWeather',Weather)
 def assemble(**kw):
  assemblies.append(kw)
  return publication.assemble_household_state(snapshot=snap,forecast=None,advisories=None,history={},applicability={},previous_state=kw['previous_state'],now=kw['now'])
 monkeypatch.setattr(shared,'assemble_cycle_state',assemble)
 publish=publication.publish_household_state
 def publish_interface(*a,**kw):
  # Numerical custody itself is covered by the fitted-original transaction tests.
  assert ('weather_evidence' in kw)==(not unavailable);kw.pop('weather_evidence',None);return publish(*a,**kw)
 monkeypatch.setattr(publication,'publish_household_state',publish_interface)
 def confirm(*a,**kw):
  if mode=='confirmation_failure':raise OSError('synthetic post-publication retention failure')
  return {'emission_id':'d'*64}
 monkeypatch.setattr(originals,'confirm_weather_publication',confirm)
 result=worker.run(**args,publish=True,shared_state_store=tmp_path/'shared',shared_state_revision='a'*40,shared_weather_config=tmp_path/'weather-config')
 assert calls==['a'*40] and len(assemblies)==2
 assert args['view'].exists() and result['production_retention_status']=='CONFIRMED'
 assert result['shared_state']['status']=='published'
 assert assemblies[0]['weather_status']['available']==(not unavailable)
 if mode=='preparation_timeout':assert result['seconds']==46. and elapsed[0]<80
 if mode=='success':assert result['shared_state']['weather_retention_status']=='CONFIRMED'
 if mode=='confirmation_failure':assert result['shared_state']['weather_retention_status']=='FAILED_AFTER_PUBLICATION'


@pytest.mark.parametrize('health_mode',['available','busy','failure','disabled'])
def test_existing_result_owner_observes_archive_without_changing_publication_truth(monkeypatch,tmp_path,capsys,health_mode):
 import component_household_worker as worker
 import household.state_monitoring as monitoring
 calls=[];saved=[]
 original=dict(status='component_household_published',production_states_written=True,production_retention_status='CONFIRMED')
 monkeypatch.setattr(worker,'run',lambda **kwargs:dict(original))
 def inspect(store,**kwargs):
  calls.append((store,kwargs))
  if health_mode=='failure':raise OSError('synthetic unreadable archive')
  return dict(status='writer_active' if health_mode=='busy' else 'within_quota',sample_available=health_mode!='busy')
 monkeypatch.setattr(monitoring,'audit_state_archive',inspect)
 monkeypatch.setattr(worker,'save',lambda path,value:saved.append((path,value)))
 args=['--state',str(tmp_path/'state'),'--profile',str(tmp_path/'profile'),'--profile-sha256','a'*64]
 if health_mode!='disabled':args+=['--shared-state-store',str(tmp_path/'shared'),'--shared-state-max-bytes','123456']
 assert worker.main(args)==0
 result=__import__('json').loads(capsys.readouterr().out)
 assert all(result[k]==v for k,v in original.items())
 assert saved[0][0]==tmp_path/'state/last-result.json'
 if health_mode=='disabled':assert not calls and 'shared_archive_health' not in result
 else:
  assert len(calls)==1 and calls[0][1]['maximum_store_bytes']==123456
  assert calls[0][1]['summarize_buckets'] is True
  assert saved[0][1]['shared_archive_health']==result['shared_archive_health']
  assert result['shared_archive_health']['status']==('inspection_unavailable' if health_mode=='failure' else 'writer_active' if health_mode=='busy' else 'within_quota')


@pytest.mark.parametrize('confirmation_fails',[False,True])
def test_worker_reports_actual_advice_confirmation_separately(cycle,monkeypatch,tmp_path,confirmation_fails):
 worker,args,_=cycle
 from household.state_fields import build_household_snapshot
 from household.forecast_contracts import seal_bundle
 from household.state_publication import assemble_household_state,read_current
 from household.advisories import coordinate_advice
 import household.state_cycle as shared
 import household.weather_originals as archive
 at=args['clock']().isoformat()
 snap=build_household_snapshot(observations=[],estimates=[],entity_registry={'epoch':'synthetic'},operating_context={},as_of=at,known_at=at,
  temporal_policy={'groups':{}},code_revision='a'*40,config_revision='b'*64).to_dict()
 bundle=seal_bundle(dict(input_snapshot_id=snap['snapshot_id'],selection_id='b'*64,scenario_id='baseline',origin=ISSUE.isoformat(),
  computed_at=at,available_at=at,valid_until=(ISSUE+timedelta(minutes=15)).isoformat(),products=[],component_status={}))
 def assemble(**kw):
  previous=kw['previous_state']
  advice=coordinate_advice(snapshot=snap,forecast_bundle=bundle,policy=kw['advisory_policy'],candidate_scenarios=[],capability_registry={},
   previous_report=None if previous is None else previous['advisories'],now=kw['now'])
  return assemble_household_state(snapshot=snap,forecast=bundle,advisories=advice,history={},applicability={},previous_state=previous,now=kw['now'])
 monkeypatch.setattr(shared,'assemble_cycle_state',assemble)
 real=archive.retain_under_lock
 def retain(path,raw):
  if confirmation_fails and json.loads(raw).get('schema')=='earthship-confirmed-shared-advice/v1':raise OSError('synthetic post-publication marker failure')
  return real(path,raw)
 monkeypatch.setattr(archive,'retain_under_lock',retain)
 target=tmp_path/'shared'
 result=worker.run(**args,publish=True,shared_state_store=target,shared_state_revision='a'*40)
 assert result['production_retention_status']=='CONFIRMED' and args['view'].exists()
 assert result['shared_state']['status']=='published'
 assert read_current(target)['state_id']==result['shared_state']['state_id']
 assert result['shared_state']['advice_retention_status']==('FAILED_AFTER_PUBLICATION' if confirmation_fails else 'CONFIRMED')


def test_baseline_advice_flag_requires_explicit_boolean_and_common_owner(cycle):
 worker,args,_=cycle
 for value in ('yes',True):
  with pytest.raises(ValueError,match='common-owner'):
   worker.run(**args,publish=True,shared_baseline_advice=value)
 assert not args['view'].exists()


def test_projection_opt_in_requires_explicit_common_owner(cycle):
 worker,args,_=cycle
 for value in (True,'true',1):
  with pytest.raises(ValueError,match='projection selection'):
   worker.run(**args,shared_openhab_projection=value)


def test_extended_pv_opt_in_requires_explicit_common_owner(cycle):
 worker,args,_=cycle
 for value in (True,'true',1):
  with pytest.raises(ValueError,match='extended PV requires'):
   worker.run(**args,shared_extended_pv=value)
 assert not args['view'].exists()


def test_missing_extended_weather_keeps_prepared_near_term_receipt(cycle,tmp_path):
 worker,args,_=cycle
 base=worker.run(**args)
 extended=worker.run(**args,shared_state_store=tmp_path/'shared',shared_state_revision='a'*40,shared_extended_pv=True)
 assert extended['status']=='component_household_prepared'
 assert extended['receipt_sha256']==base['receipt_sha256']
 assert extended['extended_pv']==dict(available=False,reason='selected_extended_pv_unavailable')
 assert extended['production_states_written'] is False


def test_multiday_candidate_opt_in_requires_published_common_extended_pv(cycle,tmp_path):
 worker,args,_=cycle
 for value in (True,'true',1):
  with pytest.raises(ValueError,match='multiday candidates require'):
   worker.run(**args,shared_multiday_candidates=value)
 assert not args['view'].exists()


@pytest.mark.parametrize('failure',[False,True])
def test_optional_multiday_retention_follows_committed_state_without_selection(cycle,monkeypatch,tmp_path,failure):
 worker,args,_=cycle
 from household.state_fields import build_household_snapshot
 from household.state_publication import assemble_household_state,read_current
 import household.state_cycle as shared
 import household.multiday_receipt as multiday
 at=args['clock']().isoformat()
 snap=build_household_snapshot(observations=[],estimates=[],entity_registry={'epoch':'synthetic'},operating_context={},as_of=at,known_at=at,temporal_policy={'groups':{}},code_revision='a'*40,config_revision='b'*64)
 def assemble(**kw):
  return assemble_household_state(snapshot=snap,forecast=None,advisories=None,history={},applicability={},previous_state=kw['previous_state'],now=at)
 monkeypatch.setattr(shared,'assemble_cycle_state',assemble)
 target=tmp_path/'shared';calls=[]
 def prepare(**kw):
  kw['guard']();assert read_current(target)['state_id']==kw['state']['state_id'];calls.append(kw)
  if failure:raise ValueError('synthetic candidate unavailable')
  return {'fixture':True,'candidate':{'origin':at}}
 def retain(value,**kw):
  assert value=={'fixture':True,'candidate':{'origin':at}};kw['guard']();kw['reserve'](1024)
  return dict(candidate_id='c'*64,receipt_id='e'*64,retention_id='d'*64,available_at=at,available_while_fresh=True)
 monkeypatch.setattr(multiday,'prepare_from_cycle',prepare);monkeypatch.setattr(multiday,'retain',retain)
 result=worker.run(**args,publish=True,shared_state_store=target,shared_state_revision='a'*40,shared_extended_pv=True,shared_multiday_candidates=True)
 assert result['production_retention_status']=='CONFIRMED' and result['shared_state']['status']=='published'
 assert result['shared_state']['multiday_candidate']['status']==('unavailable' if failure else 'retained')
 assert result['shared_state']['multiday_candidate']['operationally_selected'] is False
 if not failure:
  assert result['shared_state']['multiday_candidate']['receipt_id']=='e'*64
  assert result['shared_state']['multiday_candidate']['origin']==at
 assert len(calls)==1 and read_current(target)['state_id']==result['shared_state']['state_id']


@pytest.mark.parametrize(('options','phase','status'),[
 (['--shared-observation-capture'],'observation-capture','observation_inputs_captured'),
 (['--shared-observation-request','c'*64],'observation-delivery','observation_published'),
])
def test_observation_receipts_preserve_forecast_and_other_phase(cycle,monkeypatch,capsys,options,phase,status):
 worker,args,_=cycle
 state=args['state']
 unaffected={state/'last-result.json':b'original forecast result',
     state/'last-error.json':b'original forecast error',
     state/'last-observation-capture-result.json':b'original capture',
     state/'last-observation-delivery-result.json':b'original delivery'}
 result_path=state/f'last-{phase}-result.json'
 unaffected.pop(result_path)
 for path,contents in unaffected.items():
  path.write_bytes(contents)
  path.chmod(0o600)
 outcome=dict(status=status,production_states_written=phase=='observation-delivery',
     models_executed=False,forecast_reissued=False,automatic_actuation=False)
 thermal_config=state/'score-owner.json' if phase=='observation-delivery' else None
 def invoked(**kwargs):
  assert kwargs['shared_outcome_thermal_config']==thermal_config
  return outcome
 monkeypatch.setattr(worker,'run',invoked)
 command=['--state',str(state),'--profile',str(args['profile_path']),
     '--profile-sha256',args['profile_sha256'],'--publish','--shared-observations',*options]
 if thermal_config is not None:command.extend(['--shared-outcome-thermal-config',str(thermal_config)])
 assert worker.main(command)==0
 assert json.loads(capsys.readouterr().out)==outcome
 saved=result_path.read_bytes()
 assert json.loads(saved)['status']==status
 def fail(**kwargs):raise ValueError('isolated observation failure')
 monkeypatch.setattr(worker,'run',fail)
 assert worker.main(command)==1
 assert json.loads(capsys.readouterr().out)['status']=='component_household_withheld'
 assert json.loads((state/f'last-{phase}-error.json').read_bytes())['reason']=='ValueError'
 assert result_path.read_bytes()==saved
 assert {path:path.read_bytes() for path in unaffected}==unaffected


def test_full_outcomes_do_not_block_new_forecast(cycle, monkeypatch):
 import os
 worker,args,_=cycle
 monkeypatch.setenv('EARTHSHIP_CALIBRATED_ARCHIVE_POLICY','expanded-8g-32k-forecast20k-20261114-v1')
 outcomes=directory(args['state']/'outcomes')
 retained=outcomes/'original'
 retained.write_bytes(b'preserve')
 retained.chmod(0o600)
 scan=os.scandir

 # Repeat one real metadata record to simulate the exact reader boundary.
 class Full:
  def __enter__(self):
   with scan(outcomes) as entries:
    return iter([next(entries)]*10000)
  def __exit__(self,*args):pass

 monkeypatch.setattr(os,'scandir',lambda path: Full() if path==outcomes else scan(path))
 with pytest.raises(ValueError,match='capacity'):
  worker.capacity(args['state'],1,guard=lambda:None)
 result=worker.run(**args,publish=True)
 assert result['production_retention_status']=='CONFIRMED'
 assert args['view'].exists() and retained.read_bytes()==b'preserve'
