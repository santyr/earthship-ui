#!/usr/bin/env python3
"""Bounded independent calibrated-storage scoring; original models stay intact."""
from pathlib import Path
from component_household_capacity import reader_entry_limit
from datetime import datetime,timedelta,timezone
from hashlib import sha256
from io import BytesIO
import argparse,gzip,json,os,time,traceback
from household.codec import canonical,loads,identity
from household.control_contracts import instant
from household_native_training import directory,save,effective_selection
from household_observation import _private_file
from household_ac_load_store import _immutable
from household_calibrated_energy import replay,MAX_BYTES as FORECAST_MAX
from household_calibrated_outcomes import seal_outcomes,summarize_score,validate_score,validate_sample,performance,_predictions,HORIZONS,MAX_BYTES
from household_solar_score import read_forecast as read_energy,unchanged as energy_unchanged
from household_profiled_score import read_forecast as read_profile,unchanged as profile_unchanged
from weather_learning.worker import collector_lock
from calibrated_score_runtime import producer_roots,select_source_root,model_operation

FORECAST_SUFFIX='.calibrated-energy-v1.json'
SCORE_SUFFIX='.calibrated-score-v1.json.gz'
SAMPLE_SUFFIX='.calibrated-sample-v1.json'


def sample_key(forecast):
    issue=instant(forecast['output']['issued_at']).replace(minute=0,second=0,microsecond=0)
    component=forecast.get('schema')=='earthship-household-calibrated-energy-receipt/v2'
    calibration=forecast['output']['calibration_model_sha256'] if component else json.loads(forecast['inputs']['calibration_raw'])['final_model']['model_sha256']
    return issue,calibration,forecast['output'].get('calibration_policy_sha256'),forecast['output'].get('procedure_sha256')


def resolve_originals(forecast,*,stages):
    if forecast.get('schema')=='earthship-household-calibrated-energy-receipt/v2':
        from component_household_receipt import expand_context
        context=forecast['inputs']['context']
        if Path(context['producer']['stage']) not in [Path(s) for s in stages]:raise ValueError('registered original component stage required')
        owned=expand_context(context)['owned_sources'];refs=context['original_references']
        return owned['energy'],owned['plan'],owned['profiled'],dict(energy_path=refs['energy']['path'],profiled_path=None if refs['profiled'] is None else refs['profiled']['path'])
    inputs=forecast['inputs'];pin=inputs['original_energy_document_sha256'];profile_pin=inputs['original_profiled_document_sha256']
    for stage in stages:
        evidence=Path(stage)/'evidence';path=evidence/(pin+'.household-energy-forecast-v1.json')
        if not path.exists():continue
        energy,plan,original=read_energy(path);energy_unchanged(original);profile=None;profile_path=None
        if profile_pin is not None:
            profile_path=evidence/(profile_pin+'.household-profiled-energy-v1.json')
            profile,other_energy,other_plan,profile_original=read_profile(profile_path);profile_unchanged(profile_original)
            if canonical(other_energy)!=canonical(energy) or canonical(other_plan)!=canonical(plan):raise ValueError('same-issue calibrated inputs required')
        if identity(energy)!=pin or plan['receipt_sha256']!=inputs['plan_receipt_sha256'] or profile_pin is not None and identity(profile)!=profile_pin:raise ValueError('original calibrated context differs')
        return energy,plan,profile,dict(energy_path=str(path),profiled_path=None if profile_path is None else str(profile_path))
    raise ValueError('retained calibrated forecast inputs unavailable')


def _forecast(path):
    from component_household_receipt import SUFFIX as COMPONENT_SUFFIX
    if path.name.endswith(COMPONENT_SUFFIX):
        from component_household_confirmation import read_confirmed_forecast
        return read_confirmed_forecast(path)
    raw=_private_file(path,FORECAST_MAX)[0];value=loads(raw)
    if path.name!=sha256(raw).hexdigest()+FORECAST_SUFFIX or value.get('receipt_sha256')!=identity({k:v for k,v in value.items() if k!='receipt_sha256'}):raise ValueError('original calibrated forecast differs')
    return value


