"""Existing daily scorer's selected-state population, with no PV inference."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from math import fsum
from pathlib import Path
import os
import sqlite3
import time
from household.codec import canonical, identity, loads
from household.state_storage import MAX_ARCHIVE_OBJECTS, MAX_DIRECTORY_OBJECTS
from household.state_fields import clock, DIGEST
from household.state_pv_scoring import (
    PVScoreUnavailable, read_confirmed_pv_scoring_inputs, read_confirmed_state_pv_scoring_inputs,
)
from household_observation import _private_file, _directory

POLICY=dict(schema='earthship-selected-pv-score-policy/v1',
    population='selected_array_dc_original_five_minute_power',
    selection='latest_confirmed_root_before_outcome_hour_without_outcome_selection',
    require_fresh_at_hour_start=True, maturity_minutes=5,
    outcome_scope='qualified_low_soc_charging_controller_input_proxy',
    baseline_available=False, automatic_actuation=False)
POLICY_ID=identity(POLICY)
SCHEMA='earthship-pv-prospective-hour-score/v5'


def choose_inputs(store, start, *, guard):
    """One latest actual root, never an older favorable or available fallback."""
    root=Path(store); directory=root/'weather-emissions'; _directory(root); _directory(root/'objects')
    best=None;count=0
    if directory.exists() or directory.is_symlink():
        _directory(directory)
        with os.scandir(directory) as entries:
            for n, entry in enumerate(entries):
                guard()
                count+=1
                if n>=MAX_DIRECTORY_OBJECTS or count>MAX_ARCHIVE_OBJECTS:raise ValueError('bounded original root confirmation inventory required')
                if not entry.name.endswith('.json'):continue
                pin=entry.name[:-5]
                if not DIGEST.fullmatch(pin):raise ValueError('fixed original emission filename required')
                original=_private_file(Path(entry.path),524288); m=loads(original[0])
                if (m.get('schema') not in ('earthship-confirmed-shared-weather-emission/v1','earthship-confirmed-shared-weather-emission/v2') or
                    m.get('emission_id')!=pin or identity({k:v for k,v in m.items() if k!='emission_id'})!=pin):
                    raise ValueError('original root confirmation identity differs')
                if m['schema']=='earthship-confirmed-shared-weather-emission/v1':continue
                published, confirmed=clock(m['root_published_at']),clock(m['confirmed_at'])
                if not published<=confirmed:raise ValueError('original root confirmation clocks differ')
                if confirmed>start:continue
                state_id=m['state_id']
                if not isinstance(state_id,str) or not DIGEST.fullmatch(state_id):raise ValueError('original selected state identity required')
                state_raw=_private_file(root/'objects'/(state_id+'.json'),524288)[0];state=loads(state_raw)
                if (state.get('state_id')!=state_id or sha256(state_raw).hexdigest()!=m['state_bytes_sha256'] or
                    type(state.get('generation_sequence')) is not int or state['generation_sequence']<1):
                    raise ValueError('original selected root generation differs')
                key=(state['generation_sequence'],published,confirmed,state_id,pin)
                if best is None or key>best[0]:best=(key,m,original,Path(entry.path),False)
    from household.state_confirmation import BUCKET,MAX_BYTES,validate_marker,read_confirmed_state
    directory=root/BUCKET
    if directory.exists() or directory.is_symlink():
        _directory(directory)
        with os.scandir(directory) as entries:
            for n,entry in enumerate(entries):
                guard()
                count+=1
                if n>=MAX_DIRECTORY_OBJECTS or count>MAX_ARCHIVE_OBJECTS:raise ValueError('bounded original root confirmation inventory required')
                if not entry.name.endswith('.json'):continue
                path=Path(entry.path);original=_private_file(path,MAX_BYTES);m=validate_marker(loads(original[0]))
                if entry.name!=m['state_id']+'.json':raise ValueError('original state confirmation filename differs')
                published,confirmed=clock(m['root_published_at']),clock(m['confirmed_at'])
                if confirmed>start:continue
                _,state=read_confirmed_state(root,m['state_id'],guard=guard)
                key=(state['generation_sequence'],published,confirmed,m['state_id'],m['confirmation_id'])
                if best is None or key>best[0]:best=(key,m,original,path,True)
    if best is None:return None
    _,m,original,path,generic=best
    try:
        inputs=(read_confirmed_state_pv_scoring_inputs(root,state_id=m['state_id'],confirmation_id=m['confirmation_id'],
            start=start.isoformat(),end=(start+timedelta(hours=1)).isoformat(),guard=guard) if generic else
            read_confirmed_pv_scoring_inputs(root,state_id=m['state_id'],emission_id=m['emission_id'],
            start=start.isoformat(),end=(start+timedelta(hours=1)).isoformat(),guard=guard))
    except PVScoreUnavailable:
        inputs = None
    if _private_file(path,524288)!=original:raise ValueError('selected original confirmation changed')
    # Scoring an old as-issued forecast after expiry is valid, but it cannot be
    # called the operationally selected forecast at a later, already-stale hour.
    if inputs is None or clock(inputs['original_valid_until'])<=start:return None
    return inputs


def score_hour(inputs, source, *, assessed_at):
    from weather_learning.energy_history import summarize_hour
    from daily_pv_monitor import bin_accounting
    if ((inputs.get('schema'),inputs.get('publication_custody')) not in (
            ('earthship-selected-pv-score-inputs/v1','existing_full_state_readback_weather_emission'),
            ('earthship-selected-pv-score-inputs/v2','domain_independent_full_state_readback')) or
        inputs.get('inputs_id')!=identity({k:v for k,v in inputs.items() if k!='inputs_id'}) or
        inputs.get('metric_population')!=POLICY['population'] or inputs.get('baseline_available') is not False or
        inputs.get('automatic_actuation') is not False):
        raise ValueError('original confirmed selected PV inputs required')
    for k in ('state_id','bundle_id','product_id','input_snapshot_id','publication_emission_id','inputs_id','model_id'):
        if not isinstance(inputs[k],str) or not DIGEST.fullmatch(inputs[k]):raise ValueError('original selected PV identities required')
    a,z=clock(source['start']),clock(source['end'])
    if (clock(inputs['start'])!=a or clock(inputs['end'])!=z or
        not clock(inputs['issued_at'])<=clock(inputs['published_at'])<=clock(inputs['publication_confirmed_at'])<=a or
        a>=clock(inputs['original_valid_until']) or
        not clock(source['received_at'])<=assessed_at or z+timedelta(minutes=5)>assessed_at):
        raise ValueError('original selected PV outcome clocks differ')
    steps=inputs['steps']
    if not isinstance(steps,list) or len(steps)!=12:raise ValueError('complete original selected PV bins required')
    bins=summarize_hour(source); pairs=[]
    for i,(step,b) in enumerate(zip(steps,bins)):
        if (clock(step['start'])!=a+timedelta(minutes=i*5) or clock(step['end'])!=a+timedelta(minutes=(i+1)*5) or
            type(step['potential_w']) not in (int,float) or not 0<=step['potential_w']<=30000):
            raise ValueError('finite aligned original selected PV bins required')
        if not b['potential_proxy_eligible']:continue
        field=b['fields']['pv.input_power_w'];seconds=field['covered_seconds']
        pairs.append(dict(start=b['start'],end=b['end'],covered_seconds=seconds,
            observed_input_w=field['positive_kwh']*3600000/seconds,
            baseline_w=None,candidate_w=step['potential_w'],calibration_applied=False))
    weight=fsum(r['covered_seconds'] for r in pairs)
    result=dict(schema=SCHEMA,status='scored' if pairs else 'awaiting_eligible_evidence',
        assessed_at=assessed_at.isoformat(),window_start=source['start'],window_end=source['end'],
        forecast_issued_at=inputs['issued_at'],forecast_published_at=inputs['publication_confirmed_at'],
        forecast_receipt_sha256=inputs['inputs_id'],forecast_emission_sha256=inputs['publication_emission_id'],
        model_sha256=inputs['model_id'],power_source_sha256=source['source_sha256'],
        selected_state_id=inputs['state_id'],selected_bundle_id=inputs['bundle_id'],selected_product_id=inputs['product_id'],
        calibration_policy_sha256=None,selected_score_policy_sha256=POLICY_ID,
        measurement_cohort_sha256=identity(dict(policy=source['policy_raw'],bank_start=source['bank_start'])),
        metric_population=POLICY['population'],target_timezone='America/Denver',
        baseline_available=False,eligible_bins=len(pairs),adjusted_bins=0,missing_forecast_bins=0,
        covered_seconds=weight,baseline_mae_w=None,
        candidate_mae_w=None if not weight else fsum(abs(r['candidate_w']-r['observed_input_w'])*r['covered_seconds'] for r in pairs)/weight,
        pairs=pairs,bin_accounting=bin_accounting(bins),outcome_scope=POLICY['outcome_scope'],
        metric_basis='covered_duration_weighted_absolute_power_error',prospective_score=True,
        physical_calibration_qualified=False,automatic_actuation=False)
    return {**result,'score_sha256':identity(result)}


def runtime_sources():
    import earthship_energy.power_evidence as companion
    root=Path(__file__).resolve().parent
    names=('daily_pv_monitor.py','daily_pv_shared_score.py','daily_pv_performance.py',
        'weather_learning/contracts.py','weather_learning/energy_history.py','weather_learning/worker.py',
        'weather_learning/component_pv_scoring.py','weather_source_files.py','household_pv_window.py',
        'household_capture.py','household_native_training.py','household_observation.py','household_cycle_pressure.py',
        'household/codec.py','household/control_contracts.py','household/evidence.py','household/snapshot.py',
        'household/state_fields.py','household/state_contracts.py','household/forecast_contracts.py',
        'household/forecast_views.py','household/state_calendar_pv.py','household/state_pv_scoring.py','household/state_confirmation.py',
        'household/weather_view.py','household/weather_production_view.py',
        'household/state_publication.py','household/state_storage.py','household/weather_originals.py')
    sources={name:root/name for name in names}
    sources.update({'companion/'+name:Path(companion.__file__).parent/name for name in
        ('power_evidence.py','power_intervals.py','bms_evidence.py','ac_evidence.py')})
    return sources


def _reserve(state, *, guard):
    """Bound existing originals and reserve this run without deleting history."""
    import stat, shutil
    count=used=0; pending=[state]
    while pending:
        parent=pending.pop();_directory(parent)
        with os.scandir(parent) as entries:
            for entry in entries:
                guard();count+=1
                if count>16384-64:raise ValueError('PV score archive object budget exhausted')
                info=entry.stat(follow_symlinks=False)
                if stat.S_ISDIR(info.st_mode):pending.append(Path(entry.path))
                elif stat.S_ISREG(info.st_mode) and info.st_uid==os.getuid() and info.st_nlink==1:
                    used+=info.st_size
                else:raise ValueError('original PV score archive shape differs')
    reserve=20*1024**2
    if used+reserve>2*1024**3 or shutil.disk_usage(state).free<reserve+32*1024**2:
        raise ValueError('PV score archive byte or disk budget exhausted')


def verify_retained_score(state, score, *, now, guard):
    """Recheck immutable inputs, power and source bytes before an already-score receipt."""
    import gzip
    from daily_pv_performance import _score
    from weather_learning.energy_history import validate_source
    _score(score,now);root=Path(state)
    inputs=loads(_private_file(root/'selected-inputs'/(score['forecast_receipt_sha256']+'.json'),524288)[0])
    power_path=root/'originals'/(clock(score['window_start']).strftime('%Y%m%dT%H')+'.energy.json.gz')
    raw=_private_file(power_path,16*1024**2)[0]
    if sha256(raw).hexdigest()!=score['original_file_sha256']:raise ValueError('original selected power file differs')
    from io import BytesIO
    with gzip.GzipFile(fileobj=BytesIO(raw)) as stream:expanded=stream.read(16*1024**2+1)
    if len(expanded)>16*1024**2:raise ValueError('bounded original selected power required')
    source=validate_source(loads(expanded))
    expected=score_hour(inputs,source,assessed_at=clock(score['assessed_at']))
    if any(score[k]!=v for k,v in expected.items() if k!='score_sha256'):
        raise ValueError('retained selected PV score does not reproduce original inputs')
    for pin in score['runtime_manifest'].values():
        guard()
        if sha256(_private_file(root/'sources'/(pin+'.py'),262144)[0]).hexdigest()!=pin:
            raise ValueError('retained selected scoring source differs')
    return score


def run(*, shared_state_store, state_root, score_from, performance_output=None,
        clock_now=lambda:datetime.now(timezone.utc), hour_reader=None, guard=lambda:None):
    """Use the existing worker lock, acquisition and performance owner only."""
    from household_native_training import directory, save
    from weather_learning.worker import collector_lock
    from household.weather_originals import retain_under_lock
    now=clock_now();end=(now-timedelta(minutes=5)).replace(minute=0,second=0,microsecond=0)
    start=end-timedelta(hours=1);effective=clock(score_from)
    if effective.minute or effective.second or effective.microsecond:raise ValueError('fixed UTC handoff hour required')
    state=directory(state_root);deadline=time.monotonic()+80
    def check():
        guard()
        if time.monotonic()>=deadline:raise TimeoutError('selected PV scoring opportunity elapsed')
    with collector_lock(state/'worker.lock'):
        check();database=state/'scores.sqlite3'
        if database.exists():_private_file(database,32*1024**2)
        with sqlite3.connect(database,timeout=2) as db:
            db.execute('CREATE TABLE IF NOT EXISTS hours (start TEXT PRIMARY KEY,score_sha256 TEXT NOT NULL,model_sha256 TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS selected_hours (start TEXT PRIMARY KEY,score_sha256 TEXT NOT NULL,model_sha256 TEXT NOT NULL)')
            os.chmod(database,0o600)
            previous=db.execute('SELECT score_sha256,model_sha256 FROM selected_hours WHERE start=?',(start.isoformat(),)).fetchone()
            legacy=db.execute('SELECT score_sha256 FROM hours WHERE start=?',(start.isoformat(),)).fetchone()
        base=dict(window_start=start.isoformat(),window_end=end.isoformat(),selected_score_policy_sha256=POLICY_ID,
            score_from=score_from,automatic_actuation=False)
        if previous is not None:
            old=loads(_private_file(state/(previous[0]+'.score.json'),262144)[0])
            verify_retained_score(state,old,now=now,guard=check)
            if old['score_sha256']!=previous[0] or old['model_sha256']!=previous[1] or old['window_start']!=start.isoformat():
                raise ValueError('original selected PV index differs')
            result=dict(base,status='already_scored',score_sha256=previous[0])
        elif start<effective:
            result=dict(base,status='awaiting_prospective_handoff_hour')
        elif legacy is not None:
            result=dict(base,status='legacy_population_already_scored')
        else:
            inputs=choose_inputs(shared_state_store,start,guard=check)
            if inputs is None:
                result=dict(base,status='awaiting_confirmed_selected_origin')
            else:
                _reserve(state,guard=check)
                sources=runtime_sources();originals={name:path.read_bytes() for name,path in sources.items()}
                if hour_reader is None:
                    from household_capture import _connection
                    from weather_learning.energy_history import capture_hour
                    from household_snapshot import _read as public_read
                    from datetime import date
                    from zoneinfo import ZoneInfo
                    from weather_source_files import _read
                    policy=_read('/home/sat/Solar_PV/analytics/config/power-evidence.json',4096).decode()
                    epochs=loads(public_read('/home/sat/Solar_PV/analytics/config/system-epochs.json',16384))
                    bank=next(r for r in epochs['epochs'] if r['current_analytics'])
                    bank_start=datetime.combine(date.fromisoformat(bank['start_local_date']),datetime.min.time(),ZoneInfo(epochs['timezone'])).astimezone(timezone.utc).isoformat()
                    source,path=capture_hour(directory(state/'originals'),start,
                        connect=_connection('/home/sat/.config/hex/energy-power-reader.jdbc','energy_power_reader'),
                        policy_raw=policy,bank_start=bank_start,clock=clock_now)
                else:source,path=hour_reader(start)
                check();score=score_hour(inputs,source,assessed_at=clock_now());score.pop('score_sha256')
                expected_power=state/'originals'/(start.strftime('%Y%m%dT%H')+'.energy.json.gz')
                if Path(path)!=expected_power:raise ValueError('existing fixed original power archive required')
                score.update(runtime_manifest={name:sha256(raw).hexdigest() for name,raw in originals.items()},
                    original_file_sha256=sha256(_private_file(Path(path),16*1024**2)[0]).hexdigest(),
                    selected_score_from=score_from)
                score['score_sha256']=identity(score)
                if any(path.read_bytes()!=originals[name] for name,path in sources.items()):raise ValueError('selected PV scoring runtime changed')
                # Reopen actual original publication custody before retaining a score.
                again=(read_confirmed_state_pv_scoring_inputs(shared_state_store,state_id=inputs['state_id'],
                    confirmation_id=inputs['publication_emission_id'],start=start.isoformat(),end=end.isoformat(),guard=check)
                    if inputs['schema']=='earthship-selected-pv-score-inputs/v2' else
                    read_confirmed_pv_scoring_inputs(shared_state_store,state_id=inputs['state_id'],
                    emission_id=inputs['publication_emission_id'],start=start.isoformat(),end=end.isoformat(),guard=check))
                if again!=inputs:raise ValueError('original selected PV inputs changed')
                _reserve(state,guard=check)
                for raw in originals.values():
                    check();retain_under_lock(state/'sources'/(sha256(raw).hexdigest()+'.py'),raw)
                retain_under_lock(state/'selected-inputs'/(inputs['inputs_id']+'.json'),canonical(inputs))
                check();retain_under_lock(state/(score['score_sha256']+'.score.json'),canonical(score))
                verify_retained_score(state,score,now=clock_now(),guard=check)
                with sqlite3.connect(database,timeout=2) as db:
                    if db.execute('SELECT 1 FROM hours WHERE start=?',(start.isoformat(),)).fetchone():raise ValueError('operational PV population changed')
                    db.execute('INSERT INTO selected_hours VALUES(?,?,?)',(start.isoformat(),score['score_sha256'],score['model_sha256']))
                result=dict(base,**{k:score[k] for k in ('status','score_sha256','eligible_bins','candidate_mae_w')})
        if performance_output is not None:
            from daily_pv_performance import publish
            check();result['performance']=publish(state,performance_output,clock=clock_now)['status']
        result['checked_at']=clock_now().isoformat();save(state/'last-selected-result.json',result);return result
