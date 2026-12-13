"""Bounded hourly candidate outcomes inside the existing scorer's spare budget.

Existing forecasts and their source-read window have priority. No fitting,
promotion, actuation, TTL assignment or collection is performed here.
"""
from pathlib import Path
from datetime import timedelta
from hashlib import sha256
from bisect import bisect_right
from io import BytesIO
import gzip,re,os
from .codec import canonical,loads,identity
from .state_fields import clock, DIGEST
from .multiday_outcomes import HORIZONS,MAX_BYTES
from .multiday_outcome_dispatch import seal_retained_outcomes
from .state_archive_multiday import bind_multiday_candidates
from household_observation import _private_file
from household_native_training import directory,save
from household_ac_load_store import _immutable
from component_household_capacity import reader_entry_limit

SCHEMA='earthship-multiday-outcome-schedule/v1'
SUFFIX='.multiday-outcomes-v1.json.gz'
MARKER=re.compile(r'[a-f0-9]{64}\.multiday-retention-v2\.json')


def _writer_checkpoint(owner):
    try:
        result = loads(_private_file(owner / 'last-result.json', 1048576)[0])
        return result if isinstance(result, dict) else {}
    except (OSError, ValueError):
        return {}


def _hourly_offer(offer):
    try:
        if (offer['status'] != 'retained' or offer['available_while_fresh'] is not True
                or offer['operationally_selected'] is not False
                or not all(isinstance(offer[key], str) and DIGEST.fullmatch(offer[key])
                           for key in ('receipt_id', 'candidate_id', 'retention_id'))
                or clock(offer['origin']).minute != 0
                or clock(offer['available_at']) < clock(offer['origin'])):
            return None
        return {key: offer[key] for key in ('status', 'origin', 'available_at',
            'receipt_id', 'candidate_id', 'retention_id', 'available_while_fresh', 'operationally_selected')}
    except (ValueError, KeyError, TypeError):
        return None


def _current_offer(result):
    if result.get('status') not in ('source_state_published', 'source_state_already_published',
                                    'component_household_published'):
        return None
    shared = result.get('shared_state')
    return _hourly_offer(shared.get('multiday_candidate')) if isinstance(shared, dict) else None


def _latest_offer(*offers):
    return max((offer for offer in offers if offer is not None),
               key=lambda offer: clock(offer['origin']), default=None)


def carry_hourly_offer(owner, checkpoint, *, maximum_bytes):
    """Keep the original offer in the writer's existing byte limit."""
    prior = _writer_checkpoint(owner)
    offer = _latest_offer(_current_offer(checkpoint), _hourly_offer(prior.get('hourly_candidate_offer')),
                          _current_offer(prior))
    if offer is None:
        return checkpoint
    enriched = dict(checkpoint, hourly_candidate_offer=offer)
    return enriched if len(canonical(enriched)) <= maximum_bytes else checkpoint


def read_hourly_offer(owner):
    """Read current and carried offers, including older writer checkpoints."""
    result = _writer_checkpoint(owner)
    return _latest_offer(_current_offer(result), _hourly_offer(result.get('hourly_candidate_offer')))


def _original(owner,ref,guard):
    if not isinstance(ref,dict) or set(ref)!={'marker_path','marker_sha256','report_path','report_sha256'}:raise ValueError('closed candidate schedule reference required')
    marker_path=Path(ref['marker_path'])
    proof=bind_multiday_candidates(owner_store=owner,markers=[dict(path=str(marker_path),bytes_sha256=ref['marker_sha256'])],guard=guard)
    marker=loads(_private_file(marker_path,32768)[0]);receipt=loads(_private_file(Path(marker['receipt_path']),2*1024**2)[0])
    if marker['available_while_fresh'] is not True or receipt['candidate']['status']!='conditional':raise ValueError('fresh conditional original candidate required')
    origin=clock(receipt['candidate']['origin'])
    if origin.minute!=0:raise ValueError('declared UTC hour-anchor sample required')
    previous=None
    if (ref['report_path'] is None)!=(ref['report_sha256'] is None):raise ValueError('complete previous candidate report reference required')
    if ref['report_path'] is not None:
        path=Path(ref['report_path'])
        if path.parent!=owner/'outcomes' or path.name!=ref['report_sha256']+SUFFIX:raise ValueError('original candidate report namespace required')
        raw=_private_file(path,MAX_BYTES+327680)[0]
        if sha256(raw).hexdigest()!=ref['report_sha256']:raise ValueError('original compressed candidate report differs')
        with gzip.GzipFile(fileobj=BytesIO(raw)) as stream:expanded=stream.read(MAX_BYTES+262145)
        if len(expanded)>MAX_BYTES+262144:raise ValueError('bounded original candidate outcome required')
        previous=loads(expanded);score=previous['score']
        if (previous.get('schema')!='earthship-retained-multiday-outcomes/v1' or previous.get('report_id')!=identity({k:v for k,v in previous.items() if k!='report_id'})
                or score.get('score_id')!=identity({k:v for k,v in score.items() if k!='score_id'})
                or previous['retention_id']!=marker['retention_id'] or score['inputs']['candidate_id']!=marker['candidate_id']
                or previous['inputs']['marker_sha256']!=ref['marker_sha256'] or score['inputs']['availability']['source_ref']!=ref['marker_sha256']):raise ValueError('original candidate outcome binding differs')
    return marker,receipt,origin,previous