def _inventory(store,*,now,guard):
    entries=[]
    entry_limit=reader_entry_limit('forecasts')
    with os.scandir(store) as stream:
        for i,entry in enumerate(stream):
            guard()
            if i>=entry_limit:raise ValueError('bounded calibrated forecast inventory required')
            if not entry.name.endswith(FORECAST_SUFFIX):continue
            if not entry.is_file(follow_symlinks=False):raise ValueError('regular original forecast required')
            entries.append((entry.stat(follow_symlinks=False).st_mtime_ns,Path(entry.path)))
    def descriptor(value):
        return dict(schema=value.get('schema'),sample_key=sample_key(value),document_sha256=identity(value))
    values=[]
    for _,path in sorted(entries,reverse=True)[:512]:
        guard();value=_forecast(path);issue=instant(value['output']['issued_at'])
        if now-timedelta(hours=36)<=issue<=now:values.append((issue,path,descriptor(value)))
        del value
    from component_household_confirmation import iter_confirmed_inventory
    for issue,path,value in iter_confirmed_inventory(store,now=now,guard=guard):
        values.append((issue,path,descriptor(value)))
        del value
    return sorted(values,key=lambda r:(r[0],r[2].get('schema')=='earthship-household-calibrated-energy-receipt/v2',str(r[1])))


def _inventory_forecast(entry):
    value=_forecast(entry[1])
    if identity(value)!=entry[2]['document_sha256']:
        raise ValueError('inventoried original calibrated forecast changed')
    return value


def _read_score(store,ref):
    raw=_private_file(store/(ref['score_file_sha256']+SCORE_SUFFIX),MAX_BYTES+65536)[0]
    if sha256(raw).hexdigest()!=ref['score_file_sha256']:raise ValueError('retained complete calibrated score differs')
    with gzip.GzipFile(fileobj=BytesIO(raw)) as stream:expanded=stream.read(MAX_BYTES+1)
    if len(expanded)>MAX_BYTES:raise ValueError('bounded expanded calibrated score required')
    return validate_score(loads(expanded))


def _read_sample(store,ref):
    raw=_private_file(store/(ref['sample_sha256']+SAMPLE_SUFFIX),32768)[0];value=validate_sample(loads(raw))
    if identity(value)!=ref['sample_sha256'] or value['score_file_sha256']!=ref['score_file_sha256']:raise ValueError('retained calibrated sample differs')
    # Check original complete file bytes without reparsing all past sensor rows.
    full=_private_file(store/(ref['score_file_sha256']+SCORE_SUFFIX),MAX_BYTES+65536)[0]
    if sha256(full).hexdigest()!=ref['score_file_sha256']:raise ValueError('sample complete original score differs')
    return value


