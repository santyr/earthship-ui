"""Bounded shared thermal jobs for the existing native scoring owner.

The caller holds the native shared lock, enforces the preparation deadline and
supplies the existing read-only query reader. Legacy delivery history is separate.
"""
from datetime import datetime,timedelta
from pathlib import Path
from hashlib import sha256
from io import BytesIO
import gzip,os
from .codec import canonical,loads,identity
from .state_fields import clock,DIGEST
from .state_storage import MAX_DIRECTORY_OBJECTS,read_private_file,require_private_directory
from .state_confirmation import BUCKET,MAX_BYTES as MARKER_MAX,validate_marker,read_confirmed_state
from .forecast_views import select_state_product
from .shared_thermal_origin import read_shared_thermal_origin,POPULATION,HORIZONS
from .shared_thermal_outcomes import seal_shared_thermal_outcome,SCHEMA,MAX_BYTES
from household_native_training import directory,save
from household_ac_load_store import _immutable

INDEX_SCHEMA='earthship-shared-thermal-score-index/v1'
POLICY='first_confirmed_independent_origin_per_utc_hour/v1'
INDEX_MAX=1048576
MAX_CONFIRMATION_SCAN_ENTRIES=MAX_DIRECTORY_OBJECTS
ORIGIN_WINDOW_HOURS=36
SUFFIX='.shared-thermal-outcome-v1.json.gz'


def _index(path,store,now):
    try:value=loads(read_private_file(path,INDEX_MAX)[0])
    except FileNotFoundError:
        return dict(schema=INDEX_SCHEMA,forecast_population=POPULATION,sampling_policy=POLICY,shared_store=str(store),origins={})
    if (not isinstance(value,dict) or set(value)!={'schema','forecast_population','sampling_policy','shared_store','origins'} or
            value['schema']!=INDEX_SCHEMA or value['forecast_population']!=POPULATION or value['sampling_policy']!=POLICY or
            value['shared_store']!=str(store) or not isinstance(value['origins'],dict) or len(value['origins'])>512):
        raise ValueError('closed shared thermal index required')
    for hour,row in value['origins'].items():
        at=clock(hour)
        if (not isinstance(row,dict) or set(row)!={'state_id','origin_id','cohort_id','issued_at','horizons'} or
                at!=at.replace(minute=0,second=0,microsecond=0) or
                clock(row['issued_at']).replace(minute=0,second=0,microsecond=0)!=at or clock(row['issued_at'])>now):
            raise ValueError('fixed shared thermal hourly sample required')
        if any(not isinstance(row[k],str) or not DIGEST.fullmatch(row[k]) for k in ('state_id','origin_id','cohort_id')):
            raise ValueError('original thermal sample identity required')
        if not isinstance(row['horizons'],dict) or set(row['horizons'])!={str(h) for h in HORIZONS}:
            raise ValueError('complete shared thermal horizons required')
        for h,job in row['horizons'].items():
            if not isinstance(job,dict) or set(job)!={'score_file_sha256','retry_after'}:
                raise ValueError('closed shared thermal job required')
            pin=job['score_file_sha256'];retry=job['retry_after']
            if pin is not None and (not isinstance(pin,str) or not DIGEST.fullmatch(pin)):
                raise ValueError('original thermal score file identity required')
            if (pin is None)==(retry is None):raise ValueError('thermal job must be pending or completed')
            if retry is not None and clock(retry)<clock(row['issued_at'])+timedelta(hours=int(h),minutes=5):
                raise ValueError('thermal retry precedes maturity')
    return value


