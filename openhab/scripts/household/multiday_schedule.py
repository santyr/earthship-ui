"""Bounded hourly candidate outcomes inside the existing scorer's spare budget.

Existing forecasts and their source-read window have priority. No fitting,
promotion, actuation, TTL assignment or collection is performed here.
"""
from pathlib import Path
from datetime import timedelta
from hashlib import sha256
from bisect import bisect_right
from heapq import nsmallest
from io import BytesIO
import gzip,re,os
from .codec import canonical,loads,identity
from .state_fields import clock,DIGEST
from .multiday_outcomes import HORIZONS,MAX_BYTES
from .multiday_outcome_dispatch import seal_retained_outcomes
from .state_archive_multiday import bind_multiday_candidates
from household_observation import _private_file
from household_native_training import directory,save
from household_ac_load_store import _immutable

SCHEMA='earthship-multiday-outcome-schedule/v1'
ARCHIVED_SCHEMA = 'earthship-multiday-outcome-schedule/v2'
ARCHIVE_PAGE_SCHEMA = 'earthship-multiday-schedule-archive-page/v1'
INDEX_NAME = 'multiday-index.json'
MAX_INDEX_BYTES = 1 << 20
MAX_ORIGINS = 512
RETAINED_LOOKAHEAD = 8
SUFFIX='.multiday-outcomes-v1.json.gz'
MARKER=re.compile(r'[a-f0-9]{64}\.multiday-retention-v2\.json')


def _original(owner,ref,guard,receipt_selection=None):
    if not isinstance(ref,dict) or set(ref)!={'marker_path','marker_sha256','report_path','report_sha256'}:raise ValueError('closed candidate schedule reference required')
    marker_path=Path(ref['marker_path'])
    packed = _packed_candidate(receipt_selection, owner, marker_path, ref['marker_sha256'], guard)
    if packed is None:
        bind_multiday_candidates(owner_store=owner,markers=[dict(path=str(marker_path),bytes_sha256=ref['marker_sha256'])],guard=guard)
        marker=loads(_private_file(marker_path,32768)[0]);receipt=loads(_private_file(Path(marker['receipt_path']),2*1024**2)[0])
    else:
        marker, receipt = packed[:2]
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


def _packed_candidate(selection, owner, marker_path, marker_sha256, guard):
    if selection is not None:
        return selection.read_candidate(owner,marker_path,marker_sha256,guard)
    return None


def _read_scheduled_origin(owner, key, ref, now, guard, receipt_selection=None):
    guard()
    marker, _, origin, previous = _original(owner, ref, guard, receipt_selection)
    if key != marker['retention_id']:
        raise ValueError('candidate schedule identity differs')
    if previous is not None and clock(previous['score']['inputs']['assessed_at']) > now:
        raise ValueError('future candidate outcome clock refused')
    return marker, origin, previous


def _next_outcome_requirement(marker, origin, previous):
    # Determine pending sources from immutable packets and the actual issue
    # availability. Derived outcome statuses never prove packet coverage.
    if previous is None:
        hours, endpoints = {}, {}
    else:
        inputs = previous['score']['inputs']
        hours, endpoints = inputs['hour_sources'], inputs['endpoint_sources']
    available_at = clock(marker['available_at'])
    for horizon in HORIZONS:
        target = origin + timedelta(hours=horizon)
        need_hour = available_at <= target - timedelta(hours=1) and str(horizon) not in hours
        need_endpoint = str(horizon) not in endpoints
        if need_hour or need_endpoint:
            return target, horizon, need_hour, need_endpoint
    return None


def _due_origins(owner, origins, now, guard, receipt_selection=None, verified_pending=None):
    for key, ref in origins.items():
        cached = None if verified_pending is None else verified_pending.get(key)
        if cached is not None and cached[0] == ref and cached[1] <= now:
            guard()
            pending, previous = cached[2], None
        else:
            marker, origin, previous = _read_scheduled_origin(owner, key, ref, now, guard, receipt_selection)
            pending = _next_outcome_requirement(marker, origin, previous)
            if verified_pending is not None and (key in verified_pending or len(verified_pending) < MAX_ORIGINS):
                verified_pending[key] = (ref.copy(), now, pending)
        if pending is not None:
            target, horizon, need_hour, need_endpoint = pending
            if now >= target + timedelta(minutes=5):
                yield target, key, horizon, previous, need_hour, need_endpoint