def run(*,state,view,multiday_candidates=False,shared_state_store=None,receipt_selection=None,clock=lambda:datetime.now(timezone.utc)):
    if receipt_selection is not None and (shared_state_store is None or multiday_candidates is not True):
        raise ValueError('packed receipts require shared multiday scoring')
    if shared_state_store is not None:
        return _run_shared(state=state,view=view,shared_store=shared_state_store,multiday_candidates=multiday_candidates,clock=clock,receipt_selection=receipt_selection)
    from household_cycle_pressure import PublicationHeadroom
    from household_forecast_score import read_score_dispatch
    if type(multiday_candidates) is not bool:raise ValueError('explicit candidate outcome mode required')
    source_reads=0
    state=directory(state);store=directory(state/'outcomes');deadline=time.monotonic()+75;pressure=PublicationHeadroom()
    def guard():
        pressure.check()
        if time.monotonic()>deadline:raise TimeoutError('calibrated outcome deadline elapsed')
    with collector_lock(store/'worker.lock'):
        guard();now=clock();selection=effective_selection();dispatch=read_score_dispatch(Path(selection['stage']),deployment_sha256=selection['deployment_sha256'],guard=guard)
        stages=[Path(selection['stage']),*[Path(r['stage']) for r in dispatch['historical']]]
        inventory=_inventory(state/'forecasts',now=now,guard=guard)
        if not inventory:return dict(status='awaiting_calibrated_forecast',automatic_actuation=False)
        roots=producer_roots();latest=inventory[-1];latest_forecast=_inventory_forecast(latest)
        energy,plan,profile,_=resolve_originals(latest_forecast,stages=stages)
        origin=model_operation(producer_root=select_source_root(latest_forecast,roots),mode='origin',inputs=dict(forecast=latest_forecast,energy=energy,plan=plan,profiled=profile),state=store,deadline=deadline,guard=guard);guard()
        index_path=store/'index.json'
        try:index=loads(_private_file(index_path,1048576)[0])
        except FileNotFoundError:index=dict(schema='earthship-calibrated-outcome-index/v1',origins={})
        if set(index)!={'schema','origins'} or index['schema']!='earthship-calibrated-outcome-index/v1' or not isinstance(index['origins'],dict) or len(index['origins'])>512:raise ValueError('bounded owned calibrated origin index required')
        refs={k:r for k,r in index['origins'].items() if now-timedelta(days=7)<=instant(r['issued_at'])<=now}
        seen={(instant(r['issued_at']).replace(minute=0,second=0,microsecond=0),r['calibration_model_sha256'],r.get('calibration_policy_sha256'),r.get('procedure_sha256')) for r in refs.values()}
        for issue,path,descriptor in inventory:
            key=descriptor['sample_key'];calibration=key[1]
            if key in seen:continue
            guard();forecast=_inventory_forecast((issue,path,descriptor))
            energy,plan,profile,context=resolve_originals(forecast,stages=stages);metadata=_predictions(forecast,plan,profile);pin=identity(forecast)
            refs[pin]=dict(forecast_path=str(path),stage=str(Path(context['energy_path']).parents[1]),issued_at=issue.isoformat(),cohort_id=metadata['cohort_id'],
                calibration_model_sha256=calibration,calibration_policy_sha256=key[2],procedure_sha256=key[3],score_file_sha256=None,sample_sha256=None,retry_after=(issue+timedelta(hours=1,minutes=5)).isoformat())
            seen.add(key)
        if len(refs)>512:raise ValueError('bounded sampled calibrated origins required')
        due=[(instant(r['retry_after']),k,r) for k,r in refs.items() if r['retry_after'] is not None and instant(r['retry_after'])<=now]
        deferred=[];scored=None
        if due:
            _,pin,ref=min(due);forecast=_forecast(Path(ref['forecast_path']));energy,plan,profile,_=resolve_originals(forecast,stages=[ref['stage']]);metadata=_predictions(forecast,plan,profile)
            previous=None if ref['score_file_sha256'] is None else _read_score(store,ref)
            hours={} if previous is None else loads(canonical(previous['inputs']['hour_sources']));endpoints={} if previous is None else loads(canonical(previous['inputs']['endpoint_sources']))
            from household_capture import _connection
            from household_battery_source import fetch_endpoint
            from household_ac_load_window import capture_hour
            connect=_connection(str(Path.home()/'.config/hex/energy-power-reader.jdbc'),'energy_power_reader')
            def remaining():
                guard();left=min(12.,deadline-time.monotonic()-10.)
                if left<1:raise TimeoutError('calibrated source read opportunity elapsed')
                return left
            # At most one horizon/two fixed read-only source queries per run.
            for h in HORIZONS:
                key=str(h);target=instant(ref['issued_at'])+timedelta(hours=h);p=metadata['by_horizon'][key]
                if now<target+timedelta(minutes=5):continue
                need_hour=key not in hours and p['load_mean_ac_w'] is not None;need_endpoint=key not in endpoints and p['soc_predictions'] is not None
                if not (need_hour or need_endpoint):continue
                if need_hour:
                    source_reads+=1
                    try:hours[key]=capture_hour(connect=connect,start=target-timedelta(hours=1),end=target,clock=clock,remaining=remaining)
                    except Exception as error:deferred.append(type(error).__name__)
                if need_endpoint:
                    source_reads+=1
                    try:endpoints[key]=fetch_endpoint(lambda:connect(remaining=remaining),target_at=target,remaining=remaining,clock=clock)
                    except Exception as error:deferred.append(type(error).__name__)
                break
            guard();score=model_operation(producer_root=select_source_root(forecast,roots),mode='score',inputs=dict(forecast=forecast,energy=energy,plan=plan,profiled=profile,hour_sources=hours,endpoint_sources=endpoints,assessed_at=clock()),state=store,deadline=deadline,guard=guard);guard()
            file_pin,sample_pin=_retain_score_pair(state=state,store=store,score=score,clock=clock,guard=guard)
            pending=[]
            for h in HORIZONS:
                key=str(h);p=metadata['by_horizon'][key];target=instant(ref['issued_at'])+timedelta(hours=h,minutes=5)
                if (p['load_mean_ac_w'] is not None and key not in hours) or (p['soc_predictions'] is not None and key not in endpoints):pending.append(target)
            retry=None if not pending else max(min(pending),clock()+timedelta(minutes=15) if deferred else clock())
            ref.update(score_file_sha256=file_pin,sample_sha256=sample_pin,retry_after=None if retry is None else retry.isoformat());scored=ref['issued_at']
        samples=[]
        for ref in refs.values():
            guard()
            if ref['sample_sha256'] is not None:samples.append(_read_sample(store,ref))
        report=performance(samples,origin=origin,generated_at=clock());directory(Path(view).parent)
        try:old=loads(_private_file(view,32768)[0])
        except FileNotFoundError:old=None
        if old is not None and old.get('schema') not in ('earthship-household-calibrated-energy-performance/v1','earthship-household-calibrated-energy-performance/v2','earthship-household-calibrated-energy-performance/v3'):raise ValueError('calibrated report belongs to another producer')
        _publish_reporting(state=state,index_path=index_path,index=dict(schema=index['schema'],origins=refs),view=view,report=report,guard=guard)
        result=dict(status='calibrated_outcomes_published',sampled_origins=len(refs),scored_origin=scored,deferred_source_reasons=deferred,cohort_id=origin['cohort_id'],by_horizon=report['by_horizon'],automatic_actuation=False)
        if multiday_candidates:result['multiday_candidates']=_candidate_work(state=state,clock=clock,guard=guard,deadline=deadline,source_reads=source_reads)
        return result