def _candidate(store,seen,now,guard,clock_now):
    bucket=store/BUCKET
    if not bucket.exists() and not bucket.is_symlink():return None
    require_private_directory(bucket)
    guard()
    # A 36-hour interval intersects 37 UTC hour buckets, including the
    # partial first and last hour. An indexed origin is immutable even when
    # a horizon still awaits observations. The due queue runs independently.
    current = now.replace(minute=0, second=0, microsecond=0)
    if all((current - timedelta(hours=i)).isoformat() in seen for i in range(ORIGIN_WINDOW_HOURS + 1)):
        return None
    earliest = now - timedelta(hours=ORIGIN_WINDOW_HOURS)
    best = None
    with os.scandir(bucket) as entries:
        for n,entry in enumerate(entries):
            guard()
            if n>=MAX_CONFIRMATION_SCAN_ENTRIES:raise ValueError('bounded thermal confirmation inventory required')
            if not entry.name.endswith('.json'):continue
            marker=validate_marker(loads(read_private_file(Path(entry.path),MARKER_MAX)[0]))
            if entry.name!=marker['state_id']+'.json':raise ValueError('original thermal confirmation filename differs')
            confirmed=clock(marker['confirmed_at'])
            if confirmed>now:
                # A writer can confirm another state while this inventory is being scanned.
                if confirmed>clock_now():raise ValueError('future thermal confirmation supplied')
                continue
            if confirmed<earliest:continue
            # Eligible confirmations follow issue by strictly less than one hour.
            # Either side of a UTC hour boundary can contain the original issue.
            confirmation_hour = confirmed.replace(minute=0, second=0, microsecond=0)
            previous_hour = confirmation_hour - timedelta(hours=1)
            if confirmation_hour.isoformat() in seen and previous_hour.isoformat() in seen:
                continue
            _,state=read_confirmed_state(store,marker['state_id'],guard=guard);bundle=state['forecast']
            if bundle is None or bundle['component_status'].get('forecast_original')!=dict(available=True,reason=None):continue
            issue=clock(bundle['origin']);hour=issue.replace(minute=0,second=0,microsecond=0).isoformat()
            if hour in seen or not earliest<=issue<=now:continue
            if not issue<=clock(state['published_at'])<=confirmed<min(clock(bundle['valid_until']),issue+timedelta(hours=1)):continue
            if select_state_product(state,target='air_temperature',now=marker['confirmed_at']) is None:continue
            candidate = (hour, confirmed, marker['state_id'])
            if best is None or candidate < best:
                best = candidate
    return None if best is None else best[2]


def read_score_file(folder,pin):
    if not isinstance(pin,str) or not DIGEST.fullmatch(pin):raise ValueError('original thermal score identity required')
    raw=read_private_file(folder/(pin+SUFFIX),MAX_BYTES+65536)[0]
    if sha256(raw).hexdigest()!=pin:raise ValueError('retained thermal score bytes differ')
    with gzip.GzipFile(fileobj=BytesIO(raw)) as stream:expanded=stream.read(MAX_BYTES+1)
    if len(expanded)>MAX_BYTES:raise ValueError('bounded expanded thermal score required')
    score=loads(expanded)
    if (not isinstance(score,dict) or score.get('schema')!=SCHEMA or
            score.get('receipt_sha256')!=identity({k:v for k,v in score.items() if k!='receipt_sha256'})):
        raise ValueError('original thermal score receipt required')
    from .shared_thermal_performance import validate_score
    return validate_score(score)


def read_score(folder,row,horizon):
    score=read_score_file(folder,row['horizons'][str(horizon)]['score_file_sha256'])
    source=score['inputs']['forecast_origin']
    if (any(source[k]!=row[k] for k in ('state_id','origin_id')) or
            source['origin']['cohort_id']!=row['cohort_id'] or source['origin']['issued_at']!=row['issued_at'] or
            score['inputs']['horizon_hours']!=horizon or score['output']['horizon_hours']!=horizon):
        raise ValueError('same thermal index and score origin required')
    return score


def acquire(*,source,horizon,reader,assessed_at,guard):
    """Use native endpoint custody and the original same-clock comparator."""
    from thermal_model.recent_cycles import compare_v2
    issue=clock(source['origin']['issued_at']);selected=source['origin']['by_horizon'][str(horizon)]
    target=clock(selected['target_at']);epoch=source['origin']['cohort']['air_sensor_epoch']
    guard();rows=reader.native([target],assessed_at=assessed_at,sensor_epoch=epoch)
    if len(rows)!=1 or clock(rows[0][0].isoformat() if isinstance(rows[0][0],datetime) else rows[0][0])!=target:
        raise ValueError('original thermal endpoint shape differs')
    if rows[0][1] is None:
        reader.verify_unchanged();guard();return None
    grid={}
    def historical(targets,at):
        guard();values=reader.native(targets,assessed_at=at,sensor_epoch=epoch)
        for stamp,receipt in values:
            key=stamp.isoformat() if isinstance(stamp,datetime) else stamp
            value=None if receipt is None else loads(canonical(receipt))
            if key in grid and grid[key]!=value:raise ValueError('original thermal comparator endpoint changed')
            grid[key]=value
        return values
    compare_v2(issue=issue,target=target,current_f=selected['predictions_f']['persistence'],grid_reader=historical,sensor_epoch=epoch)
    reader.verify_unchanged();guard()
    return dict(outcome=rows[0][1],recent_cycle_grid=[[k,v] for k,v in sorted(grid.items())],source_paths=list(reader.native_source_paths))