def run(*,owner_store,scratch,interpreter,clock_now,guard,remaining,reserve,connect,capture_hour,fetch_endpoint,collect_configuration):
    """At most four discoveries, one candidate horizon and two database reads."""
    owner=Path(owner_store);outcomes=directory(owner/'outcomes');index_path=outcomes/'multiday-index.json';guard()
    try:index=loads(_private_file(index_path,1048576)[0])
    except FileNotFoundError:index=dict(schema=SCHEMA,cursor=None,origins={})
    if (set(index)!={'schema','cursor','origins'} or index['schema']!=SCHEMA or not isinstance(index['origins'],dict)
            or len(index['origins'])>512 or index['cursor'] is not None and not MARKER.fullmatch(index['cursor'])):raise ValueError('bounded original candidate schedule required')
    names=[]
    entry_limit=reader_entry_limit('forecasts')
    with os.scandir(owner/'forecasts') as entries:
        for n,entry in enumerate(entries):
            guard()
            if n>=entry_limit:raise ValueError('candidate discovery namespace bound exhausted')
            if MARKER.fullmatch(entry.name):names.append(entry.name)
    names.sort();start=0 if index['cursor'] is None else bisect_right(names,index['cursor']);batch=(names[start:]+names[:start])[:4]
    for name in batch:
        guard();path=owner/'forecasts'/name;raw=_private_file(path,32768)[0];marker=loads(raw);key=marker['retention_id']
        index['cursor']=name
        if key in index['origins']:continue
        receipt_path=Path(marker['receipt_path'])
        if receipt_path.parent!=owner/'forecasts' or receipt_path.name not in tuple(marker['receipt_bytes_sha256']+suffix for suffix in ('.multiday-energy-v1.json','.multiday-energy-v2.json')):raise ValueError('literal original candidate receipt required')
        receipt=loads(_private_file(receipt_path,2*1024**2)[0]);origin=clock(receipt['candidate']['origin'])
        if origin.minute!=0 or marker['available_while_fresh'] is not True or receipt['candidate']['status']!='conditional':continue
        ref=dict(marker_path=str(path),marker_sha256=sha256(raw).hexdigest(),report_path=None,report_sha256=None)
        _original(owner,ref,guard)
        if len(index['origins'])>=512:break  # Keep every existing origin; no age-based deletion.
        index['origins'][key]=ref
    now=clock_now();due=[]
    # Derive clocks and pending sources again from immutable originals, never
    # cached index timestamps or derived score values.
    for key,ref in index['origins'].items():
        guard();marker,receipt,origin,previous=_original(owner,ref,guard)
        if key!=marker['retention_id']:raise ValueError('candidate schedule identity differs')
        if previous is not None and clock(previous['score']['inputs']['assessed_at'])>now:raise ValueError('future candidate outcome clock refused')
        hours={} if previous is None else previous['score']['inputs']['hour_sources'];endpoints={} if previous is None else previous['score']['inputs']['endpoint_sources']
        for h in HORIZONS:
            target=origin+timedelta(hours=h);need_hour=clock(marker['available_at'])<=target-timedelta(hours=1) and str(h) not in hours;need_endpoint=str(h) not in endpoints
            if not (need_hour or need_endpoint):continue
            if now>=target+timedelta(minutes=5):due.append((target,key,h,marker,receipt,previous,need_hour,need_endpoint))
            break
    if not due:
        _save_index(index_path,index,reserve=reserve,guard=guard)
        return dict(status='awaiting_mature_candidate',sampled_origins=len(index['origins']),discovered_markers=len(batch),source_queries=0,automatic_actuation=False)
    target,key,h,marker,receipt,previous,need_hour,need_endpoint=min(due,key=lambda r:(r[0],r[1]));remaining();guard()
    hours={} if previous is None else loads(canonical(dict(rows=previous['score']['inputs']['hour_sources'])))['rows'];endpoints={} if previous is None else loads(canonical(dict(rows=previous['score']['inputs']['endpoint_sources'])))['rows']
    queries=0;deferred=[]
    if need_hour:
        queries+=1
        try:hours[str(h)]=capture_hour(connect=connect,start=target-timedelta(hours=1),end=target,clock=clock_now,remaining=remaining)
        except Exception as error:deferred.append(type(error).__name__)
    if need_endpoint:
        queries+=1
        try:endpoints[str(h)]=fetch_endpoint(lambda:connect(remaining=remaining),target_at=target,remaining=remaining,clock=clock_now)
        except Exception as error:deferred.append(type(error).__name__)
    configuration=collect_configuration(remaining=remaining).to_dict();assessed=clock_now();ref=index['origins'][key]
    report=seal_retained_outcomes(owner_store=owner,marker_path=Path(ref['marker_path']),marker_sha256=ref['marker_sha256'],interpreter=interpreter,scratch=scratch,
        hour_sources=hours,endpoint_sources=endpoints,outcome_configuration=configuration,assessed_at=assessed,guard=guard,replay_timeout_seconds=max(1,min(15,int(remaining()))))
    _retain_runtime(report['dispatch_runtime_manifest'],owner=owner,reserve=reserve,guard=guard)
    raw=canonical(report);compressed=gzip.compress(raw,compresslevel=3,mtime=0);pin=sha256(compressed).hexdigest();path=outcomes/(pin+SUFFIX)
    guard();reserve(len(compressed)+16384);_immutable(path,compressed)
    if _private_file(path,MAX_BYTES+327680)[0]!=compressed:raise ValueError('candidate outcome report readback differs')
    ref.update(report_path=str(path),report_sha256=pin);_save_index(index_path,index,reserve=reserve,guard=guard)
    return dict(status='candidate_outcome_retained',sampled_origins=len(index['origins']),retention_id=key,horizon_hours=h,report_id=report['report_id'],source_queries=queries,deferred_source_reasons=deferred,automatic_actuation=False)