def _retain_score_pair(*,state,store,score,clock,guard):
    """Admit immutable originals; keep verification after physical score retention."""
    from component_household_worker import capacity
    raw=canonical(score)
    if len(raw)>MAX_BYTES:raise ValueError('bounded retained calibrated score required')
    score=loads(raw);compressed=gzip.compress(raw,compresslevel=3,mtime=0);file_pin=sha256(compressed).hexdigest()
    guard();capacity(state,len(compressed)+32768+16384,guard=guard,write_buckets=('outcomes',));guard()
    path=store/(file_pin+SCORE_SUFFIX);_immutable(path,compressed)
    if _private_file(path,MAX_BYTES+65536)[0]!=compressed:raise ValueError('retained score readback differs')
    sample=summarize_score(score,verified_at=clock(),score_file_sha256=file_pin);sample_raw=canonical(sample);sample_pin=sha256(sample_raw).hexdigest()
    if len(sample_raw)>32768:raise ValueError('bounded retained calibrated sample required')
    guard();capacity(state,len(sample_raw)+16384,guard=guard,write_buckets=('outcomes',));guard()
    path=store/(sample_pin+SAMPLE_SUFFIX);_immutable(path,sample_raw)
    if _private_file(path,32768)[0]!=sample_raw:raise ValueError('retained sample readback differs')
    return file_pin,sample_pin


def _publish_reporting(*,state,index_path,index,view,report,guard):
    """Admit existing mutable checkpoints without extending their original clocks."""
    from component_household_worker import capacity
    index_raw=canonical(index);report_raw=canonical(report)
    if len(index_raw)>1048576 or len(report_raw)>32768:raise ValueError('bounded calibrated reporting checkpoints required')
    # Detach before callbacks: changing caller metadata cannot change admitted bytes.
    index=loads(index_raw);report=loads(report_raw)
    guard();capacity(state,2*(len(index_raw)+len(report_raw))+16384,guard=guard,write_buckets=('outcomes',));guard()
    save(index_path,index);save(view,report)
    if _private_file(index_path,1048576)[0]!=index_raw or _private_file(view,32768)[0]!=report_raw:raise ValueError('calibrated reporting readback differs')


