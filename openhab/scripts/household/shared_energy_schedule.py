"""Bounded shared-origin scoring inside the existing calibrated scorer owner.

One fixed hourly origin and one due horizon per invocation. The separate index
preserves legacy populations. No model execution, fit or publication authority.
"""
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from io import BytesIO
import gzip,os
from .codec import canonical,loads
from .state_fields import clock,DIGEST
from .state_confirmation import BUCKET,MAX_BYTES as MARKER_MAX,validate_marker,read_confirmed_state
from .state_storage import read_private_file,require_private_directory
from .shared_energy_origin import read_shared_energy_origin,POPULATION
from .shared_energy_outcomes import seal_shared_outcomes,validate_shared_score,MAX_BYTES
from .weather_originals import retained_input_reads
from household.battery_outcomes import HORIZONS
from household_native_training import directory,save
from household_ac_load_store import _immutable
from weather_learning.worker import collector_lock

INDEX_SCHEMA='earthship-shared-energy-score-index/v1'
POLICY='first_confirmed_independent_origin_per_utc_hour/v1'
SUFFIX='.shared-energy-outcome-v1.json.gz'
INDEX_MAX=1048576
# Match the bounded inventory size qualified by the daily PV reader. The
# publication quota, score-population size and lookback clock stay independent.
MAX_CONFIRMATION_ENTRIES=49_152
ROW_FIELDS=set('state_id origin_id cohort_id issued_at score_file_sha256 retry_after'.split())


def _index(path,shared_store,now):
    try:value=loads(read_private_file(path,INDEX_MAX)[0])
    except FileNotFoundError:
        value=dict(schema=INDEX_SCHEMA,forecast_population=POPULATION,sampling_policy=POLICY,shared_store=str(shared_store),origins={})
    if (not isinstance(value,dict) or set(value)!=set('schema forecast_population sampling_policy shared_store origins'.split()) or
            value['schema']!=INDEX_SCHEMA or value['forecast_population']!=POPULATION or value['sampling_policy']!=POLICY or
            value['shared_store']!=str(shared_store) or not isinstance(value['origins'],dict) or len(value['origins'])>512):
        raise ValueError('closed shared energy outcome index required')
    for hour,row in value['origins'].items():
        at=clock(hour)
        if (not isinstance(row,dict) or set(row)!=ROW_FIELDS or at!=at.replace(minute=0,second=0,microsecond=0) or
                clock(row['issued_at']).replace(minute=0,second=0,microsecond=0)!=at or clock(row['issued_at'])>now):
            raise ValueError('fixed shared UTC sample origin required')
        for key in ('state_id','origin_id','cohort_id'):
            if not isinstance(row[key],str) or not DIGEST.fullmatch(row[key]):raise ValueError('original shared sample identity required')
        if row['score_file_sha256'] is not None and (not isinstance(row['score_file_sha256'],str) or not DIGEST.fullmatch(row['score_file_sha256'])):
            raise ValueError('original shared outcome file identity required')
        if row['retry_after'] is not None and clock(row['retry_after'])<clock(row['issued_at'])+timedelta(hours=1,minutes=5):
            raise ValueError('shared outcome retry precedes maturity')
    return value


def _confirmation_frontier(shared_store,guard):
    """Freeze bounded immutable marker names before the assessment clock."""
    bucket=shared_store/BUCKET
    if not bucket.exists() and not bucket.is_symlink():return ()
    require_private_directory(bucket);paths=[]
    with os.scandir(bucket) as entries:
        for i,entry in enumerate(entries):
            guard()
            if i>=MAX_CONFIRMATION_ENTRIES:raise ValueError('bounded shared confirmation inventory required')
            if entry.name.endswith('.json'):paths.append(Path(entry.path))
    return tuple(paths)


def _candidate(shared_store,seen,now,guard,*,confirmation_frontier=None,scan_guard=None):
    """Fixed selection uses publication custody and clocks, never outcomes."""
    bucket=shared_store/BUCKET
    paths=_confirmation_frontier(shared_store,guard) if confirmation_frontier is None else confirmation_frontier
    if (not isinstance(paths,tuple) or len(paths)>MAX_CONFIRMATION_ENTRIES or
            any(not isinstance(p,Path) or p.parent!=bucket or not p.name.endswith('.json') for p in paths)):
        raise ValueError('bounded literal original confirmation frontier required')
    recent=[]
    scan_guard=guard if scan_guard is None else scan_guard
    for path in paths:
        scan_guard();marker=validate_marker(loads(read_private_file(path,MARKER_MAX)[0]))
        if path.name!=marker['state_id']+'.json':raise ValueError('original confirmation filename differs')
        confirmed=clock(marker['confirmed_at'])
        if confirmed>now:raise ValueError('future original confirmation supplied')
        if confirmed<now-timedelta(hours=36):continue
        recent.append((confirmed,marker['state_id']))
    guard()
    best=None
    for confirmed,state_id in sorted(recent):
        guard()
        # A qualified confirmation occurs less than one hour after issue.
        # Once two hour boundaries pass the best issue hour, every remaining
        # origin must belong to a later hour, even across midnight.
        if best is not None and confirmed>=best[0]+timedelta(hours=2):
            break
        # A qualifying issue precedes confirmation by less than one hour.
        # If both possible UTC slots are occupied, this root cannot be selected.
        confirmed_hour = confirmed.replace(minute=0, second=0, microsecond=0)
        previous_hour = confirmed_hour - timedelta(hours=1)
        if confirmed_hour.isoformat() in seen and previous_hour.isoformat() in seen:
            continue
        _,state=read_confirmed_state(shared_store,state_id,guard=guard)
        bundle=state['forecast']
        if bundle is None or bundle['component_status'].get('forecast_original')!=dict(available=True,reason=None):continue
        issue=clock(bundle['origin']);hour=issue.replace(minute=0,second=0,microsecond=0).isoformat()
        if hour in seen or not now-timedelta(hours=36)<=issue<=now:continue
        if not issue<=clock(state['published_at'])<=confirmed<min(clock(bundle['valid_until']),issue+timedelta(hours=1)):continue
        candidate=(clock(hour),confirmed,state_id)
        if best is None or candidate<best:best=candidate
    return None if best is None else best[2]