def _parse_index(raw):
    index = loads(raw)
    schema = index.get('schema')
    fields = {'schema', 'cursor', 'origins'}
    if schema == ARCHIVED_SCHEMA:
        fields.add('archive')
    if (schema not in (SCHEMA, ARCHIVED_SCHEMA) or set(index) != fields
            or not isinstance(index['origins'], dict)
            or len(index['origins']) > MAX_ORIGINS
            or (index['cursor'] is not None and
                (not isinstance(index['cursor'], str) or not MARKER.fullmatch(index['cursor'])))):
        raise ValueError('bounded original candidate schedule required')
    archive = index.get('archive', {})
    if (not isinstance(archive, dict) or len(archive) > 256
            or any(not re.fullmatch(r'[a-f0-9]{2}', shard) or not isinstance(pin, str)
                   or not DIGEST.fullmatch(pin) for shard, pin in archive.items())):
        raise ValueError('bounded candidate archive shard selection required')
    return index


def _archive_page_path(owner, pin):
    if not isinstance(pin, str) or not DIGEST.fullmatch(pin):
        raise ValueError('literal candidate archive page pin required')
    return owner / 'outcomes' / (pin + '.multiday-schedule-archive-v1.json')


def _read_archive_page(owner, shard, pin):
    path = _archive_page_path(owner, pin)
    raw, _ = _private_file(path, MAX_INDEX_BYTES)
    page = loads(raw)
    if (sha256(raw).hexdigest() != pin or canonical(page) != raw
            or set(page) != {'schema', 'shard', 'entries'} or page['schema'] != ARCHIVE_PAGE_SCHEMA
            or page['shard'] != shard or not isinstance(page['entries'], dict)
            or not 1 <= len(page['entries']) <= MAX_ORIGINS):
        raise ValueError('original candidate archive page differs')
    for name, row in page['entries'].items():
        if (not MARKER.fullmatch(name) or name[:2] != shard or not isinstance(row, dict)
                or set(row) != {'retention_id', 'report_id', 'reference'}
                or any(not isinstance(row[k], str) or not DIGEST.fullmatch(row[k])
                       for k in ('retention_id', 'report_id'))):
            raise ValueError('closed archived candidate entry required')
        ref = row['reference']
        if (not isinstance(ref, dict) or set(ref) != {'marker_path', 'marker_sha256', 'report_path', 'report_sha256'}
                or any(not isinstance(ref[k], str) or not DIGEST.fullmatch(ref[k])
                       for k in ('marker_sha256', 'report_sha256'))
                or ref['marker_path'] != str(owner / 'forecasts' / name)
                or ref['report_path'] != str(owner / 'outcomes' / (ref['report_sha256'] + SUFFIX))):
            raise ValueError('literal archived candidate reference required')
    return path, page['entries']


def _load_index(path):
    try:
        raw, _ = _private_file(path, MAX_INDEX_BYTES)
    except FileNotFoundError:
        return dict(schema=SCHEMA, cursor=None, origins={})
    return _parse_index(raw)


def audit_schedule_capacity(owner_store):
    """Read the enrollment checkpoint without running discovery or scoring."""
    path = Path(owner_store) / 'outcomes' / INDEX_NAME
    try:
        raw, signature = _private_file(path, MAX_INDEX_BYTES)
    except FileNotFoundError:
        return dict(status='unavailable', reason='candidate_schedule_index_missing')
    index = _parse_index(raw)
    current, current_signature = _private_file(path, MAX_INDEX_BYTES)
    if current_signature != signature or current != raw:
        raise ValueError('candidate schedule changed during capacity inspection')
    enrolled = len(index['origins'])
    return dict(
        status='origin_limit_reached' if enrolled == MAX_ORIGINS else 'available',
        enrolled_origins=enrolled, max_origins=MAX_ORIGINS,
        remaining_origin_slots=MAX_ORIGINS - enrolled,
        index_bytes=len(raw), max_index_bytes=MAX_INDEX_BYTES,
        remaining_byte_capacity=MAX_INDEX_BYTES - len(raw),
        index_sha256=sha256(raw).hexdigest(),
    )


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


