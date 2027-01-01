#!/usr/bin/env python3
"""Replace calibrated household PV publication using the selected component fit."""
# Dispatch lifecycle metadata before importing any numerical worker modules.
import sys as _sys
if __name__=='__main__' and any(flag in _sys.argv[1:] for flag in ('--shared-dispatch-common-prepare','--shared-dispatch-observations')):
 import os as _os
 _sys.dont_write_bytecode=True
 _os.environ['PYTHONDONTWRITEBYTECODE']='1'
 if '--shared-dispatch-observations' in _sys.argv[1:]:
  from household.observation_dispatch import main as _dispatch_main
 else:
  from household.capture_dispatch import main as _dispatch_main
 raise SystemExit(_dispatch_main())

from pathlib import Path
from datetime import datetime,timedelta,timezone
from hashlib import sha256
from contextlib import ExitStack,contextmanager,nullcontext
import argparse,fcntl,json,os,stat,shutil,time,traceback,re
from household.codec import canonical,loads,identity
from household.state_storage import MAX_ARCHIVE_BYTES
from component_household_capacity import reader_entry_limit
from household.control_contracts import instant
from household_native_training import effective_selection,directory,save
from household_cycle_deploy import verify_stage
from household_native_family import selected_interpreter
from household_observation import _private_file
from household_ac_load_store import _immutable
from component_household_files import read_current_originals,unchanged_current
from component_household_receipt import seal,SUFFIX,MAX_BYTES
from weather_learning.retained_scenarios import prepare_component_inputs,producer_reference,PRODUCER_SCHEMA,PRODUCER_V2
from weather_learning.production_pv_runtime import ComponentOwner
from weather_learning.worker import collector_lock

EMISSION_SUFFIX='.component-emission-v1.json'

from component_household_capacity import capacity

MAX_RESULT_BYTES=16*1024  # Existing publication metadata reservation.
STATE_OWNER_LOCK='state-owner.lock'