def _read_score_payload_by_pin(store,pin):
    if not isinstance(pin,str) or not DIGEST.fullmatch(pin):raise ValueError('original shared score identity required')
    raw=read_private_file(store/(pin+SUFFIX),MAX_BYTES+65536)[0]
    if sha256(raw).hexdigest()!=pin:raise ValueError('retained shared outcome bytes differ')
    with gzip.GzipFile(fileobj=BytesIO(raw)) as stream:expanded=stream.read(MAX_BYTES+1)
    if len(expanded)>MAX_BYTES:raise ValueError('bounded expanded shared outcome required')
    return loads(expanded)


def _read_score_payload(store,row):
    return _read_score_payload_by_pin(store,row['score_file_sha256'])


def read_score_file(store,pin):
    return validate_shared_score(_read_score_payload_by_pin(store,pin))


def read_score(store,row):
    score=validate_shared_score(_read_score_payload(store,row));origin=score['inputs']['forecast_origin']
    if any(origin[k]!=row[k] for k in ('state_id','origin_id')) or origin['origin']['cohort_id']!=row['cohort_id'] or origin['origin']['issued_at']!=row['issued_at']:
        raise ValueError('same fixed shared index and outcome origin required')
    return score


def retained_source_packets(*, owner_store, shared_store, target, now, guard):
    """Find original packets using at most one index and four shared scores."""
    outcomes = Path(owner_store) / 'outcomes'
    rows = _index(outcomes / 'shared-index.json', Path(shared_store), now)['origins']
    hour, endpoint = None, None
    for lead in HORIZONS:
        guard()
        origin_hour = (target - timedelta(hours=lead)).replace(minute=0, second=0, microsecond=0)
        row = rows.get(origin_hour.isoformat())
        if row is None or row['score_file_sha256'] is None:
            continue
        key = str(lead)
        if clock(row['issued_at']) + timedelta(hours=lead) != target:
            continue
        inputs = read_score(outcomes, row)['inputs']
        prediction = inputs['forecast_origin']['origin']['by_horizon'][key]
        if clock(prediction['target_at']) != target or clock(inputs['assessed_at']) > now:
            continue
        packet = inputs['hour_sources'].get(key)
        if packet is not None and (hour is None or clock(packet['received_at']) < clock(hour['received_at'])):
            hour = packet
        packet = inputs['endpoint_sources'].get(key)
        if packet is not None and (endpoint is None or clock(packet['received_at']) < clock(endpoint['received_at'])):
            endpoint = packet
    guard()
    return hour, endpoint