def _retain_runtime(manifest,*,owner,reserve,guard):
    import earthship_energy
    from household_snapshot import _read
    from weather_learning.source_bundle import capture_sources
    root=Path(__file__).resolve().parents[3];companion=Path(earthship_energy.__file__).resolve().parent
    sources={name:raw.decode('utf-8') for name,raw in capture_sources(root).items()}
    for name,pin in manifest.items():
        if not name.startswith('companion/'):continue
        raw=_read(companion/name.split('companion/earthship_energy/',1)[1],262144)
        if sha256(raw).hexdigest()!=pin:raise ValueError('candidate score companion source changed')
        sources[name]=raw.decode('utf-8')
    if len(sources)>1000:raise ValueError('bounded complete score execution sources required')
    pins={name:sha256(text.encode()).hexdigest() for name,text in sources.items()}
    if identity(pins)!=manifest['runtime/execution-source-bundle']:raise ValueError('complete score execution source changed')
    if any(pins.get(name)!=pin for name,pin in manifest.items() if not name.startswith('runtime/')):raise ValueError('score kernel source differs')
    package=dict(schema='earthship-multiday-outcome-runtime/v2',runtime_manifest=manifest,sources=sources);raw=canonical(package)
    if len(raw)>16*1024**2:raise ValueError('bounded candidate score source package required')
    path=owner/'packages'/(identity(manifest)+'.multiday-outcome-source-v1.json')
    guard();reserve(len(raw)+16384);_immutable(path,raw)
    if _private_file(path,16*1024**2)[0]!=raw:raise ValueError('candidate score source readback differs')
    guard();return path


def _save_index(path,index,*,reserve,guard):
    raw=canonical(index)
    if len(raw)>1048576:raise ValueError('bounded candidate index required')
    guard();reserve(len(raw)+16384);save(path,index)
    if _private_file(path,1048576)[0]!=raw:raise ValueError('candidate index readback differs')
    guard()