def run(*,owner_store,shared_store,clock_now,guard,reserve,acquire_outcome,view=None,model_timing=None):
    """Caller must hold its existing native shared lock for this whole call."""
    guard();folder=directory(Path(owner_store)/'shared-thermal-outcomes');store=Path(shared_store)
    require_private_directory(store);now=clock_now();path=folder/'index.json';index=_index(path,store,now)
    rows={k:v for k,v in index['origins'].items() if clock(v['issued_at'])>=now-timedelta(days=7)}
    selected=_candidate(store,set(rows),now,guard,clock_now)
    if selected is not None:
        source=read_shared_thermal_origin(store,selected,guard=guard);origin=source['origin'];issue=clock(origin['issued_at'])
        hour=issue.replace(minute=0,second=0,microsecond=0).isoformat()
        rows[hour]=dict(state_id=selected,origin_id=source['origin_id'],cohort_id=origin['cohort_id'],issued_at=origin['issued_at'],
            horizons={str(h):dict(score_file_sha256=None,retry_after=(issue+timedelta(hours=h,minutes=5)).isoformat()) for h in HORIZONS})
    due=sorted((clock(job['retry_after']),hour,int(h)) for hour,row in rows.items() for h,job in row['horizons'].items()
        if job['retry_after'] is not None and clock(job['retry_after'])<=now)
    attempted=None;scored=None
    if due:
        _,hour,h=due[0];row=rows[hour];job=row['horizons'][str(h)]
        source=read_shared_thermal_origin(store,row['state_id'],guard=guard)
        if source['origin_id']!=row['origin_id']:raise ValueError('fixed thermal origin changed')
        for old_h,old_job in row['horizons'].items():
            if old_job['score_file_sha256'] is not None:read_score(folder,row,int(old_h))
        attempted=dict(state_id=row['state_id'],horizon_hours=h);guard();assessed=clock_now()
        packet=acquire_outcome(source=source,horizon=h,assessed_at=assessed,guard=guard)
        guard()
        if packet is None:job['retry_after']=(clock_now()+timedelta(minutes=15)).isoformat()
        else:
            score=seal_shared_thermal_outcome(store=store,state_id=row['state_id'],horizon_hours=h,assessed_at=assessed,guard=guard,**packet)
            if score['inputs']['forecast_origin']!=source:raise ValueError('thermal origin changed during outcome acquisition')
            compressed=gzip.compress(canonical(score),compresslevel=3,mtime=0);pin=sha256(compressed).hexdigest()
            guard();reserve(len(compressed)+2*INDEX_MAX+16384);guard();_immutable(folder/(pin+SUFFIX),compressed)
            job.update(score_file_sha256=pin,retry_after=None)
            if read_score(folder,row,h)!=score:raise ValueError('thermal score readback differs')
            scored=attempted
    report=None
    if view is not None and rows:
        from .shared_thermal_performance import performance,SCHEMA as REPORT_SCHEMA,MAX_REPORT
        latest=max(rows.values(),key=lambda row:clock(row['issued_at']))
        source=read_shared_thermal_origin(store,latest['state_id'],guard=guard)
        if source['origin_id']!=latest['origin_id']:raise ValueError('thermal report origin changed')
        report=performance(rows.values(),source=source,read_score=lambda row,h:read_score(folder,row,h),generated_at=clock_now(),guard=guard,model_timing=model_timing)
        view=Path(view)
        if view!=folder/'performance.json':raise ValueError('owned shared thermal performance path required')
        try:old=loads(read_private_file(view,MAX_REPORT)[0])
        except FileNotFoundError:old=None
        if old is not None and old.get('schema')!=REPORT_SCHEMA:raise ValueError('thermal view belongs to another producer')
    index['origins']=rows;raw=canonical(index)
    if len(rows)>512 or len(raw)>INDEX_MAX:raise ValueError('bounded shared thermal index required')
    guard();reserve(2*(len(raw)+(0 if report is None else len(canonical(report))))+16384);guard();save(path,index)
    if read_private_file(path,INDEX_MAX)[0]!=raw:raise ValueError('thermal index readback differs')
    if report is not None:
        guard();save(view,report)
        if read_private_file(view,MAX_REPORT)[0]!=canonical(report):raise ValueError('thermal performance readback differs')
    return dict(performance_published=report is not None,status='shared_thermal_outcomes_retained',forecast_population=POPULATION,sampling_policy=POLICY,
        sampled_origins=len(rows),selected_state_id=selected,attempted=attempted,scored=scored,automatic_actuation=False)