class _StateOwnerExclusion:
 """Short owner exclusion; the original non-observation worker lock stays held."""
 def __init__(self,path):
  self.path=Path(path);self.fd=None;self.phase='closed';self.failure=None
 def __enter__(self):
  self.fd=os.open(self.path,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW|os.O_CLOEXEC|os.O_NONBLOCK,0o600)
  try:
   self._identity();fcntl.flock(self.fd,fcntl.LOCK_EX|fcntl.LOCK_NB);self.phase='held'
  except BaseException:
   os.close(self.fd);self.fd=None;raise
  return self
 def __exit__(self,*args):
  if self.fd is not None:os.close(self.fd);self.fd=None
  self.phase='closed'
 def _identity(self):
  meta=os.fstat(self.fd);named=self.path.stat(follow_symlinks=False)
  if (not stat.S_ISREG(meta.st_mode) or meta.st_uid!=os.getuid() or meta.st_mode&0o077
      or (meta.st_dev,meta.st_ino)!=(named.st_dev,named.st_ino)):
   raise ValueError('same private state owner lock required')
 def verify(self):
  if self.failure is not None:raise self.failure
  if self.phase not in ('held','numerical'):raise ValueError('active state owner exclusion required')
  self._identity()
 def require_held(self):
  self.verify()
  if self.phase!='held':raise ValueError('exclusive state owner phase required')
 @contextmanager
 def numerical(self,*,guard):
  self.require_held();guard();fcntl.flock(self.fd,fcntl.LOCK_UN);self.phase='numerical'
  try:yield
  finally:
   try:
    while True:
     guard();self._identity()
     try:fcntl.flock(self.fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
     except BlockingIOError:time.sleep(.05);continue
     self.phase='held';guard();self.require_held();break
   except BaseException as error:
    self.failure=error;self.phase='failed';raise

def curated(receipt,prepared,*,generated):
 out=receipt['output'];origin=instant(out['issued_at']);storage=out['profiled_storage'];available=storage['status']=='conditional_nominal_simulation'
 load=prepared['load_forecast'];model=prepared['load_model'];load_available=load is not None and load['status']=='projected'
 trajectory=[]
 if load_available:
  if model is None:raise ValueError('original learned-load model required')
  for i,row in enumerate(load['trajectory']):
   if available and (storage['trajectory'][i]['at']!=row['at'] or out['uncalibrated_profiled_storage']['trajectory'][i]['at']!=row['at']):
    raise ValueError('same original component/load storage targets required')
   trajectory.append(dict(at=row['at'],mean_ac_w=row['mean_ac_w'],minimum_support_days=row['minimum_support_days'],training_spread_ac_w=row['training_spread_mean_w'],
    calibrated_soc_pct=None if not available else storage['trajectory'][i]['nominal_soc_pct'],raw_soc_pct=None if not available else out['uncalibrated_profiled_storage']['trajectory'][i]['nominal_soc_pct']))
 view=dict(schema='earthship-household-calibrated-energy-observation/v4',generated_at=generated.isoformat(),issued_at=origin.isoformat(),
  valid_until=(origin+timedelta(minutes=15)).isoformat(),receipt_sha256=receipt['receipt_sha256'],
  original_energy_receipt_sha256=receipt['inputs'].get('original_energy_receipt_sha256'),
  calibration_model_sha256=out['calibration_model_sha256'],calibration_policy_sha256=out['calibration_policy_sha256'],
  calibration_sha256=out['calibration_sha256'],procedure_sha256=out['procedure_sha256'],baseline_rule=out['baseline_rule'],
  cohort_id=receipt['inputs']['outcome_cohort_id'],measurement_cohort_sha256=out['measurement_cohort_sha256'],
  calibration_scope=out['calibration_scope'],calibration_mode=out['calibration_mode'],source_support=out['source_support'],
  status=out['status'],reason=out['reason'],raw_potential_kwh=out['raw_potential_kwh'],calibrated_potential_kwh=out['calibrated_potential_kwh'],
  load_status='projected' if load_available else 'unavailable',load_model_sha256=None if not load_available else model['model_sha256'],
  load_trained_through=None if not load_available else model['trained_through'],load_training_cutoff=None if not load_available else model['training_cutoff'],
  load_total_ac_kwh=None if not load_available else load['total_ac_kwh'],profiled_storage_status=storage['status'],profiled_storage_reason=storage['reason'],
  profiled_captured_pv_kwh=None if not available else storage['modeled_captured_pv_kwh'],
  raw_profiled_captured_pv_kwh=None if not available else out['uncalibrated_profiled_storage']['modeled_captured_pv_kwh'],
  initial_soc_pct=None if not available else storage['initial_soc_pct'],nominal_bank_kwh=None if not available else storage['nominal_bank_kwh'],
  trajectory=trajectory,source_freshness_basis=receipt['inputs']['source_freshness_basis'],confidence='experimental_native_component_model',
  physical_calibration_qualified=False,automatic_actuation=False)
 view['view_sha256']=identity(view)
 if len(canonical(view))>32768:raise ValueError('bounded curated component household view required')
 return view

def _already_published(store,*,origin,profile_sha256,guard):
 entry_limit=reader_entry_limit('forecasts')
 with os.scandir(store) as entries:
  for i,entry in enumerate(entries):
   if i>=entry_limit:raise ValueError('bounded original household emission inventory required')
   if i%100==0:guard()
   if not entry.name.endswith(EMISSION_SUFFIX):continue
   raw=_private_file(Path(entry.path),32768)[0];value=loads(raw)
   if entry.name!=sha256(raw).hexdigest()+EMISSION_SUFFIX or value.get('schema')!='earthship-confirmed-component-household-emission/v1' or value.get('emission_sha256')!=identity({k:v for k,v in value.items() if k!='emission_sha256'}):
    raise ValueError('unchanged original household emission required')
   if value['issued_at']==origin.isoformat() and value['owner_profile_sha256']==profile_sha256:
    return value
 return None

class _CaptureStandby:
 """Allow one short pressure recheck sequence in the scheduled idle interval."""
 def __init__(self,*,clock,guard,pressure):
  self.clock=clock;self.guard=guard;self.pressure=pressure
  self.target=None;self.rechecks=0

 @contextmanager
 def idle_until(self,target):
  self.target=target
  try:yield
  finally:self.target=None

 def check(self,deadline):
  # Handle only the wait before the first query, inside the opportunity's
  # sticky guard. Never retry a failed acquisition, write or source check.
  available=self.target is not None and not self.rechecks
  while True:
   self.guard()
   try:
    self.pressure.check()
    return
   except ValueError as error:
    if not available or self.rechecks>=6 or self.pressure.previous is None:raise
    from household_forecast_score import _publication_resource_detail
    sample=_publication_resource_detail(error).get('memory_psi')
    if not sample or sample['category']!='full' or sample['limit_pct']!=1.:raise
    before=self.clock();tick=time.monotonic()
    if before+timedelta(seconds=1)>=self.target or tick+1>=deadline:raise
    self.rechecks+=1
    time.sleep(1)
    if not before<=self.clock()<self.target or not tick<=time.monotonic()<deadline:raise


def run(*,state,view,profile_path,profile_sha256,observation_path,producer=None,publish=False,shared_state_store=None,shared_state_revision=None,shared_state_max_bytes=16*1024**2,shared_history_store=None,shared_weather_config=None,shared_baseline_advice=False,shared_openhab_projection=False,shared_extended_pv=False,shared_multiday_candidates=False,multiday_receipt_selection=None,source_handoff_store=None,shared_independent_capture=False,shared_independent_prepare=False,shared_common_capture=False,shared_common_prepare=False,shared_common_request_checkpoint=None,shared_thermal_weather_selection=None,shared_observations=False,shared_observation_request=None,shared_observation_capture=False,shared_outcome_thermal_config=None,shared_glazing_sha256=None,clock=lambda:datetime.now(timezone.utc),guard=lambda:None):
 from household_cycle_pressure import PublicationHeadroom
 if type(shared_baseline_advice) is not bool or shared_baseline_advice and shared_state_store is None:raise ValueError('explicit common-owner baseline advice selection required')
 if type(shared_extended_pv) is not bool or shared_extended_pv and shared_state_store is None:raise ValueError('extended PV requires the common state owner')
 if type(shared_multiday_candidates) is not bool or shared_multiday_candidates and (not shared_extended_pv or not publish):raise ValueError('multiday candidates require published common extended PV')
 if multiday_receipt_selection is not None and (not shared_multiday_candidates or shared_state_store is None):raise ValueError('packed receipts require common multiday publication')
 if type(publish) is not bool:raise ValueError('explicit component publication mode required')
 if type(shared_openhab_projection) is not bool or shared_openhab_projection and shared_state_store is None:raise ValueError('explicit common-owner projection selection required')
 if shared_state_store is not None and (not isinstance(shared_state_revision,str) or re.fullmatch('[0-9a-f]{40}',shared_state_revision) is None):raise ValueError('explicit immutable shared-state source revision required')
 if type(shared_state_max_bytes) is not int or not 1<=shared_state_max_bytes<=MAX_ARCHIVE_BYTES:raise ValueError('bounded shared-state retention budget required')
 if shared_history_store is not None and shared_state_store is None:raise ValueError('history collection requires the selected shared-state owner')
 if shared_weather_config is not None and shared_state_store is None:raise ValueError('selected weather requires the common state owner')
 if source_handoff_store is not None and (not publish or shared_state_store is None):raise ValueError('source-only handoff requires the existing published shared-state owner')
 if type(shared_independent_capture) is not bool or shared_independent_capture and (not publish or shared_state_store is None or source_handoff_store is None):raise ValueError('independent capture requires the published common intake owner')
 if type(shared_independent_prepare) is not bool or shared_independent_prepare and not shared_independent_capture:raise ValueError('independent preparation requires pre-issue capture')
 if type(shared_common_capture) is not bool or shared_common_capture and (not shared_independent_capture or shared_independent_prepare):raise ValueError('common raw capture requires a separate explicit preissue phase')
 if type(shared_common_prepare) is not bool or shared_common_prepare and (not shared_independent_prepare or shared_common_capture):raise ValueError('common numerical preparation requires separate retained-input mode')
 if shared_glazing_sha256 is not None and (not shared_common_prepare or not isinstance(shared_glazing_sha256,str)
       or not re.fullmatch('[a-f0-9]{64}',shared_glazing_sha256)):
  raise ValueError('a glazing selection requires a common forecast and exact identity')
 if shared_common_request_checkpoint is not None and (not shared_common_prepare or not isinstance(shared_common_request_checkpoint,str) or re.fullmatch('[a-f0-9]{64}',shared_common_request_checkpoint) is None):raise ValueError('explicit original common request checkpoint required')
 if shared_thermal_weather_selection is not None and not shared_common_capture:raise ValueError('thermal weather selection requires common raw capture')
 if type(shared_observations) is not bool or shared_observations and (not publish or shared_state_store is None):raise ValueError('observation mode requires the explicit published shared-state owner')
 if shared_observation_request is not None and (not shared_observations or not isinstance(shared_observation_request,str) or re.fullmatch('[a-f0-9]{64}',shared_observation_request) is None):raise ValueError('explicit observation request identity and mode required')
 if type(shared_observation_capture) is not bool or shared_observation_capture and (not shared_observations or shared_observation_request is not None):raise ValueError('explicit separate observation capture mode required')
 if shared_outcome_thermal_config is not None and (not (shared_observations or shared_common_prepare) or shared_observation_capture or shared_history_store is None):raise ValueError('outcome attachment requires the selected publisher and its history owner')
 if shared_observations and (shared_independent_capture or shared_independent_prepare or shared_common_capture or shared_common_prepare or shared_common_request_checkpoint is not None or shared_thermal_weather_selection is not None or shared_extended_pv or shared_multiday_candidates):raise ValueError('observation mode requires a separate existing-worker invocation')
 state=directory(state);store=directory(state/'forecasts');started=time.monotonic();pressure=PublicationHeadroom()
 def read_retained_receipt(marker_path, marker_sha256, verify):
  from household.calibrated_receipt_selection import ReceiptSelection
  verify()
  path,pin=multiday_receipt_selection
  archive=ReceiptSelection(path,manifest_sha256=pin,owner_store=state)
  candidate=archive.read_candidate(state,marker_path,marker_sha256,verify)
  return None if candidate is None else canonical(candidate[1])
 retry_reader=None if multiday_receipt_selection is None else read_retained_receipt
 standby=_CaptureStandby(clock=clock,guard=guard,pressure=pressure) if shared_common_capture else None
 def operational_check(limit):
  if standby is None:
   guard();pressure.check()
  else:standby.check(started+limit)
  if time.monotonic()-started>limit:raise TimeoutError('component household publication opportunity elapsed')
 from household.forecast_graph import ForecastOpportunity
 def check():operational_check(80)
 publication_owner=ForecastOpportunity(clock=clock,guard=check)
 from household.state_monitoring import attach_worker_execution
 def observed(result):return attach_worker_execution(result,publication_owner)
 check=publication_owner.verify
 def selected_component_owner():
  result=ComponentOwner(profile_path,expected_sha256=profile_sha256,clock=clock,guard=check)
  result.numerical_cache=publication_owner.numerical_cache
  return result
 if shared_common_capture:
  from household.native_selection_reader import NativeSelectionReader
  from household.source_handoff_worker import capture_common_opportunity
  from household.source_handoff import read,lease
  from household.forecast_opportunity import mark_capture_ready
  selected=effective_selection();stage=Path(selected['stage'])
  from household.weather_originals import retained_input_reads
  # The signal and its readback re-open the just-retained checkpoint.
  # Share only pure decoding. Each access still verifies original bytes
  # and custody, including after release of the worker lock.
  with NativeSelectionReader(expected=selected) as read_selection,retained_input_reads():
   def source_guard():
    check()
    if read_selection()!=selected:raise ValueError('selected source-only owner changed')
   with collector_lock(state/'worker.lock'),collector_lock(state/STATE_OWNER_LOCK):
    source_guard();verify_stage(stage,expected_deployment_sha256=selected['deployment_sha256'])
    result=capture_common_opportunity(selected=selected,profile_path=profile_path,profile_sha256=profile_sha256,
        weather_config=shared_weather_config,conditioning_selection=shared_thermal_weather_selection,
        producer_revision=shared_state_revision,store=shared_state_store,handoff_store=source_handoff_store,
        maximum_store_bytes=shared_state_max_bytes,publication_owner=publication_owner,clock_now=clock,guard=source_guard,extended_pv=shared_extended_pv,
        standby=standby.idle_until)
   if standby.rechecks:result['standby_pressure_rechecks']=standby.rechecks
   # The complete checkpoint is durable and the actual worker lock is released
   # before any path activation can start the numerical invocation.
   if result['status'] in ('common_forecast_inputs_captured','common_forecast_inputs_already_captured'):
    item=read(source_handoff_store)
    if item is None or item['document']['handoff_id']!=result['handoff_id']:
     raise ValueError('same completed common capture required for dispatch')
    with lease(item):
     result['capture_dispatch']=mark_capture_ready(store=shared_state_store,document=item['document'],clock_now=clock,
         guard=source_guard,maximum_store_bytes=shared_state_max_bytes)
   return observed(result)
 if shared_observations:
  outcome_sources=None if shared_outcome_thermal_config is None else (state,shared_outcome_thermal_config)
  from household.native_selection_reader import NativeSelectionReader
  from household.observation_capture import capture_and_consume,resume_request,scheduled_observation_fits
  scheduled=shared_observation_capture or shared_observation_request is not None
  deferred=dict(status='observation_deferred_for_forecast',production_states_written=False,
      models_executed=False,forecast_reissued=False,automatic_actuation=False)
  if scheduled and not scheduled_observation_fits(clock()):return observed(deferred)
  selected=effective_selection();stage=Path(selected['stage'])
  with NativeSelectionReader(expected=selected) as read_selection:
   def observation_guard():
    check()
    if read_selection()!=selected:raise ValueError('selected observation owner changed')
   with collector_lock(state/STATE_OWNER_LOCK):
    observation_guard();verify_stage(stage,expected_deployment_sha256=selected['deployment_sha256'])
    if scheduled and not scheduled_observation_fits(clock()):return observed(deferred)
    if shared_observation_request is None:
     beginning=clock()-timedelta(seconds=time.monotonic()-started)
     result=capture_and_consume(selected=selected,store=shared_state_store,producer_revision=shared_state_revision,
         history_store=shared_history_store,baseline_advice=shared_baseline_advice,clock_now=clock,
         guard=observation_guard,maximum_store_bytes=shared_state_max_bytes,
         opportunity_started_at=beginning.isoformat(),opportunity_expires_at=(beginning+timedelta(seconds=80)).isoformat(),
         capture_only=shared_observation_capture,outcome_sources=outcome_sources)
    else:
     result=resume_request(selected=selected,store=shared_state_store,producer_revision=shared_state_revision,
         history_store=shared_history_store,baseline_advice=shared_baseline_advice,clock_now=clock,
         guard=observation_guard,maximum_store_bytes=shared_state_max_bytes,request_sha256=shared_observation_request,outcome_sources=outcome_sources)
    if shared_observation_request is not None:
     from household.observation_ready import acknowledge
     try:
      result['observation_dispatch']=acknowledge(store=shared_state_store,request_sha256=shared_observation_request,guard=observation_guard)
     except (OSError,ValueError,TimeoutError) as error:
      result['observation_dispatch']=dict(status='acknowledgement_failed',reason=type(error).__name__)
    if shared_openhab_projection and not shared_observation_capture:
     from household.state_projection_transport import attempt_committed_projection
     delivery=attempt_committed_projection(shared_state_store,guard=observation_guard,clock_now=lambda:clock().isoformat())
     result['shared_state']['openhab_projection']=delivery
   if shared_observation_capture:
    from household.observation_ready import mark_ready
    try:
     delivery=mark_ready(store=shared_state_store,request_sha256=result['observation_capture']['request_sha256'],
         clock_now=clock,guard=observation_guard,maximum_store_bytes=shared_state_max_bytes)
    except (OSError,ValueError,TimeoutError) as error:
     delivery=dict(status='readiness_failed',reason=type(error).__name__)
    result['observation_dispatch']=delivery
  return observed(result)
 owner_scope=_StateOwnerExclusion(state/STATE_OWNER_LOCK) if shared_common_prepare else collector_lock(state/STATE_OWNER_LOCK)
 with collector_lock(state/'worker.lock'),owner_scope as owner_exclusion:
  check();selected=effective_selection();stage=Path(selected['stage']);verify_stage(stage,expected_deployment_sha256=selected['deployment_sha256'])
  if source_handoff_store is not None:
   from household.source_handoff_worker import consume
   selection_context=nullcontext(effective_selection)
   input_scope=nullcontext()
   if shared_independent_prepare:
    from household.native_selection_reader import NativeSelectionReader
    selection_context=NativeSelectionReader(expected=selected)
   if shared_common_prepare:
    from household.weather_originals import retained_input_reads
    input_scope=retained_input_reads()
   # The claimed checkpoint and its consumer restore the same original
   # inputs. Share pure decoding across both reads, with custody rechecked.
   with selection_context as read_selection,input_scope:
    def delivery_guard():
     if shared_common_prepare:owner_exclusion.require_held()
     # Common dispatch allows 90 s. Leave six for reporting and exit.
     # Only delivery, retention and acknowledgement share this allowance.
     # Computation keeps its original guard and all source clocks still apply.
     operational_check(84 if shared_common_prepare else 80)
     if read_selection()!=selected:raise ValueError('selected source-only owner changed')
    def source_guard():
     if shared_common_prepare:owner_exclusion.verify()
     check()
     if read_selection()!=selected:raise ValueError('selected source-only owner changed')
    if shared_common_prepare:
     from household.forecast_opportunity import read_capture_ready,read_capture_checkpoint,acknowledge_capture_ready
     from household.source_handoff import read
     ready=(read_capture_ready(shared_state_store) if shared_common_request_checkpoint is None else
         read_capture_checkpoint(shared_state_store,shared_common_request_checkpoint))
     item=read(source_handoff_store)
     if (ready is None or item is None or ready[1]['handoff_id']!=item['document']['handoff_id'] or
         ready[2].to_dict()['handoff']['producer']!=selected):
      outcome=dict(status='awaiting_completed_common_capture',models_executed=False,production_states_written=False,automatic_actuation=False)
      if ready is not None:
       outcome['capture_dispatch']=acknowledge_capture_ready(store=shared_state_store,checkpoint_sha256=ready[0],guard=delivery_guard)
      return observed(outcome)
    @contextmanager
    def numerical_scope():
     from household_cycle import publication_temperature_reads
     # The worker lock spans this invocation. Reuse only pure decoding
     # while the source guard still checks the selected owner and deadline.
     with owner_exclusion.numerical(guard=source_guard),publication_temperature_reads(source_guard):
      yield
    capture_inputs=None;preparation=None
    sunlight={}
    binding=None
    if shared_glazing_sha256 is not None:
     from household.glazing_inputs import selected as select_glazing
     source_guard()
     glazing,binding=select_glazing(shared_glazing_sha256)
     source_guard()
     if glazing is not None:sunlight['solar_configuration']=glazing
    if shared_independent_capture:
     from household.source_handoff_worker import capture_selected_inputs,ForecastIntakePreparation
     if shared_independent_prepare:preparation=ForecastIntakePreparation(publication_owner=publication_owner,clock_now=clock,require_captured=shared_common_prepare,baseline_advice=shared_baseline_advice,
         extended_store=store,extended_reserve=lambda size:capacity(state,size+16384,write_buckets=('forecasts','packages'),guard=source_guard),multiday_candidates=shared_multiday_candidates,
         read_retained_receipt=retry_reader,
         multiday_reserve=lambda size,*,guard:capacity(state,size+16384,write_buckets=('forecasts','packages'),guard=guard),
         numerical_scope=numerical_scope if shared_common_prepare else None,
         publication_guard=None if not shared_common_prepare else owner_exclusion.require_held,**sunlight)
     def capture_inputs(item):
      capture=capture_selected_inputs if preparation is None else preparation.capture
      return capture(item,selected=selected,profile_path=profile_path,profile_sha256=profile_sha256,
          weather_config=shared_weather_config,producer_revision=shared_state_revision,store=shared_state_store,
          maximum_store_bytes=shared_state_max_bytes,clock_now=clock,guard=source_guard,extended_pv=shared_extended_pv)
    outcome_sources=None if shared_outcome_thermal_config is None else (state,shared_outcome_thermal_config)
    update=consume(store=source_handoff_store,selected=selected,shared_state_store=shared_state_store,
        producer_revision=shared_state_revision,maximum_store_bytes=shared_state_max_bytes,
        history_store=shared_history_store,project_openhab=shared_openhab_projection,clock_now=clock,guard=source_guard,delivery_guard=delivery_guard,replay_deadline=started+75,outcome_sources=outcome_sources,
        **({} if capture_inputs is None else dict(capture_inputs=capture_inputs)),
        **({} if preparation is None else dict(preparation=preparation,publish_forecast=True)))
    if shared_common_prepare:
     outcome=update if update is not None else dict(status='awaiting_fresh_common_capture',models_executed=False,production_states_written=False,automatic_actuation=False)
     try:
      outcome['capture_dispatch']=acknowledge_capture_ready(store=shared_state_store,checkpoint_sha256=ready[0],guard=delivery_guard)
     except (OSError,ValueError,TimeoutError) as error:
      # Dispatch cleanup cannot discard an already returned publication result.
      # Keep the guarded acknowledgement refused; do not renew its opportunity
      # or infer whether a signal still exists after the failed operation.
      outcome['capture_dispatch']=dict(status='acknowledgement_failed',reason=type(error).__name__)
     if binding is not None:outcome['glazing_inputs']=binding
     if shared_openhab_projection and outcome_sources is not None:
      try:
       from household.day_review_delivery import after_delivery
       status=after_delivery(outcome,outcome_sources,store=shared_state_store,started=started,clock_now=clock,
          guard=delivery_guard,reserve=lambda size,*,guard:capacity(state,size,guard=guard))
       if status is not None:outcome['day_review']=status
      except (OSError,TimeoutError,ValueError,TypeError,KeyError,ArithmeticError):
       # Retrospective scores cannot undo confirmation or block dispatch.
       outcome['day_review']='deferred'
     return observed(outcome)
   if update is not None:return observed(update)
  current=read_current_originals(stage,observation_path,guard=check)
  if current is None:return observed(dict(status='awaiting_original_energy_forecast',production_states_written=False,automatic_actuation=False))
  energy=current['energy'];origin=instant(energy['output']['array_pv']['origin'])
  if not origin<=clock()<=origin+timedelta(seconds=85):return observed(dict(status='awaiting_fresh_origin',production_states_written=False,automatic_actuation=False))
  publication_owner.bind(origin)
  if publish:
   previous=_already_published(store,origin=origin,profile_sha256=profile_sha256,guard=check)
   if previous is not None:return observed(dict(status='component_household_already_published',emission_sha256=previous['emission_sha256'],production_states_written=False,automatic_actuation=False))
  owner=None if shared_state_store is not None else selected_component_owner()
  if producer is None:
   producer=dict(schema=PRODUCER_SCHEMA,stage=str(stage),deployment_sha256=selected['deployment_sha256'])
   interpreter=selected_interpreter(stage,deployment_sha256=selected['deployment_sha256'],guard=check)
   if interpreter is not None:
    producer.update(schema=PRODUCER_V2,python_path=interpreter['path'],python_sha256=interpreter['sha256'])
  producer=producer_reference(producer)
  if producer['stage']!=str(stage) or producer['deployment_sha256']!=selected['deployment_sha256']:raise ValueError('current original household producer required')
  advisory_policy={'approved':False};advisory_context=None;policy_guard=lambda:None
  if shared_state_store is not None:
   from household.state_policy import read_effective_advice_policy_context
   try:advisory_policy,advisory_context,policy_guard=read_effective_advice_policy_context(Path(shared_state_store).parent/'shared-state-policy.json',thermal_preferences_path=Path(shared_state_store).parent/'advice-provisional-preferences.json',now=clock().isoformat())
   except (OSError,ValueError):advisory_policy={'approved':False,'reason':'policy_unavailable'}
  context=prepare_component_inputs(energy=energy,plan=current['plan'],profiled=current['profiled'],producer=producer,guard=check)
  weather_owner=None;weather_arguments={};custody_arguments={}
  if shared_weather_config is not None:
   from household.cycle_weather import CycleWeather
   weather_started=time.monotonic();preparing_weather=[True]
   def weather_guard():
    check()
    if clock()>origin+timedelta(seconds=85):raise TimeoutError('original weather publication opportunity elapsed')
    if preparing_weather[0] and time.monotonic()-weather_started>45:raise TimeoutError('optional weather preparation budget elapsed')
   try:
    unchanged_current(current)
    weather_owner=CycleWeather(shared_weather_config,guard=weather_guard,clock=clock)
    weather_view,evidence=weather_owner.prepare(current['plan'],producer_revision=shared_state_revision)
    unchanged_current(current)
    weather_arguments=dict(weather_view=weather_view,weather_status={'available':True,'reason':None})
    custody_arguments={'weather_evidence':evidence}
   except (OSError,ValueError,TimeoutError,KeyError,TypeError):
    weather_owner=None
    weather_arguments=dict(weather_status={'available':False,'reason':'selected_weather_preparation_unavailable'})
   finally:preparing_weather[0]=False
  check()  # Optional preparation cannot revive a refused shared opportunity.
  if shared_state_store is not None and publish:
   try:
    # Source closure is established before this partial issue. Weather/thermal and
    # current facts must not depend on successfully loading the PV correction.
    from household.state_cycle import assemble_cycle_state
    from household.state_publication import read_current,publish_household_state
    previous=read_current(shared_state_store)
    def partial_guard():
     unchanged_current(current);policy_guard();check()
     if weather_owner is not None:weather_owner.verify()
     if effective_selection()!=selected:raise ValueError('selected household owner changed')
    partial=assemble_cycle_state(record=current['plan'],energy=energy,profiled=current['profiled'],previous_state=previous,available_at=clock().isoformat(),component_required=True,producer_revision=shared_state_revision,history_directory=shared_history_store,history_guard=partial_guard,advisory_policy=advisory_policy,baseline_thermal_enabled=shared_baseline_advice,now=clock().isoformat(),**weather_arguments)
    publish_household_state(partial,store=shared_state_store,expected_current_id=None if previous is None else previous['state_id'],guard=partial_guard,maximum_store_bytes=shared_state_max_bytes,advice_context=advisory_context if partial['advisories'] is not None else None,advice_baseline_enabled=shared_baseline_advice,**custody_arguments)
    if weather_owner is not None:
     from household.weather_originals import confirm_weather_publication
     confirm_weather_publication(partial,store=shared_state_store,now=clock().isoformat(),guard=partial_guard,maximum_store_bytes=shared_state_max_bytes)
   except (OSError,ValueError,TimeoutError):
    pass  # Optional state failure cannot relabel or suppress the legacy emission.
  if owner is None:owner=selected_component_owner()
  # The source package is retained once per generation, not once per issue.
  capacity(state,len(canonical(context.to_dict()))+2*MAX_BYTES+16384,write_buckets=('forecasts',),guard=check)
  receipt=seal(context,owner=owner,original_paths=dict(energy=current['energy_path'],plan=current['originals'][2],profiled=current['profiled_path']),state=state,assessed_at=clock())
  encoded=canonical(receipt);target=store/(sha256(encoded).hexdigest()+SUFFIX)
  unchanged_current(current)
  if effective_selection()!=selected:raise ValueError('original household selector changed')
  owner.verify();check();capacity(state,len(encoded)+16384,write_buckets=('forecasts',),guard=check);_immutable(target,encoded)
  extension_arguments={};extended_guard=lambda:None
  if shared_extended_pv:
   extension_arguments={'extended_pv_status':{'available':False,'reason':'selected_extended_pv_unavailable'}}
   try:
    if weather_owner is None:raise ValueError('selected composite weather unavailable')
    from household.extended_pv_backbone import prepare as prepare_extended,SUFFIX as EXTENDED_SUFFIX,verify_originals as verify_extended_originals,encode as encode_extended
    from site_daylight import read_selected_calendar_window
    from zoneinfo import ZoneInfo
    day=origin.astimezone(ZoneInfo(receipt['native_forecast']['site']['timezone'])).date()
    dates=[(day+timedelta(days=i)).isoformat() for i in range(10)]
    calendar=read_selected_calendar_window(dates,clock(),expected_site={**{k:receipt['native_forecast']['site'][k] for k in ('latitude','longitude')},'altitude_m':None})
    extension=prepare_extended(receipt,component_path=target,owner=owner,calendar=calendar,weather_evidence=evidence,weather_view=weather_view,now=clock().isoformat(),store=store,reserve=lambda size:capacity(state,size+16384,write_buckets=('forecasts',),guard=check),guard=check)
    extended_raw=encode_extended(extension);capacity(state,len(extended_raw)+16384,write_buckets=('forecasts',),guard=check)
    _immutable(store/(sha256(extended_raw).hexdigest()+EXTENDED_SUFFIX),extended_raw)
    extension_arguments=dict(extended_pv=extension,extended_pv_status={'available':True,'reason':None})
    extended_guard=lambda:verify_extended_originals(extension)
   except (OSError,ValueError,KeyError,TypeError):
    owner.verify();check()  # Local missing support must not hide owner/resource refusal.
  result=dict(status='component_household_prepared',receipt_sha256=receipt['receipt_sha256'],production_states_written=False,
   calibration_sha256=owner.body['calibration_sha256'],automatic_actuation=False)
  if shared_extended_pv:
   result['extended_pv']=extension_arguments['extended_pv_status']
   if 'extended_pv' in extension_arguments:result['extended_pv_backbone']={k:extension['inputs'][k] for k in ('physics_key','backbone_reused')}
  if not publish:return observed(result)
  output=Path(view)
  if not output.is_absolute() or output.resolve()!=output:raise ValueError('resolved component household cache required')
  directory(output.parent)
  try:old=loads(_private_file(output,32768)[0])
  except FileNotFoundError:old=None
  if old is not None and old.get('schema') not in tuple('earthship-household-calibrated-energy-observation/v'+str(i) for i in range(1,5)):
   raise ValueError('household cache belongs to another producer')
  extended_guard();generated=clock()
  if not origin<=generated<=origin+timedelta(seconds=85):raise ValueError('original component household publication expired')
  payload=curated(receipt,context.to_dict()['prepared'],generated=generated);raw=canonical(payload)
  unchanged_current(current)
  if effective_selection()!=selected:raise ValueError('original household selector changed before publication')
  owner.verify();check();published=False
  try:
   save(output,payload)
   if _private_file(output,32768)[0]!=raw:raise ValueError('component household cache readback differs')
   published=True;completed=clock()
   if completed>origin+timedelta(seconds=85):raise ValueError('original component publication expired during cache write')
   unchanged_current(current)
   if effective_selection()!=selected:raise ValueError('original household selector changed during publication')
   owner.verify();extended_guard();check()
   emission=dict(schema='earthship-confirmed-component-household-emission/v1',issued=True,issued_at=origin.isoformat(),published_at=completed.isoformat(),
    receipt_sha256=receipt['receipt_sha256'],receipt_file_sha256=sha256(encoded).hexdigest(),owner_profile_sha256=profile_sha256,
    view_bytes_sha256=sha256(raw).hexdigest(),view=payload,automatic_actuation=False)
   emission['emission_sha256']=identity(emission);encoded_emission=canonical(emission)
   _immutable(store/(sha256(encoded_emission).hexdigest()+EMISSION_SUFFIX),encoded_emission)
  except Exception as error:
   return observed(dict(result,status='PUBLISHED' if published else 'PUBLICATION_UNCERTAIN',production_states_written=True if published else None,
    production_retention_status='FAILED_AFTER_PUBLICATION' if published else 'UNKNOWN_PARTIAL',reason=type(error).__name__))
  shared_status=None
  if shared_state_store is not None:
   try:
    from household.state_cycle import assemble_cycle_state
    from household.state_publication import read_current,publish_household_state
    previous=read_current(shared_state_store)
    def shared_guard():
     unchanged_current(current);policy_guard();owner.verify();extended_guard();check()
     if weather_owner is not None:weather_owner.verify()
     if effective_selection()!=selected:raise ValueError('selected household owner changed')
    shared=assemble_cycle_state(record=current['plan'],energy=energy,component=receipt,profiled=current['profiled'],previous_state=previous,producer_revision=shared_state_revision,history_directory=shared_history_store,history_guard=shared_guard,advisory_policy=advisory_policy,baseline_thermal_enabled=shared_baseline_advice,available_at=emission['published_at'],now=clock().isoformat(),**weather_arguments,**extension_arguments)
    publish_household_state(shared,store=shared_state_store,expected_current_id=None if previous is None else previous['state_id'],guard=shared_guard,maximum_store_bytes=shared_state_max_bytes,advice_context=advisory_context if shared['advisories'] is not None else None,advice_baseline_enabled=shared_baseline_advice,**custody_arguments)
    shared_status={'status':'published','state_id':shared['state_id']}
    if shared_multiday_candidates:
     try:
      from household.multiday_receipt import prepare_from_cycle,retain as retain_multiday
      candidate_receipt=prepare_from_cycle(state=shared,plan=current['plan'],profiled=current['profiled'],clock=clock,guard=shared_guard)
      marker=retain_multiday(candidate_receipt,store=state,clock=clock,reserve=lambda size:capacity(state,size,write_buckets=('forecasts','packages'),guard=check),guard=shared_guard,read_retained_receipt=retry_reader)
      shared_status['multiday_candidate']={'status':'retained','candidate_id':marker['candidate_id'],
       'receipt_id':marker['receipt_id'],'origin':candidate_receipt['candidate']['origin'],
       'retention_id':marker['retention_id'],'available_at':marker['available_at'],
       'available_while_fresh':marker['available_while_fresh'],'operationally_selected':False}
     except (OSError,ValueError,TimeoutError,KeyError,TypeError):
      shared_status['multiday_candidate']={'status':'unavailable','reason':'original_multiday_candidate_retention_refused','operationally_selected':False}
    if advisory_context is not None and shared['advisories'] is not None:
     try:
      from household.state_advice_originals import read_confirmed_advice
      marker,_=read_confirmed_advice(shared_state_store,shared['state_id'])
      shared_status.update(advice_retention_status='CONFIRMED',advice_confirmation_id=marker['confirmation_id'])
     except (OSError,ValueError,TimeoutError):shared_status.update(advice_retention_status='FAILED_AFTER_PUBLICATION')
    if weather_owner is not None:
     try:
      from household.weather_originals import confirm_weather_publication
      confirmed=confirm_weather_publication(shared,store=shared_state_store,now=clock().isoformat(),guard=shared_guard,maximum_store_bytes=shared_state_max_bytes)
      shared_status.update(weather_retention_status='CONFIRMED',weather_emission_id=confirmed['emission_id'])
     except (OSError,ValueError,TimeoutError):shared_status.update(weather_retention_status='FAILED_AFTER_PUBLICATION')
    if shared_openhab_projection:
     from household.state_projection_transport import attempt_committed_projection
     shared_status['openhab_projection']=attempt_committed_projection(
         shared_state_store,guard=shared_guard,clock_now=lambda:clock().isoformat())
   except (OSError,ValueError,TimeoutError):
    shared_status={'status':'unavailable','reason':'shared_state_publication_refused'}
  response=dict(result,status='component_household_published',production_states_written=True,production_retention_status='CONFIRMED',
   emission_sha256=emission['emission_sha256'],seconds=time.monotonic()-started)
  if shared_status is not None:response['shared_state']=shared_status
  return observed(response)

def main(argv=None):
 if '--shared-dispatch-observations' in (_sys.argv[1:] if argv is None else argv):
  from household.observation_dispatch import main as observation_dispatch_main
  return observation_dispatch_main(argv)
 if '--shared-dispatch-common-prepare' in (_sys.argv[1:] if argv is None else argv):
  from household.capture_dispatch import main as dispatch_main
  return dispatch_main(argv)
 from household.packed_archive_rollover import add_publication_selection_arguments, selected_packed_publication
 p=argparse.ArgumentParser(description=__doc__)
 add_publication_selection_arguments(p)
 p.add_argument('--shared-dispatch-attempt',help=argparse.SUPPRESS)
 p.add_argument('--shared-dispatch-common-prepare',action='store_true',help='claim common dispatch before the original resource admission')
 p.add_argument('--shared-dispatch-observations',action='store_true',help='claim observation readiness before the original resource admission')
 p.add_argument('--state',type=Path,default=Path.home()/'.local/state/household-intel/calibrated-energy')
 p.add_argument('--view',type=Path,default=Path.home()/'.local/state/household-intel/calibrated-energy-observation.json')
 p.add_argument('--observation',type=Path,default=Path.home()/'.local/state/household-intel/observation.json')
 p.add_argument('--profile',type=Path,required=True);p.add_argument('--profile-sha256',required=True);p.add_argument('--producer-reference',type=Path)
 p.add_argument('--publish',action='store_true');p.add_argument('--shared-state-store',type=Path);p.add_argument('--shared-state-revision');p.add_argument('--shared-state-max-bytes',type=int,default=16*1024**2);p.add_argument('--shared-history-store',type=Path);p.add_argument('--shared-weather-config',type=Path);p.add_argument('--shared-baseline-advice',action='store_true');p.add_argument('--shared-openhab-projection',action='store_true');p.add_argument('--shared-extended-pv',action='store_true');p.add_argument('--shared-multiday-candidates',action='store_true');p.add_argument('--source-handoff-store',type=Path);p.add_argument('--shared-independent-capture',action='store_true')
 p.add_argument('--multiday-receipt-selection',type=Path)
 p.add_argument('--multiday-receipt-selection-sha256')
 p.add_argument('--shared-outcome-thermal-config',type=Path,help='attach retained energy and thermal scores during observation delivery')
 p.add_argument('--shared-history-catalog',type=Path,help='explicit leased catalog for the selected history owner')
 p.add_argument('--shared-history-max-segments',type=int,help='maximum number of active and retained history ledgers')
 p.add_argument('--shared-history-membership-pack',type=Path,help='explicit history membership archive directory')
 p.add_argument('--shared-history-membership-sha256',help='exact archive manifest SHA-256')
 p.add_argument('--shared-glazing-sha256',help='opt in to read-only glass and sunlight products from this exact staged specification')
 p.add_argument('--shared-independent-prepare',action='store_true');p.add_argument('--shared-common-capture',action='store_true');p.add_argument('--shared-common-prepare',action='store_true');p.add_argument('--shared-common-request-checkpoint');p.add_argument('--shared-thermal-weather-selection',type=Path);p.add_argument('--shared-observations',action='store_true',help='acquire and publish physical observations through the existing shared owner without forecast inference');p.add_argument('--shared-observation-request',help='resume this exact retained observation request without acquiring new inputs');p.add_argument('--shared-observation-capture',action='store_true',help='retain observation inputs and signal separate existing-worker delivery');a=p.parse_args(argv);os.umask(0o077)
 if (a.multiday_receipt_selection is None)!=(a.multiday_receipt_selection_sha256 is None):
  p.error('paired receipt selection path and digest required')
 receipt_selection=(a.multiday_receipt_selection,a.multiday_receipt_selection_sha256) if a.multiday_receipt_selection is not None else None
 if receipt_selection is not None and (not a.shared_multiday_candidates or not a.publish or a.shared_state_store is None):
  p.error('packed receipts require common multiday publication')
 if (a.shared_history_membership_pack is None)!=(a.shared_history_membership_sha256 is None):
  p.error('paired history membership archive directory and digest required')
 if a.shared_history_membership_pack is not None and a.shared_history_catalog is None:
  p.error('packed membership requires the explicit history catalog')
 if a.shared_history_catalog is not None or a.shared_history_max_segments is not None:
  if (a.shared_history_catalog is None or a.shared_history_max_segments is None
      or a.shared_history_max_segments<1 or a.shared_history_store is not None
      or a.shared_state_store is None or not a.publish):
   p.error('catalog history requires publication, a shared state store and a positive segment bound instead of a flat ledger')
 # Observation wakeups share the state directory with the forecast writer.
 # Keep each phase's bounded monitoring record independent of publication.
 receipt_prefix='last'
 if a.shared_observations:
  receipt_prefix='last-observation-capture' if a.shared_observation_capture else 'last-observation-delivery'
 try:
  producer=None if a.producer_reference is None else loads(_private_file(a.producer_reference,32768)[0])
  with selected_packed_publication(a.shared_state_store,a.shared_archive_journal,intent_sha256=a.shared_archive_intent_sha256), ExitStack() as leases:
   history=a.shared_history_store
   if a.shared_history_catalog is not None:
    from household.state_history_catalog import catalog_history_writer
    membership_pack=None
    if a.shared_history_membership_pack is not None:
     from household.state_history_membership_pack import HistoryMembershipPack
     membership_pack=HistoryMembershipPack(a.shared_history_membership_pack,catalog=a.shared_history_catalog,
                                          manifest_sha256=a.shared_history_membership_sha256)
    history=leases.enter_context(catalog_history_writer(a.shared_history_catalog,
     max_segments=a.shared_history_max_segments,guard=lambda:None,membership_pack=membership_pack))
   result=run(state=a.state,view=a.view,profile_path=a.profile,profile_sha256=a.profile_sha256,observation_path=a.observation,producer=producer,publish=a.publish,shared_state_store=a.shared_state_store,shared_state_revision=a.shared_state_revision,shared_state_max_bytes=a.shared_state_max_bytes,shared_history_store=history,shared_weather_config=a.shared_weather_config,shared_baseline_advice=a.shared_baseline_advice,shared_openhab_projection=a.shared_openhab_projection,shared_extended_pv=a.shared_extended_pv,shared_multiday_candidates=a.shared_multiday_candidates,multiday_receipt_selection=receipt_selection,source_handoff_store=a.source_handoff_store,shared_independent_capture=a.shared_independent_capture,shared_independent_prepare=a.shared_independent_prepare,shared_common_capture=a.shared_common_capture,shared_common_prepare=a.shared_common_prepare,shared_common_request_checkpoint=a.shared_common_request_checkpoint,shared_thermal_weather_selection=a.shared_thermal_weather_selection,shared_observations=a.shared_observations,shared_observation_request=a.shared_observation_request,shared_observation_capture=a.shared_observation_capture,shared_outcome_thermal_config=a.shared_outcome_thermal_config,
      **({} if a.shared_glazing_sha256 is None else {'shared_glazing_sha256':a.shared_glazing_sha256}))
   # Add bounded observations to the existing result file, after publication.
   # Monitoring failure cannot erase or relabel a confirmed emission.
   if a.shared_state_store is not None:
    try:
     from household.state_monitoring import audit_state_archive
     archive_deadline=time.monotonic()+10
     def archive_guard():
      if time.monotonic()>=archive_deadline:raise TimeoutError('archive monitoring deadline')
     archive_health = audit_state_archive(
      a.shared_state_store, maximum_store_bytes=a.shared_state_max_bytes,
      now=datetime.now(timezone.utc).isoformat(), summarize_buckets=True,guard=archive_guard)
     result={**result,'shared_archive_health':archive_health}
    except TimeoutError:
     result={**result,'shared_archive_health':{'status':'inspection_unavailable','reason':'read_deadline','sample_available':False,'automatic_actuation':False}}
    except (OSError,ValueError):
     result={**result,'shared_archive_health':{'status':'inspection_unavailable','sample_available':False,'automatic_actuation':False}}
  try:
   from household.state_monitoring import worker_result_checkpoint
   checkpoint=worker_result_checkpoint(result,checked_at=datetime.now(timezone.utc).isoformat(),
    maximum_bytes=MAX_RESULT_BYTES)
   if a.shared_multiday_candidates and not a.shared_observations:
    from household.multiday_schedule import carry_hourly_offer
    checkpoint=carry_hourly_offer(a.state,checkpoint,maximum_bytes=MAX_RESULT_BYTES)
   if a.shared_common_prepare and a.shared_common_request_checkpoint and a.shared_dispatch_attempt:
    from household.capture_dispatch import tag_result
    checkpoint=tag_result(checkpoint,a.shared_dispatch_attempt,maximum_bytes=MAX_RESULT_BYTES)
   save(a.state/f'{receipt_prefix}-result.json',checkpoint)
  except Exception as error:
   result=dict(result,status='PUBLISHED' if result.get('production_states_written') is True else result['status'],
    monitoring_status='FAILED_AFTER_PUBLICATION' if result.get('production_states_written') is True else 'FAILED',monitoring_reason=type(error).__name__)
   print(json.dumps(result),flush=True);return 1
  print(json.dumps(result),flush=True)
  return 1 if result['status'] in ('PUBLISHED','PUBLICATION_UNCERTAIN') else 0
 except Exception as error:
  try:
   directory(a.state);save(a.state/f'{receipt_prefix}-error.json',dict(reason=type(error).__name__,traceback=traceback.format_exc()[-8192:]))
  except Exception:pass
  print(json.dumps(dict(status='component_household_withheld',reason=type(error).__name__,automatic_actuation=False)),flush=True);return 1

if __name__=='__main__':raise SystemExit(main())