def _writer_marker_hint(owner, index):
    """Recognize a published hourly offer and verify custody at enrollment."""
    offer = read_hourly_offer(owner)
    return offer if offer is not None and offer['retention_id'] not in index['origins'] else None


def _enroll_marker(owner, index, name, guard, receipt_selection, *, offer=None, marker_pin=None):
    guard()
    path=owner/'forecasts'/name
    raw=_private_file(path,32768)[0]
    if marker_pin is not None and sha256(raw).hexdigest()!=marker_pin:
        return False
    marker=loads(raw)
    if offer is not None and any(marker.get(key)!=offer.get(key)
                                 for key in ('receipt_id','candidate_id','retention_id','available_at')):
        return False
    key=marker['retention_id']
    archived_pin = index.get('archive', {}).get(name[:2])
    if archived_pin is not None:
        _, entries = _read_archive_page(owner, name[:2], archived_pin)
        entry = entries.get(name)
        if entry is not None:
            if (entry['retention_id'] != key or key in index['origins']
                    or entry['reference']['marker_sha256'] != sha256(raw).hexdigest()):
                raise ValueError('original archived candidate membership differs')
            return True
    if key in index['origins']:
        return True
    receipt_path=Path(marker['receipt_path'])
    if receipt_path.parent!=owner/'forecasts' or receipt_path.name not in tuple(
            marker['receipt_bytes_sha256']+suffix for suffix in ('.multiday-energy-v1.json','.multiday-energy-v2.json')):
        raise ValueError('literal original candidate receipt required')
    marker_pin=sha256(raw).hexdigest()
    packed=_packed_candidate(receipt_selection,owner,path,marker_pin,guard)
    receipt=loads(_private_file(receipt_path,2*1024**2)[0]) if packed is None else packed[1]
    candidate=receipt['candidate']
    if (clock(candidate['origin']).minute!=0 or marker['available_while_fresh'] is not True
            or candidate['status']!='conditional' or (offer is not None and candidate['origin']!=offer['origin'])):
        return False
    ref=dict(marker_path=str(path),marker_sha256=marker_pin,report_path=None,report_sha256=None)
    _original(owner,ref,guard,receipt_selection)
    index['origins'][key]=ref
    return True