SECOND_RETAINED_PASS_MIN_SECONDS=28


def _candidate_work(*,state,clock,guard,deadline,source_reads,shared_store=None,receipt_selection=None):
    if source_reads and shared_store is None:return {'status':'deferred_existing_source_window','source_queries':0,'automatic_actuation':False}
    elif deadline-time.monotonic()<25:return {'status':'deferred_existing_deadline','source_queries':0,'automatic_actuation':False}
    else:
        try:
            import sys
            from household.multiday_schedule import discover, run as schedule_candidates
            from household_capture import _connection
            from household_battery_source import fetch_endpoint
            from household_ac_load_window import capture_hour
            from household.energy_configuration_capture import collect_configuration
            from component_household_worker import capacity
            def candidate_remaining():
                guard();left=min(12.,deadline-time.monotonic()-10.)
                if left<1:raise TimeoutError('candidate source opportunity elapsed')
                return left
            scratch=directory(Path.home()/'.cache/earthship-multiday-outcomes')
            options = dict(owner_store=state,scratch=scratch,interpreter=sys.executable,clock_now=clock,
                guard=guard,remaining=candidate_remaining,reserve=lambda size:capacity(state,size,guard=guard,write_buckets=('outcomes','packages')),
                capture_hour=capture_hour,fetch_endpoint=fetch_endpoint,collect_configuration=collect_configuration)
            if receipt_selection is not None:
                from household.calibrated_receipt_selection import ReceiptSelection
                path,pin=receipt_selection
                candidate_remaining()
                options['receipt_selection']=ReceiptSelection(path,manifest_sha256=pin,owner_store=state)
                candidate_remaining()
            if shared_store is not None:
                from household.shared_energy_schedule import retained_source_packets
                def retained_packets(target):
                    return retained_source_packets(owner_store=state, shared_store=shared_store,
                                                   target=target, now=clock(), guard=guard)
                # All passes hold the same worker lock. The direct fallback
                # may discover new origins. Reuse only matching references at
                # a nondecreasing clock, and reopen any selected original.
                options['verified_pending'] = {}
                retained_options = dict(options, connect=None, retained_packets=retained_packets,
                                        scan_ready_retained=bool(source_reads))
                reused = schedule_candidates(**retained_options)
                if source_reads or reused['status'] != 'deferred_existing_source_window':
                    # Finish retained scoring first. The bounded discovery pass
                    # cannot acquire measurements or change its saved report.
                    try:
                        candidate_remaining()
                        reused['discovery'] = discover(owner_store=state, guard=candidate_remaining, reserve=options['reserve'],
                            receipt_selection=options.get('receipt_selection'))
                    except Exception as error:
                        reused['discovery'] = dict(status='deferred', reason=type(error).__name__)
                        return reused
                    if (reused['status'] == 'candidate_outcome_retained'
                            and deadline-time.monotonic() >= SECOND_RETAINED_PASS_MIN_SECONDS):
                        try:
                            guard()
                            reused['second_retained'] = schedule_candidates(**retained_options)
                        except Exception as error:
                            reused['second_retained'] = dict(status='deferred_candidate_outcome',
                                                             reason=type(error).__name__)
                    return reused
                if deadline-time.monotonic()<25:
                    return {'status':'deferred_existing_deadline','source_queries':0,'automatic_actuation':False}
            connect=_connection(str(Path.home()/'.config/hex/energy-power-reader.jdbc'),'energy_power_reader')
            return schedule_candidates(**options, connect=connect)
        except Exception as error:return {'status':'deferred_candidate_outcome','reason':type(error).__name__,'automatic_actuation':False}

def _confirmation_scan_guard(guard, deadline, *, monotonic=time.monotonic):
    """Check the deadline per entry and sample kernel state during read-only scans."""
    next_check = float('-inf')

    def check():
        nonlocal next_check
        now = monotonic()
        if now > deadline:
            raise TimeoutError('shared outcome deadline elapsed')
        if now >= next_check:
            guard()
            next_check = now + 0.05

    return check