def run(*,owner_store,shared_store,clock_now,guard,reserve,hour_reader,endpoint_reader,view=None,scan_guard=None):
    """Callbacks retain the owner's read-only source and resource contracts."""
    owner_store=directory(Path(owner_store));outcomes=directory(owner_store/'outcomes')
    shared_store=Path(shared_store);require_private_directory(shared_store)
    with collector_lock(outcomes/'worker.lock'):
        guard();frontier=_confirmation_frontier(shared_store,guard if scan_guard is None else scan_guard)
        guard();now=clock_now();index_path=outcomes/'shared-index.json';index=_index(index_path,shared_store,now)
        rows={k:v for k,v in index['origins'].items() if clock(v['issued_at'])>=now-timedelta(days=7)}
        selected=_candidate(shared_store,set(rows),now,guard,confirmation_frontier=frontier,scan_guard=scan_guard)
        if selected is not None:
            source=read_shared_energy_origin(shared_store,selected,guard=guard);origin=source['origin'];issue=clock(origin['issued_at'])
            hour=issue.replace(minute=0,second=0,microsecond=0).isoformat()
            if hour in rows:raise ValueError('shared hourly origin already selected')
            rows[hour]=dict(state_id=selected,origin_id=source['origin_id'],cohort_id=origin['cohort_id'],issued_at=origin['issued_at'],
                score_file_sha256=None,retry_after=(issue+timedelta(hours=1,minutes=5)).isoformat())
        if len(rows)>512:raise ValueError('bounded shared sample index required')
        due=sorted((clock(r['retry_after']),k) for k,r in rows.items() if r['retry_after'] is not None and clock(r['retry_after'])<=now)
        queries=0;deferred=[];scored=None
        if due:
            # Reuse decoding only for this fixed origin's read and seal.
            # Other origins retain independent bounded scopes.
            with retained_input_reads():
                _,key=due[0];row=rows[key];source=read_shared_energy_origin(shared_store,row['state_id'],guard=guard)
                if source['origin_id']!=row['origin_id']:raise ValueError('fixed shared forecast origin changed')
                previous=None if row['score_file_sha256'] is None else read_score(outcomes,row)
                if previous is not None and (previous['inputs']['forecast_origin']!=source or clock(previous['inputs']['assessed_at'])>now):raise ValueError('original shared outcome source changed')
                hours={} if previous is None else previous['inputs']['hour_sources']
                endpoints={} if previous is None else previous['inputs']['endpoint_sources']
                for h in HORIZONS:
                    k=str(h);p=source['origin']['by_horizon'][k];target=clock(p['target_at'])
                    if now<target+timedelta(minutes=5):continue
                    need_hour=k not in hours and p['load_mean_ac_w'] is not None
                    need_endpoint=k not in endpoints and p['soc_predictions'] is not None
                    if not (need_hour or need_endpoint):continue
                    if need_hour:
                        guard();queries+=1
                        try:hours[k]=hour_reader(start=target-timedelta(hours=1),end=target)
                        except Exception as error:deferred.append(type(error).__name__)
                    if need_endpoint:
                        guard();queries+=1
                        try:endpoints[k]=endpoint_reader(target_at=target)
                        except Exception as error:deferred.append(type(error).__name__)
                    break
                guard();score=seal_shared_outcomes(store=shared_store,state_id=row['state_id'],hour_sources=hours,
                    endpoint_sources=endpoints,assessed_at=clock_now(),guard=guard)
                if score['inputs']['forecast_origin']!=source:raise ValueError('shared origin changed during outcome acquisition')
                raw=canonical(score);compressed=gzip.compress(raw,compresslevel=3,mtime=0);pin=sha256(compressed).hexdigest()
                guard();reserve(len(compressed)+2*INDEX_MAX+16384);guard()
                path=outcomes/(pin+SUFFIX);_immutable(path,compressed)
                if read_private_file(path,MAX_BYTES+65536)[0]!=compressed:raise ValueError('retained shared outcome readback differs')
                pending=[]
                for h in HORIZONS:
                    k=str(h);p=source['origin']['by_horizon'][k]
                    if (p['load_mean_ac_w'] is not None and k not in hours) or (p['soc_predictions'] is not None and k not in endpoints):
                        pending.append(clock(p['target_at'])+timedelta(minutes=5))
                retry=None if not pending else max(min(pending),clock_now()+timedelta(minutes=15) if deferred else clock_now())
                row.update(score_file_sha256=pin,retry_after=None if retry is None else retry.isoformat());scored=row['state_id']
        report=None
        if view is not None and rows:
            from .shared_energy_performance import performance,SCHEMA as REPORT_SCHEMA
            view=Path(view);directory(view.parent)
            try:old=loads(read_private_file(view,32768)[0])
            except FileNotFoundError:old=None
            if old is not None and old.get('schema') not in (
                    'earthship-household-calibrated-energy-performance/v1','earthship-household-calibrated-energy-performance/v2',
                    'earthship-household-calibrated-energy-performance/v3',REPORT_SCHEMA):
                raise ValueError('performance view belongs to another producer')
        index['origins']=rows;raw=canonical(index)
        if len(raw)>INDEX_MAX:raise ValueError('bounded shared index bytes required')
        guard();reserve(2*(len(raw)+(32768 if view is not None else 0))+16384);guard();save(index_path,index)
        if read_private_file(index_path,INDEX_MAX)[0]!=raw:raise ValueError('shared index readback differs')
        # Persist acquired source receipts before the separately retryable aggregation.
        if view is not None and rows:
            latest=max(rows.values(),key=lambda r:clock(r['issued_at']))
            report_source=read_shared_energy_origin(shared_store,latest['state_id'],guard=guard)
            if report_source['origin_id']!=latest['origin_id']:raise ValueError('shared report origin changed')
            # performance validates the full receipt/arithmetic and all four
            # index-origin bindings. Avoid validating that same payload twice.
            report=performance(rows.values(),source=report_source,read_score=lambda row:_read_score_payload(outcomes,row),
                generated_at=clock_now(),guard=guard)
            guard();save(view,report)
            if read_private_file(view,32768)[0]!=canonical(report):raise ValueError('shared performance readback differs')
        return dict(performance_published=report is not None,status='shared_energy_outcomes_retained',forecast_population=POPULATION,sampling_policy=POLICY,
            sampled_origins=len(rows),selected_state_id=selected,scored_state_id=scored,source_queries=queries,
            deferred_source_reasons=deferred,automatic_actuation=False)