def _priority_marker(index, names, offered_name):
    """One optional audit hint. The original marker still has to qualify."""
    value = os.environ.get('EARTHSHIP_MULTIDAY_PRIORITY', '')
    # Archive rotation invalidates the entire list. Active references alone
    # can then tell us which of the audited omissions still need discovery.
    if not value or len(value) > 64 + 64 * 130:
        return None
    archive, *pairs = value.split(',')
    if (not 1 <= len(pairs) <= 64 or archive != identity(index.get('archive', {}))
            or not all(re.fullmatch(r'[0-9a-f]{64}:[0-9a-f]{64}', pair) for pair in pairs)):
        return None
    active = {ref.get('marker_sha256') for ref in index['origins'].values()}
    pending = []
    for pair in pairs:
        receipt, pin = pair.split(':')
        name = receipt + '.multiday-retention-v2.json'
        position = bisect_right(names, name)
        if (pin not in active and name != offered_name and position
                and names[position - 1] == name):
            pending.append((name, pin))
    if not pending:
        return None
    # A rejected digest must not consume every future priority opportunity.
    # Each discovery advances the ordinary cursor by at most four names.
    # Rotate at that stride without persisting a second cursor or skipping work.
    cursor = index.get('cursor')
    start = bisect_right(names, cursor) if cursor else 0
    return pending[(start // 4) % len(pending)]


def _discover(owner, index, guard, receipt_selection=None):
    from component_household_capacity import reader_entry_limit

    if len(index['origins']) >= MAX_ORIGINS:
        return 0
    entry_limit = reader_entry_limit('forecasts')
    names = []
    guard()
    with os.scandir(owner / 'forecasts') as entries:
        for n, entry in enumerate(entries):
            # Names only. The storage guard runs again before opening any
            # marker and before committing the index.
            if n % 64 == 0:
                guard()
            if n >= entry_limit:
                raise ValueError('candidate discovery namespace bound exhausted')
            if MARKER.fullmatch(entry.name):
                names.append(entry.name)
    guard()
    names.sort()
    start = 0 if index['cursor'] is None else bisect_right(names, index['cursor'])
    batch = (names[start:] + names[:start])[:4]
    scanned = 0
    offer=_writer_marker_hint(owner,index)
    offered_name=None
    if offer is not None:
        name=offer['receipt_id']+'.multiday-retention-v2.json'
        if name in names:
            if _enroll_marker(owner,index,name,guard,receipt_selection,offer=offer):
                offered_name=name
            scanned=1
    priority_name = None
    if len(index['origins']) < MAX_ORIGINS:
        hint = _priority_marker(index, names, offered_name)
        if hint is not None:
            name, pin = hint
            if _enroll_marker(owner, index, name, guard, receipt_selection, marker_pin=pin):
                priority_name = name
            scanned += 1
    for name in batch:
        if scanned==4 or len(index['origins'])==MAX_ORIGINS:
            break
        if name not in (offered_name, priority_name):
            _enroll_marker(owner,index,name,guard,receipt_selection)
            scanned += 1
        index['cursor']=name
    return scanned


def discover(*, owner_store, guard, reserve, receipt_selection=None):
    """Advance only the marker cursor and enroll validated immutable candidates."""
    owner = Path(owner_store)
    path = directory(owner / 'outcomes') / INDEX_NAME
    guard()
    index = _load_index(path)
    before_count, before_cursor = len(index['origins']), index['cursor']
    scanned = _discover(owner, index, guard, receipt_selection)
    enrolled = len(index['origins']) - before_count
    if enrolled or index['cursor'] != before_cursor:
        _save_index(path, index, reserve=reserve, guard=guard)
    status = 'origin_limit_reached' if len(index['origins']) == MAX_ORIGINS else 'scanned'
    return dict(status=status, scanned_markers=scanned, enrolled_origins=enrolled)


def _ready_retained_target(due, retained_packets, remaining):
    packets = {}
    for row in due:
        target, _, _, _, need_hour, need_endpoint = row
        if target not in packets:
            remaining()
            packets[target] = retained_packets(target)
        hour, endpoint = packets[target]
        if (not need_hour or hour is not None) and (not need_endpoint or endpoint is not None):
            return row, hour, endpoint
    return None


def run(*,owner_store,scratch,interpreter,clock_now,guard,remaining,reserve,connect,capture_hour,fetch_endpoint,collect_configuration,
        retained_packets=None,receipt_selection=None,scan_ready_retained=False,verified_pending=None):
    """At most four discoveries, one candidate horizon and two database reads."""
    owner=Path(owner_store);outcomes=directory(owner/'outcomes');index_path=outcomes/INDEX_NAME;guard()
    index = _load_index(index_path)
    scanned = _discover(owner, index, guard, receipt_selection) if retained_packets is None else 0
    now = clock_now()
    due_rows = _due_origins(owner, index['origins'], now, guard, receipt_selection, verified_pending)
    order = lambda row: (row[0], row[1])
    retained = None
    if retained_packets is None:
        due = min(due_rows, key=order, default=None)
    else:
        # A run that cannot acquire measurements may use a later complete
        # packet. Leave the original head pending for the next free source window.
        limit = RETAINED_LOOKAHEAD if scan_ready_retained else 1
        retained = _ready_retained_target(nsmallest(limit, due_rows, key=order), retained_packets, remaining)
        due = retained[0] if retained else None
    if due is None:
        # During a busy shared scoring window, preserve the candidate index
        # until we can actually progress with complete retained sources.
        if retained_packets is not None:
            return dict(status='deferred_existing_source_window', source_queries=0, automatic_actuation=False)
        status = 'origin_limit_reached' if len(index['origins']) == MAX_ORIGINS else 'awaiting_mature_candidate'
        if scanned or status != 'origin_limit_reached':
            _save_index(index_path,index,reserve=reserve,guard=guard)
        return dict(status=status,sampled_origins=len(index['origins']),discovered_markers=scanned,source_queries=0,automatic_actuation=False)
    target,key,h,previous,need_hour,need_endpoint=due;remaining();guard()
    if verified_pending is not None:
        # Reopen the selected report and its source before using its packets.
        marker, origin, previous = _read_scheduled_origin(owner, key, index['origins'][key], now, guard, receipt_selection)
        if _next_outcome_requirement(marker, origin, previous) != (target, h, need_hour, need_endpoint):
            raise ValueError('verified candidate requirement changed')
    hours={} if previous is None else loads(canonical(dict(rows=previous['score']['inputs']['hour_sources'])))['rows'];endpoints={} if previous is None else loads(canonical(dict(rows=previous['score']['inputs']['endpoint_sources'])))['rows']
    queries=0;deferred=[];reused=0
    if retained_packets is not None:
        _, hour, endpoint = retained
        # First outcomes can reuse complete observation packets too. Their
        # configuration comes from the same bounded local files as direct
        # scoring and is captured only after the packets are available.
        configuration = (collect_configuration(remaining=remaining).to_dict() if previous is None
                         else previous['score']['inputs']['outcome_configuration'])
        if configuration is None:
            return dict(status='deferred_existing_source_window', source_queries=0, automatic_actuation=False)
        if need_hour:
            hours[str(h)] = hour
            reused += 1
        if need_endpoint:
            endpoints[str(h)] = endpoint
            reused += 1
    else:
        if need_hour:
            queries+=1
            try:hours[str(h)]=capture_hour(connect=connect,start=target-timedelta(hours=1),end=target,clock=clock_now,remaining=remaining)
            except Exception as error:deferred.append(type(error).__name__)
        if need_endpoint:
            queries+=1
            try:endpoints[str(h)]=fetch_endpoint(lambda:connect(remaining=remaining),target_at=target,remaining=remaining,clock=clock_now)
            except Exception as error:deferred.append(type(error).__name__)
        configuration=collect_configuration(remaining=remaining).to_dict()
    assessed=clock_now();ref=index['origins'][key]
    packed = _packed_candidate(receipt_selection,owner,Path(ref['marker_path']),ref['marker_sha256'],guard)
    report=seal_retained_outcomes(packed_candidate=packed,owner_store=owner,marker_path=Path(ref['marker_path']),marker_sha256=ref['marker_sha256'],interpreter=interpreter,scratch=scratch,
        hour_sources=hours,endpoint_sources=endpoints,outcome_configuration=configuration,assessed_at=assessed,guard=guard,replay_timeout_seconds=max(1,min(15,int(remaining()))))
    _retain_runtime(report['dispatch_runtime_manifest'],owner=owner,reserve=reserve,guard=guard)
    raw=canonical(report);compressed=gzip.compress(raw,compresslevel=3,mtime=0);pin=sha256(compressed).hexdigest();path=outcomes/(pin+SUFFIX)
    guard();reserve(len(compressed)+16384);_immutable(path,compressed)
    if _private_file(path,MAX_BYTES+327680)[0]!=compressed:raise ValueError('candidate outcome report readback differs')
    ref.update(report_path=str(path),report_sha256=pin);_save_index(index_path,index,reserve=reserve,guard=guard)
    result = dict(status='candidate_outcome_retained',sampled_origins=len(index['origins']),retention_id=key,horizon_hours=h,report_id=report['report_id'],source_queries=queries,deferred_source_reasons=deferred,automatic_actuation=False)
    if reused:
        result['source_packets_reused'] = reused
    if packed is not None:
        result['receipt_selection_id'] = receipt_selection.id
    return result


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


def _sync_index_directory(path):
    directory_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)


def _save_index(path,index,*,reserve,guard):
    raw=canonical(index)
    if len(raw)>MAX_INDEX_BYTES:raise ValueError('bounded candidate index required')
    guard();reserve(len(raw)+16384);save(path,index)
    _sync_index_directory(path)
    if _private_file(path,MAX_INDEX_BYTES)[0]!=raw:raise ValueError('candidate index readback differs')
    guard()