def _run_shared(*,state,view,shared_store,multiday_candidates,clock,receipt_selection=None):
    from household.shared_energy_schedule import run as shared_schedule
    from household_cycle_pressure import PublicationHeadroom
    from component_household_worker import capacity
    from household_capture import _connection
    from household_battery_source import fetch_endpoint
    from household_ac_load_window import capture_hour
    if type(multiday_candidates) is not bool:raise ValueError('explicit candidate outcome mode required')
    deadline=time.monotonic()+75;pressure=PublicationHeadroom()
    def guard():
        pressure.check()
        if time.monotonic()>deadline:raise TimeoutError('shared outcome deadline elapsed')
    def remaining():
        guard();left=min(12.,deadline-time.monotonic()-10.)
        if left<1:raise TimeoutError('shared outcome source opportunity elapsed')
        return left
    connect=None
    def connection(**kwargs):
        nonlocal connect
        if connect is None:connect=_connection(str(Path.home()/'.config/hex/energy-power-reader.jdbc'),'energy_power_reader')
        return connect(**kwargs)
    result=shared_schedule(owner_store=state,view=view,shared_store=shared_store,clock_now=clock,guard=guard,
        scan_guard=_confirmation_scan_guard(guard, deadline),
        reserve=lambda size:capacity(state,size,guard=guard,write_buckets=('outcomes',)),
        hour_reader=lambda **kw:capture_hour(connect=connection,clock=clock,remaining=remaining,**kw),
        endpoint_reader=lambda **kw:fetch_endpoint(lambda:connection(remaining=remaining),remaining=remaining,clock=clock,**kw))
    if multiday_candidates:
        from household.calibrated_multiday_pack import retained_candidate_validations
        try:
            with collector_lock(state/'outcomes'/'worker.lock'), retained_candidate_validations():
                result['multiday_candidates'] = _candidate_work(
                    state=state, clock=clock, guard=guard, deadline=deadline,
                    source_reads=result['source_queries'], shared_store=shared_store, receipt_selection=receipt_selection)
        except BlockingIOError:
            result['multiday_candidates'] = dict(status='deferred_candidate_outcome',
                                                reason='BlockingIOError', automatic_actuation=False)
    return result


def main(argv=None):
    from household.packed_archive_rollover import add_publication_selection_arguments, selected_packed_read
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--state',type=Path,default=Path.home()/'.local/state/household-intel/calibrated-energy');p.add_argument('--view',type=Path,default=Path.home()/'.local/state/household-intel/calibrated-energy-performance.json');p.add_argument('--multiday-candidates',action='store_true');p.add_argument('--shared-state-store',type=Path)
    add_publication_selection_arguments(p)
    p.add_argument('--multiday-receipt-selection',type=Path)
    p.add_argument('--multiday-receipt-selection-sha256')
    a=p.parse_args(argv);os.umask(0o077)
    if (a.multiday_receipt_selection is None)!=(a.multiday_receipt_selection_sha256 is None):
        p.error('paired receipt selection path and digest required')
    receipt_selection=(a.multiday_receipt_selection,a.multiday_receipt_selection_sha256) if a.multiday_receipt_selection is not None else None
    if receipt_selection is not None and (a.shared_state_store is None or not a.multiday_candidates):
        p.error('packed receipts require shared multiday scoring')
    try:
        with selected_packed_read(a.shared_state_store,a.shared_archive_journal,intent_sha256=a.shared_archive_intent_sha256):
            result=run(state=a.state,view=a.view,multiday_candidates=a.multiday_candidates,shared_state_store=a.shared_state_store,receipt_selection=receipt_selection)
        save(a.state/'last-score-result.json',dict(result,checked_at=datetime.now(timezone.utc).isoformat()))
        print(json.dumps(result),flush=True);return 0
    except Exception as error:
        directory(a.state);save(a.state/'last-score-error.json',dict(at=datetime.now(timezone.utc).isoformat(),reason=type(error).__name__,traceback=traceback.format_exc()[-8192:]));print(json.dumps(dict(status='calibrated_outcomes_unavailable',reason=type(error).__name__,automatic_actuation=False)),flush=True);return 1

if __name__=='__main__':raise SystemExit(main())
