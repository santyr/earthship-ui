"""Private lossless weather originals and actual shared-root readback receipts.

These objects share the existing state's archive quota and writer lock. They
never create an OpenHAB emission or renew original forecast/model clocks.
"""
from .state_storage import OPPORTUNITY_FILES,MAX_DIRECTORY_OBJECTS
from .state_storage import MAX_ARCHIVE_BYTES
import base64,gzip,io,os,secrets,stat,shutil
from .state_storage import acquire_publication_lock
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from hashlib import sha256
from .codec import canonical,loads,identity
from .state_fields import clock,DIGEST
from .state_storage import entries,MAX_ARCHIVE_OBJECTS as MAX_OBJECTS,recover_pending_links
from .state_storage import read_private_file as _read_private_original,require_private_directory as _directory

MAX_ORIGINAL=16*1024**2
THERMAL_RESULT_HANDOFF='earthship-retained-thermal-result/v1'
THERMAL_RESULT_HANDOFF_V2='earthship-retained-thermal-result/v2'
_INPUT_READS=ContextVar('household_retained_input_reads',default=None)
_ORIGINAL_VALIDATIONS=ContextVar('household_original_validations',default=None)
_ORIGINAL_READ_GUARDS=ContextVar('household_original_read_guards',default=())
_PACKED_INPUT_CUSTODY=ContextVar('household_packed_input_custody',default=None)
_PACKED_ARCHIVE_ACCOUNTING=ContextVar('household_packed_archive_accounting',default=None)
FIELDS=set('schema evidence_id weather_id input_snapshot_id plan_receipt_sha256 native_forecast provider production production_available_by configuration_originals configuration_sha256s numerical_policy runtime_manifest automatic_actuation'.split())
FIELDS_V2=(FIELDS-{'plan_receipt_sha256'})|{'source_receipt_sha256','source_receipt','input_snapshot','frozen_inputs','input_retention'}


@contextmanager
def original_read_guard(check):
    """Scope additional original-custody checks without changing file identities."""
    checks=_ORIGINAL_READ_GUARDS.get()
    if not callable(check) or len(checks)>=8:raise ValueError('bounded original read guard required')
    token=_ORIGINAL_READ_GUARDS.set((*checks,check))
    try:yield
    finally:_ORIGINAL_READ_GUARDS.reset(token)


@contextmanager
def retained_blob_custody(custody):
    """Read retained inputs through one explicitly pinned private archive."""
    from .weather_blob_pack import PackedWeatherBlobCustody, PackedWeatherBlobIndex
    if not isinstance(custody,(PackedWeatherBlobCustody,PackedWeatherBlobIndex)) or _PACKED_INPUT_CUSTODY.get() is not None:
        raise ValueError('one explicit packed weather custody required')
    token=_PACKED_INPUT_CUSTODY.set(custody)
    try:yield
    finally:_PACKED_INPUT_CUSTODY.reset(token)


@contextmanager
def packed_archive_publication(store,index,*,guard,verify_selection=lambda:None):
    """Use the same pinned index for original reads and publication charges."""
    from .weather_blob_pack import PackedWeatherBlobIndex
    root=Path(store)
    if (not isinstance(index,PackedWeatherBlobIndex) or not callable(guard) or not callable(verify_selection)
            or _PACKED_ARCHIVE_ACCOUNTING.get() is not None):
        raise ValueError('one pinned packed publication archive required')
    index.covers(root,'0'*64)
    with retained_blob_custody(index):
        token=_PACKED_ARCHIVE_ACCOUNTING.set((root,index,guard,verify_selection))
        try:yield
        finally:_PACKED_ARCHIVE_ACCOUNTING.reset(token)


def _checked_packed_archive(root,selected):
    scope,index,guard,verify_selection=selected
    if Path(root)!=scope:
        raise ValueError('packed publication archive namespace changed')
    verify_selection()
    return scope,index,guard


def _check_packed_archive_limits(root,*,reserve,ordinary_objects,packed_objects):
    if ordinary_objects+packed_objects+reserve>MAX_OBJECTS:
        raise ValueError('state archive object-count budget exhausted')
    disk=os.statvfs(root)
    if disk.f_favail<reserve:
        raise ValueError('state archive inode reserve unavailable')


def _packed_archive_charges(root,*,reserve,ordinary_objects,scan_guard=None):
    selected=_PACKED_ARCHIVE_ACCOUNTING.get()
    if selected is None:return ()
    from .packed_archive_admission import packed_archive_files
    scope,index,guard=_checked_packed_archive(root,selected)
    def check():
        if scan_guard is not None:scan_guard()
        guard()
    standby,packed=packed_archive_files(scope,index,guard=check)
    _check_packed_archive_limits(scope,reserve=reserve,ordinary_objects=ordinary_objects,
                                 packed_objects=len(standby)+len(packed))
    return (*standby,*packed)


def archive_monitoring_scope(root):
    """Identify the charged namespace while the archive read lock is held."""
    from .state_reader_lease import PACKED_HANDOFF_LOCK
    root=Path(root)
    selected=_PACKED_ARCHIVE_ACCOUNTING.get()
    if selected is not None:
        if selected[0]!=root:
            raise ValueError('packed archive monitoring namespace changed')
        return 'packed_and_loose'
    for name in ('standby-weather-blobs',PACKED_HANDOFF_LOCK):
        try:(root/name).lstat()
        except FileNotFoundError:continue
        raise ValueError('packed archive health requires the pinned rollover selection')
    return 'loose'


def archive_monitoring_packed_groups(root,*,ordinary_objects,guard):
    selected=_PACKED_ARCHIVE_ACCOUNTING.get()
    if selected is None:
        return {}
    from .packed_archive_admission import packed_archive_group_totals
    root,index,check_owner=_checked_packed_archive(root,selected)
    def check():
        guard()
        check_owner()
    standby,packed=packed_archive_group_totals(root,index,guard=check)
    _check_packed_archive_limits(root,reserve=0,ordinary_objects=ordinary_objects,
                                 packed_objects=standby[0]+packed[0])
    return {name:dict(objects=objects,bytes=size) for name,(objects,size) in
            (('standby-weather-blobs',standby),('archive-custody',packed)) if objects}


def _private_file(path,*args,**kwargs):
    checks=_ORIGINAL_READ_GUARDS.get()
    for check in checks:check(Path(path))
    result=_read_private_original(path,*args,**kwargs)
    for check in checks:check(Path(path))
    return result


def _input_blob_signature(path):
    info=Path(path).lstat()
    return [info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns]


def read_weather_blob(store,pin,maximum):
    """Read a content-addressed original wrapper through the selected custody."""
    if not isinstance(pin,str) or not DIGEST.fullmatch(pin):
        raise ValueError('original weather blob identity required')
    path=Path(store)/'weather-blobs'/(pin+'.json')
    custody=_PACKED_INPUT_CUSTODY.get()
    if custody is None or not custody.covers(store,pin):
        return _private_file(path,maximum)[0]
    checks=_ORIGINAL_READ_GUARDS.get()
    for check in checks:check(path)
    raw=custody.read_wrapper(store,pin)
    if len(raw)>maximum:raise ValueError('bounded original weather wrapper required')
    for check in checks:check(path)
    return raw


def retained_blob_signature(store,pin):
    """Preserve original inode and timestamp evidence during private replay."""
    if not isinstance(pin,str) or not DIGEST.fullmatch(pin):
        raise ValueError('original weather blob identity required')
    custody=_PACKED_INPUT_CUSTODY.get()
    if custody is not None and custody.covers(store,pin):
        return custody.input_signature(store,pin)
    return _input_blob_signature(Path(store)/'weather-blobs'/(pin+'.json'))


def read_weather_blob_for_retention(store,pin,maximum):
    """A selected packed member already owns this original on a retry."""
    if not isinstance(pin,str) or not DIGEST.fullmatch(pin):
        raise ValueError('original weather blob identity required')
    selected=_PACKED_ARCHIVE_ACCOUNTING.get()
    path=Path(store)/'weather-blobs'/(pin+'.json')
    if selected is not None:
        root,index,_,_=selected
        if Path(store)!=root:
            raise ValueError('packed publication archive namespace changed')
        try:
            packed=read_weather_blob(root,pin,maximum) if index.covers(root,pin) else None
        except FileNotFoundError as error:
            raise ValueError('selected packed weather original unavailable') from error
        if packed is not None:
            try:loose=_private_file(path,maximum)[0]
            except FileNotFoundError:return packed
            if loose!=packed:raise ValueError('loose original differs from packed weather custody')
            return packed
    return _private_file(path,maximum)[0]


def weather_blob_signature_for_retention(store,pin):
    if _PACKED_ARCHIVE_ACCOUNTING.get() is None:
        return _input_blob_signature(Path(store)/'weather-blobs'/(pin+'.json'))
    return retained_blob_signature(store,pin)


def validate_input_retention(reference,frozen):
    return _validate_input_retention(reference,frozen,schema='earthship-retained-weather-inputs/v1')


def _validate_input_retention(reference,frozen,*,schema):
    value=frozen.to_dict()
    if (not isinstance(reference,dict) or set(reference)!=set('schema inputs_id blob_sha256 blob_signature retained_at receipt_id'.split()) or
            reference['schema']!=schema or
            reference['receipt_id']!=identity({k:v for k,v in reference.items() if k!='receipt_id'}) or
            reference['inputs_id']!=value['inputs_id'] or reference['blob_sha256']!=sha256(frozen.content).hexdigest()):
        raise ValueError('original retained weather inputs receipt differs')
    if not clock(value['captured_at'])<=clock(reference['retained_at'])<=clock(value['native_forecast']['origin']):
        raise ValueError('weather inputs were not retained before issue')
    signature=reference['blob_signature']
    if not isinstance(signature,list) or len(signature)!=5 or any(type(v) is not int or v<0 for v in signature):
        raise ValueError('original retained blob signature required')
    if max(signature[-2:])>int(clock(reference['retained_at']).timestamp()*1_000_000_000):
        raise ValueError('weather input file was created or changed after retention receipt')
    return reference


def retain_weather_inputs(frozen,*,store,clock_now,guard,maximum_store_bytes=16*1024**2):
    """Retain pre-issue inputs under the existing publication lock and quota.

    No pointer, source selection or inference runs here. The returned receipt
    records actual immutable readback, independently of input acquisition time.
    """
    from .frozen_weather import FrozenWeatherInputs
    if not isinstance(frozen,FrozenWeatherInputs):raise ValueError('original frozen weather inputs required')
    reference=_retain_input_blob(frozen,store=store,clock_now=clock_now,guard=guard,maximum_store_bytes=maximum_store_bytes,
        schema='earthship-retained-weather-inputs/v1')
    # Seed only after actual immutable readback and the terminal guard. Readers
    # still reopen/hash the blob; they need not reconstruct this exact capsule.
    if type(frozen) is FrozenWeatherInputs:
        _remember_input(_input_read_key(store,reference,'weather'),frozen)
    return reference


def encode_input_blob(raw):
    """Existing lossless blob format, shared by bounded input owners."""
    from .weather_blob_storage import _pack
    if type(raw) is not bytes or not 1<=len(raw)<=MAX_ORIGINAL:
        raise ValueError('bounded original input bytes required')
    encoded=canonical(dict(schema='earthship-weather-original-blob/v1',bytes_sha256=sha256(raw).hexdigest(),
        uncompressed_bytes=len(raw),gzip_base64=_pack(raw)))
    if len(encoded)>MAX_ORIGINAL:raise ValueError('bounded weather input blob required')
    return encoded


def validate_thermal_result_handoff(reference,thermal):
    fields=set('schema thermal_id inputs_id input_capsule_sha256 blob_sha256 blob_signature retained_at receipt_id'.split())
    common=isinstance(reference,dict) and reference.get('schema')==THERMAL_RESULT_HANDOFF_V2
    if common:fields.add('weather_input_retention')
    weather=reference.get('weather_input_retention') if common else None
    if common:_thermal_weather_retention(weather,thermal)
    if (not isinstance(reference,dict) or set(reference)!=fields or reference['schema'] not in (THERMAL_RESULT_HANDOFF,THERMAL_RESULT_HANDOFF_V2) or
            reference['receipt_id']!=identity({k:v for k,v in reference.items() if k!='receipt_id'}) or
            reference['thermal_id']!=thermal['thermal_id'] or reference['inputs_id']!=thermal['inputs_id'] or
            not isinstance(reference['input_capsule_sha256'],str) or not DIGEST.fullmatch(reference['input_capsule_sha256']) or
            reference['blob_sha256']!=sha256(canonical(_thermal_result_payload(thermal,reference['input_capsule_sha256'],weather_retention=weather))).hexdigest()):
        raise ValueError('same original thermal result handoff required')
    _thermal_blob_reference({k:reference[k] for k in ('blob_sha256','blob_signature')})
    retained=clock(reference['retained_at'])
    if (not clock(thermal['computed_at'])<=retained or
            max(reference['blob_signature'][-2:])>int(retained.timestamp()*1_000_000_000)):
        raise ValueError('actual thermal result retention clock required')
    from thermal_model.origin_capture import _temperatures
    capture=thermal['capture']
    _temperatures(capture['inputs']['origin_temperatures'],capture['inputs']['current'],
        issued_at=clock(capture['issued_at']),published_at=retained,version=2)
    return reference


def _thermal_weather_retention(reference,thermal):
    """Bind a literal original preissue receipt; never synthesize a new one."""
    from .common_thermal_weather import CAPTURE_SCHEMA
    capture=thermal['capture'];parent=capture.get('weather_parent')
    if (capture['schema']!=CAPTURE_SCHEMA or not isinstance(parent,dict) or
            not isinstance(reference,dict) or set(reference)!=set('schema inputs_id blob_sha256 blob_signature retained_at receipt_id'.split()) or
            reference['schema']!='earthship-retained-weather-inputs/v1' or
            reference['receipt_id']!=identity({k:v for k,v in reference.items() if k!='receipt_id'}) or
            reference['inputs_id']!=parent['prefix']['inputs_id'] or
            not clock(reference['retained_at'])<=clock(parent['prefix']['origin'])<=clock(parent['prefix']['computed_at'])):
        raise ValueError('original preissue weather retention required for thermal handoff')
    _thermal_blob_reference({k:reference[k] for k in ('blob_sha256','blob_signature')})
    if max(reference['blob_signature'][-2:])>int(clock(reference['retained_at']).timestamp()*1_000_000_000):
        raise ValueError('original preissue weather input custody required')
    return reference


def _thermal_result_payload(thermal,capsule,*,weather_retention=None):
    # V1 preserves legacy bytes. V2 also retains the derived weather parent:
    # its postissue computation clock cannot be recovered from preissue inputs.
    capture=thermal['capture']
    value=dict(schema='earthship-thermal-result-original/v1',input_capsule_sha256=capsule,
        thermal_id=thermal['thermal_id'],inputs_id=thermal['inputs_id'],input_snapshot_id=thermal['input_snapshot_id'],
        source_receipt_sha256=thermal['source_receipt_sha256'],execution_runtime=thermal['execution_runtime'],
        capture_sha256=capture['capture_sha256'],issued_at=capture['issued_at'],capture_published_at=capture['published_at'],
        computed_at=thermal['computed_at'],output=capture['output'],automatic_actuation=False)
    if weather_retention is not None:
        _thermal_weather_retention(weather_retention,thermal)
        value.update(schema='earthship-thermal-result-original/v2',weather_parent=capture['weather_parent'],weather_input_retention=weather_retention)
    return value


def retain_thermal_result(thermal,frozen,*,store,clock_now,guard,maximum_store_bytes,weather=None,weather_retention=None):
    """Deliver one genuine thermal result before its source receipt expires.

    This is an internal immutable domain handoff, not an OpenHAB emission or
    the later combined root commit. It shares the existing bucket/lock/quota.
    """
    from .thermal_inputs import validate_thermal_preparation,THERMAL_PREPARATION_SCHEMA,THERMAL_PREPARATION_SCHEMA_V2,THERMAL_PREPARATION_SCHEMA_V3,THERMAL_PREPARATION_SCHEMA_V4
    validate_thermal_preparation(thermal,frozen,weather=weather)
    if thermal['schema'] not in (THERMAL_PREPARATION_SCHEMA,THERMAL_PREPARATION_SCHEMA_V3):
        raise ValueError('unhanded original thermal preparation required')
    common=thermal['schema']==THERMAL_PREPARATION_SCHEMA_V3
    if common:
        _thermal_weather_retention(weather_retention,thermal)
        validate_input_retention(weather_retention,weather)
        if read_weather_inputs(store,weather_retention).content!=weather.content:
            raise ValueError('literal original weather input custody required')
    elif weather_retention is not None:raise ValueError('weather retention requires a common thermal parent')
    from thermal_model.origin_capture import _temperatures
    capture=thermal['capture']
    def check():
        guard();now=clock_now()
        _temperatures(capture['inputs']['origin_temperatures'],capture['inputs']['current'],
            issued_at=clock(capture['issued_at']),published_at=now,version=2)
    if type(maximum_store_bytes) is not int or not 1<=maximum_store_bytes<=MAX_ARCHIVE_BYTES:
        raise ValueError('bounded state retention budget required')
    check();capsule=sha256(frozen.content).hexdigest()
    raw=canonical(_thermal_result_payload(thermal,capsule,weather_retention=weather_retention));pin=sha256(raw).hexdigest();encoded=encode_input_blob(raw)
    root=Path(store);_directory(root);blobs=root/'weather-blobs';_directory(blobs)
    fd=os.open(root/'publication.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
    try:
        acquire_publication_lock(fd,guard=check)
        recover_pending_links(blobs,maximum=MAX_ORIGINAL);target=blobs/(pin+'.json')
        try:old=read_weather_blob_for_retention(root,pin,MAX_ORIGINAL)
        except FileNotFoundError:old=None
        if old is not None:raise ValueError('thermal result already handed off; preserve its original receipt')
        if archive_size(root,reserve=1)+len(encoded)>maximum_store_bytes:
            raise ValueError('state retention budget exhausted; preserve thermal originals')
        check();retain_under_lock(target,encoded);check()
        if _private_file(target,MAX_ORIGINAL)[0]!=encoded:raise ValueError('thermal result readback differs')
        ref=dict(schema=THERMAL_RESULT_HANDOFF_V2 if common else THERMAL_RESULT_HANDOFF,thermal_id=thermal['thermal_id'],inputs_id=thermal['inputs_id'],
            input_capsule_sha256=capsule,blob_sha256=pin,blob_signature=_input_blob_signature(target),retained_at=clock_now().isoformat())
        if common:ref['weather_input_retention']=loads(canonical(weather_retention))
        ref['receipt_id']=identity(ref);validate_thermal_result_handoff(ref,thermal);check()
        handed_schema=THERMAL_PREPARATION_SCHEMA_V4 if thermal['schema']==THERMAL_PREPARATION_SCHEMA_V3 else THERMAL_PREPARATION_SCHEMA_V2
        value=loads(canonical(thermal));value.update(schema=handed_schema,handoff=ref);value.pop('thermal_id')
        value['thermal_id']=identity(value);validate_thermal_preparation(value,frozen,weather=weather)
        return value
    finally:os.close(fd)


def read_thermal_result_handoff(store,thermal):
    from .thermal_inputs import thermal_before_handoff
    bare=thermal_before_handoff(thermal);reference=thermal['handoff']
    validate_thermal_result_handoff(reference,bare)
    weather_retention=reference.get('weather_input_retention')
    if weather_retention is not None:read_weather_inputs(store,weather_retention)
    if _read_input_blob(store,reference)!=canonical(_thermal_result_payload(bare,reference['input_capsule_sha256'],weather_retention=weather_retention)):
        raise ValueError('original thermal handoff bytes differ')
    return bare


def _retain_input_blob(frozen,*,store,clock_now,guard,maximum_store_bytes,schema):
    if type(maximum_store_bytes) is not int or not 1<=maximum_store_bytes<=MAX_ARCHIVE_BYTES:raise ValueError('bounded state retention budget required')
    value=frozen.to_dict();origin=clock(value['native_forecast']['origin'])
    def check():
        guard()
        if not clock(value['captured_at'])<=clock(clock_now().isoformat())<=origin:raise ValueError('pre-issue weather retention opportunity elapsed or future')
    check();pin=sha256(frozen.content).hexdigest()
    encoded=encode_input_blob(frozen.content)
    root=Path(store);root.mkdir(mode=0o700,parents=True,exist_ok=True);_directory(root)
    blobs=root/'weather-blobs';blobs.mkdir(mode=0o700,exist_ok=True);_directory(blobs)
    fd=os.open(root/'publication.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
    try:
        acquire_publication_lock(fd,guard=check)
        recover_pending_links(blobs,maximum=MAX_ORIGINAL)
        target=blobs/(pin+'.json')
        try:old=read_weather_blob_for_retention(root,pin,MAX_ORIGINAL)
        except FileNotFoundError:old=None
        if old is not None and old!=encoded:raise ValueError('immutable weather input blob differs')
        additional=0 if old is not None else len(encoded)
        if archive_size(root,reserve=int(old is None))+additional>maximum_store_bytes:
            raise ValueError('state retention budget exhausted; retain replay originals')
        check();retain_under_lock(target,encoded);check()
        if read_weather_blob_for_retention(root,pin,MAX_ORIGINAL)!=encoded:raise ValueError('weather input readback differs')
        reference=dict(schema=schema,inputs_id=value['inputs_id'],
            blob_sha256=pin,blob_signature=weather_blob_signature_for_retention(root,pin),retained_at=clock_now().isoformat())
        reference['receipt_id']=identity(reference);_validate_input_retention(reference,frozen,schema=schema);check()
        return reference
    finally:os.close(fd)


@contextmanager
def retained_input_reads():
    """Reuse validated decoding inside one bounded intake operation, never original reads.

    Every access still reads and hashes the actual bytes and verifies their
    inode/size/mtime/ctime signature. Only the pure validation of identical
    decoded capsules is reused. Forecast, weather and thermal capsules share
    the unchanged two-MAX_ORIGINAL byte budget. Nine slots cover the current,
    prior and reused extended-PV backbone origins without evicting a domain set.
    Exceptions and scope exit discard the entire cache.
    """
    if _INPUT_READS.get() is not None:
        yield
        return
    from .source_handoff import retained_geometry_reads
    from .frozen_weather import retained_weather_projections
    token=_INPUT_READS.set({});validation_token=_ORIGINAL_VALIDATIONS.set({})
    try:
        with retained_geometry_reads(),retained_weather_projections():yield
    finally:
        _ORIGINAL_VALIDATIONS.reset(validation_token);_INPUT_READS.reset(token)


def _input_read_key(store,reference,kind):return kind,str(Path(store)),canonical(reference)


def _remember_input(key,frozen):
    cache=_INPUT_READS.get()
    def size(value):return len(value.content)+sum(len(raw) for _,raw in getattr(value,'source_buffers',()))
    if cache is not None and len(cache)<9 and sum(size(v) for v in cache.values())+size(frozen)<=2*MAX_ORIGINAL:
        cache[key]=frozen


def read_weather_inputs(store,reference):
    from .frozen_weather import FrozenWeatherInputs
    raw=_read_input_blob(store,reference)
    key=_input_read_key(store,reference,'weather');cache=_INPUT_READS.get()
    frozen=None if cache is None else cache.get(key)
    if frozen is None or frozen.content!=raw:frozen=FrozenWeatherInputs(raw)
    validate_input_retention(reference,frozen);_remember_input(key,frozen)
    return frozen


def _read_input_blob(store,reference):
    from .weather_blob_storage import _unpack
    if not isinstance(reference,dict) or not isinstance(reference.get('blob_sha256'),str) or not DIGEST.fullmatch(reference['blob_sha256']):
        raise ValueError('original weather input blob reference required')
    pin=reference['blob_sha256'];path=Path(store)/'weather-blobs'/(pin+'.json')
    custody=_PACKED_INPUT_CUSTODY.get()
    if custody is not None and custody.covers(store,pin):
        checks=_ORIGINAL_READ_GUARDS.get()
        for check in checks:check(path)
        raw=custody.read_input(store,reference)
        for check in checks:check(path)
        return raw
    before=_input_blob_signature(path);blob=loads(_private_file(path,MAX_ORIGINAL)[0])
    if before!=_input_blob_signature(path) or before!=reference.get('blob_signature'):raise ValueError('retained weather input file changed')
    if (not isinstance(blob,dict) or set(blob)!=set('schema bytes_sha256 uncompressed_bytes gzip_base64'.split()) or
            blob['schema']!='earthship-weather-original-blob/v1' or blob['bytes_sha256']!=pin or
            type(blob['uncompressed_bytes']) is not int or not 1<=blob['uncompressed_bytes']<=MAX_ORIGINAL):
        raise ValueError('original weather input blob differs')
    raw=_unpack(blob['gzip_base64'])
    if len(raw)!=blob['uncompressed_bytes'] or sha256(raw).hexdigest()!=pin:raise ValueError('original weather input bytes differ')
    return raw


def retain_forecast_inputs(frozen,*,store,clock_now,guard,maximum_store_bytes=16*1024**2):
    from .source_handoff import FrozenForecastIntake
    if not isinstance(frozen,FrozenForecastIntake):raise ValueError('original frozen forecast intake required')
    value=frozen.to_dict()
    if value.get('thermal_retention') is not None:
        weather=None if value['weather_retention'] is None else read_weather_inputs(store,value['weather_retention'])
        frozen.validate_thermal(read_thermal_inputs(store,value['thermal_retention'],guard=guard),weather)
    return _retain_input_blob(frozen,store=store,clock_now=clock_now,guard=guard,maximum_store_bytes=maximum_store_bytes,
        schema='earthship-retained-forecast-inputs/v1')


def read_forecast_inputs(store,reference):
    from .source_handoff import FrozenForecastIntake
    raw=_read_input_blob(store,reference)
    key=_input_read_key(store,reference,'forecast');cache=_INPUT_READS.get()
    previous=None if cache is None else cache.get(key)
    frozen=previous if previous is not None and previous.content==raw else FrozenForecastIntake(raw)
    _validate_input_retention(reference,frozen,schema='earthship-retained-forecast-inputs/v1')
    value=frozen.to_dict();weather=None if value['weather_retention'] is None else read_weather_inputs(store,value['weather_retention'])
    if frozen is not previous:frozen.validate_weather(weather)
    if value.get('thermal_retention') is not None:
        thermal=read_thermal_inputs(store,value['thermal_retention'])
        # The cached forecast was admitted only after this exact parent binding
        # passed. Restore every referenced original above/below on every access;
        # reuse only the pure relationship check for identical immutable bytes.
        if frozen is not previous:frozen.validate_thermal(thermal,weather)
    _remember_input(key,frozen)
    return frozen


def source_temperature_contexts(receipt):
    """Reuse the retained native query; never substitute storage for event time.

    The existing temperature model's context uses explicitly named receipt
    metadata. Physical measurement fields still retain observed_at=None.
    The source consumer must qualify the original decoder before publication.
    """
    try:return _source_temperature_contexts(receipt)
    except (KeyError,TypeError,AttributeError,IndexError) as error:
        raise ValueError('malformed original outdoor receipt context') from error


def _source_temperature_contexts(receipt):
    from weather_learning.probabilistic_issue import temperature_context
    refrow=receipt['snapshot']['domains'].get('weather',{}).get('outdoor_temperature')
    if refrow is None or refrow.get('value') is None or refrow.get('reason') is not None:return {}
    ref=refrow.get('evidence')
    if ref is None or ref.get('quality')!='qualified' or len(ref.get('parent_digests',[]))!=1:return {}
    sources=receipt['inputs']['bundle']['base_inputs']['sources']
    originals=[s for s in sources if s['kind']=='native_temperature' and s['source_role']=='outdoor_temperature']
    if len(originals)!=1:raise ValueError('one original outdoor query required')
    original=originals[0]
    if (original['source_identity']!='Weather_Temperature_Evidence_JSON:outdoor' or
            ref['source_identity']!=original['source_identity'] or original['expected_epoch']!=ref['hardware_epoch'] or
            original['expected_sha256']!=ref['digest'] or not isinstance(original['raw'],str) or
            sha256(original['raw'].encode()).hexdigest()!=original['expected_sha256']):
        raise ValueError('original outdoor query digest differs')
    query=loads(original['raw'])
    from daily_temperature_runtime import SOURCE_POLICY
    if (query.get('schema')!='earthship-native-temperature-query-sources/v1' or query.get('release_authority') is not False or
            query.get('stream')!='outdoor' or query.get('policy')!=SOURCE_POLICY or query.get('sensor_epoch')!=ref['hardware_epoch'] or
            len(query.get('targets',[]))!=1):raise ValueError('original outdoor target required')
    originals=[raw for at,raw in query.get('native_rows',[]) if at==ref['available_at'] and isinstance(raw,str)
        and sha256(raw.encode()).hexdigest()==ref['parent_digests'][0]]
    if len(originals)!=1:raise ValueError('original outdoor persistence row differs')
    envelope=loads(originals[0]);record=envelope.get('records',{}).get('outdoor',{})
    if (envelope.get('version')!=2 or envelope.get('streamEpoch')!=ref['source_epoch'] or
            record.get('version')!=2 or record.get('streamEpoch')!=ref['source_epoch'] or
            record.get('sensorEpoch')!=ref['hardware_epoch'] or record.get('model')!=SOURCE_POLICY['model'] or
            record.get('sensorId')!=SOURCE_POLICY['sensor_id'] or record.get('field')!='tempf' or
            record.get('status')!='valid' or record.get('reason')!='accepted' or
            record.get('recordedAt')!=ref['received_at'] or record.get('receivedAt')!=ref['received_at'] or
            record.get('validUntil')!=ref['valid_until'] or record.get('temperatureF')!=refrow['value']):
        raise ValueError('original outdoor receipt metadata differs')
    metadata=dict(temperatureF=refrow['value'],receivedAt=ref['received_at'],storedAt=ref['available_at'],
        validUntil=ref['valid_until'],streamEpoch=ref['source_epoch'],sensorEpoch=ref['hardware_epoch'],
        snapshotSha256=ref['parent_digests'][0],receiptVersion=2)
    acquired=clock(receipt['inputs']['bundle']['base_inputs']['created_at'])
    return {'temperature':temperature_context(metadata,sampled_at=clock(query['targets'][0]),
        acquired_at=acquired,sensor_epoch=ref['hardware_epoch'])}


def validate_independent_inputs(value):
    """Bind original receipt interpretation and context; no decoder inference."""
    try:return _validate_independent_inputs(value)
    except (KeyError,TypeError,AttributeError,IndexError) as error:
        raise ValueError('malformed independent weather input custody') from error


def _validate_independent_inputs(value):
    from .frozen_weather import FrozenWeatherInputs
    from .state_fields import restore_shared_snapshot
    from .state_sources import snapshot_from_legacy
    from .power_snapshot import RECEIPT_FIELDS,MAX_BYTES
    original_frozen=FrozenWeatherInputs(canonical(value['frozen_inputs']));frozen=original_frozen.to_dict()
    validate_input_retention(value['input_retention'],original_frozen)
    receipt=value['source_receipt'];snapshot=value['input_snapshot']
    if (not isinstance(receipt,dict) or set(receipt)!=RECEIPT_FIELDS or
            receipt['schema']!='earthship-household-power-snapshot-receipt/v1' or receipt['automatic_actuation'] is not False or
            len(canonical(receipt))>MAX_BYTES or
            receipt['receipt_sha256']!=identity({k:v for k,v in receipt.items() if k!='receipt_sha256'})):
        raise ValueError('original independent source receipt required')
    if any(frozen[k]!=value[k] for k in ('input_snapshot_id','source_receipt_sha256','native_forecast','provider')):
        raise ValueError('frozen weather original dependencies differ')
    if receipt['receipt_sha256']!=value['source_receipt_sha256']:raise ValueError('independent source receipt identity differs')
    if value['production_available_by']!=frozen['inputs_available_by']:raise ValueError('independent input cutoff differs')
    if snapshot['snapshot_id']!=value['input_snapshot_id']:raise ValueError('original independent snapshot identity differs')
    restore_shared_snapshot(snapshot)
    if not clock(snapshot['as_of'])<=clock(snapshot['known_at'])<=clock(frozen['captured_at']):raise ValueError('independent snapshot unavailable before freeze')
    rebuilt=snapshot_from_legacy(receipt['snapshot'],known_at=snapshot['known_at'],code_revision=snapshot['code_revision'],
        include_unavailable=True,source_only=True).to_dict()
    if rebuilt!=snapshot:raise ValueError('independent source snapshot interpretation differs')
    # Explicit omission is the existing named raw fallback, never a fabricated
    # successful local measurement. Supplied contexts must match the originals.
    if frozen['origin_contexts']:
        expected={k:v.to_dict() for k,v in source_temperature_contexts(receipt).items()}
        if any(expected.get(k)!=v for k,v in frozen['origin_contexts'].items()):raise ValueError('independent temperature context differs from source receipt')
    authority=frozen['authority']
    if (authority['configuration_sha256s']!=value['configuration_sha256s'] or
            authority['runtime_manifest']!=value['runtime_manifest']):raise ValueError('independent weather authority differs')
    models=value['production']['model_originals'];admissions=value['production']['admissions']
    actual={(pin,admissions[pin]['admission_sha256']) for pin in models}
    if len(authority['models'])!=len(actual) or actual!={(m['bundle_sha256'],m['admission_sha256']) for m in authority['models']}:
        raise ValueError('independent selected model membership differs')
    original_contexts=value['production']['origin_contexts']
    if {k:v for k,v in original_contexts.items() if k!='wind'}!=frozen['origin_contexts']:
        raise ValueError('independent production context differs')


def _original_validation_input(kind,value):
    if kind not in ('weather_original','extended_pv_descriptor'):
        raise ValueError('explicit pure original validation kind required')
    if _ORIGINAL_VALIDATIONS.get() is None:return None,value
    raw=canonical({'inputs':value})
    if len(raw)>2*MAX_ORIGINAL:return None,value
    # Key and validation consume one detached snapshot of caller-owned input.
    return (kind,sha256(raw).digest()),loads(raw)['inputs']


def _original_validation_key(kind,value):
    return _original_validation_input(kind,value)[0]


def _original_validation_result(key):
    cache=_ORIGINAL_VALIDATIONS.get()
    return None if key is None or cache is None else cache.get(key)


def _remember_original_validation(key,encoded):
    if type(encoded) is not bytes:raise ValueError('immutable validation result required')
    cache=_ORIGINAL_VALIDATIONS.get()
    # Only pure successful validation/results; no file admission or model run.
    # Inputs are hashed in full. Small detached results share a 64-KiB bound.
    if key is not None and cache is not None and len(cache)<16 and sum(map(len,cache.values()))+len(encoded)<=65536:
        cache[key]=encoded


def validate_weather_original(value,weather):
    key,originals=_original_validation_input('weather_original',[value,weather])
    value,weather=originals
    if _original_validation_result(key) is not None:return value
    result=_validate_weather_original(value,weather)
    _remember_original_validation(key,b'true')
    return result


def _validate_weather_original(value,weather):
    from .weather_view import build_weather_view
    from weather_learning.provider import ProviderSnapshot
    from weather_learning.production_forecast import ProductionForecast
    independent=isinstance(value,dict) and value.get('schema')=='earthship-cycle-weather-original/v2'
    parent_key='source_receipt_sha256' if independent else 'plan_receipt_sha256'
    if (not isinstance(value,dict) or set(value)!=(FIELDS_V2 if independent else FIELDS) or value['schema'] not in ('earthship-cycle-weather-original/v1','earthship-cycle-weather-original/v2') or
            len(canonical(value))>MAX_ORIGINAL or value['automatic_actuation'] is not False or
            identity({k:v for k,v in value.items() if k!='evidence_id'})!=value['evidence_id'] or
            any(value[k]!=weather[k] for k in ('weather_id','input_snapshot_id'))):
        raise ValueError('original shared weather custody differs')
    if any(not isinstance(value[k],str) or not DIGEST.fullmatch(value[k]) for k in ('evidence_id','weather_id','input_snapshot_id',parent_key)):
        raise ValueError('original weather dependency identities required')
    originals=value['configuration_originals'];pins=value['configuration_sha256s']
    if not isinstance(originals,dict) or not isinstance(pins,dict) or len(originals)!=3 or set(originals)!=set(pins):raise ValueError('three exact selected configuration originals required')
    for name,raw in originals.items():
        if not isinstance(name,str) or len(name)>1024 or not isinstance(raw,str) or len(raw.encode())>131072 or sha256(raw.encode()).hexdigest()!=pins[name]:
            raise ValueError('original selected weather configuration bytes differ')
    configurations=[loads(raw) for raw in originals.values()]
    configs=[v for v in configurations if isinstance(v,dict) and v.get('schema')=='earthship-weather-production-config/v2']
    if len(configs)!=1:raise ValueError('one selected weather configuration required')
    config=configs[0]
    try:
        profile=loads(originals[config['selected_profile_path']]);release=loads(originals[config['release_path']])
        if (pins[config['selected_profile_path']]!=config['selected_profile_sha256'] or pins[config['release_path']]!=config['release_sha256'] or
                release['selected_profile_sha256']!=config['selected_profile_sha256'] or profile['runtime_sha256']!=identity(config['runtime_manifest']) or
                any(value['runtime_manifest'].get(k)!=v for k,v in config['runtime_manifest'].items())):
            raise ValueError('selected weather configuration lineage differs')
    except (KeyError,TypeError) as error:raise ValueError('original selected weather configuration required') from error
    provider=value['provider'];product=value['production']
    for body,key in ((provider,'provider_snapshot_sha256'),(product,'issue_sha256')):
        if not isinstance(body,dict) or identity({k:v for k,v in body.items() if k!=key})!=body.get(key):raise ValueError('original prepared weather identity differs')
    if (any(product.get(k) is not False for k in ('issued','local_coverage_qualified','probability_claim','automatic_actuation')) or
            not isinstance(product.get('rows'),list) or len(product['rows'])>1344 or
            not isinstance(product.get('model_originals'),dict) or len(product['model_originals'])>12):
        raise ValueError('bounded unissued original weather preparation required')
    if (not isinstance(profile.get('models'),list) or not 1<=len(profile['models'])<=12 or
            any(not isinstance(m,dict) or set(m)!={'bundle_sha256','model_sha256','admission_sha256','artifact_sha256'} for m in profile['models'])):
        raise ValueError('bounded original registered weather model references required')
    if {m['bundle_sha256'] for m in profile['models']}!=set(product['model_originals']) or set(product['admissions'])!=set(product['model_originals']):
        raise ValueError('original registered production model membership differs')
    from weather_learning.probabilistic import _policy
    policy=_policy(value['numerical_policy'])
    for m in profile['models']:
        pin=m['bundle_sha256'];body=product['model_originals'][pin];admission=product['admissions'][pin]
        if (identity({k:v for k,v in body.items() if k!='bundle_sha256'})!=pin or
                identity({k:v for k,v in admission.items() if k!='admission_sha256'})!=m['admission_sha256'] or admission['model_sha256']!=m['model_sha256'] or
                body['policy_sha256']!=policy['policy_sha256'] or admission['training_policy_sha256']!=policy['policy_sha256']):
            raise ValueError('original registered production model or admission differs')
    if independent:
        validate_independent_inputs(value)
        if value['frozen_inputs']['authority']['selected_profile_sha256']!=config['selected_profile_sha256']:
            raise ValueError('independent selected profile differs')
        if value['frozen_inputs']['authority']['models']!=[dict(bundle_sha256=m['bundle_sha256'],admission_sha256=m['admission_sha256']) for m in profile['models']]:
            raise ValueError('independent selected model order differs')
    p=object.__new__(ProviderSnapshot);object.__setattr__(p,'_raw',canonical(provider))
    model=object.__new__(ProductionForecast);object.__setattr__(model,'_raw',canonical(product))
    rebuilt=build_weather_view(provider=p,native_forecast=value['native_forecast'],production=model,
        production_available_by=value['production_available_by'],input_snapshot_id=value['input_snapshot_id'],scenario_id=weather['scenario_id'],
        computed_at=weather['computed_at'],available_at=weather['available_at'],valid_until=weather['valid_until'],
        compact_lineage=weather['production']['schema']=='earthship-selected-weather-model-lineage/v2')
    if rebuilt!=weather:raise ValueError('original weather projection differs')
    return value


def replay_weather_original(value,weather,*,guard=lambda:None):
    """Cold numerical replay, explicitly outside the operational inference cache."""
    from .weather_selection import cycle_weather_runtime
    from weather_learning.provider import ProviderSnapshot
    from weather_learning.production_training import ProductionBundle
    from weather_learning.probabilistic_issue import OriginContext
    from weather_learning.production_forecast import prepare_production_forecast
    validate_weather_original(value,weather)
    if value['runtime_manifest']!=cycle_weather_runtime():raise ValueError('retained original weather runtime required for cold replay')
    def frozen(cls,body):
        obj=object.__new__(cls);object.__setattr__(obj,'_raw',canonical(body));return obj
    body=value['production'];provider=frozen(ProviderSnapshot,value['provider'])
    models=[(frozen(ProductionBundle,b),body['admissions'][pin]) for pin,b in body['model_originals'].items()]
    contexts={kind:frozen(OriginContext,c) for kind,c in body['origin_contexts'].items()}
    allowed={canonical(a) for a in body['admissions'].values()}
    def source(pin):guard();return loads(canonical(body['source_originals'][pin]))
    actual=prepare_production_forecast(provider=provider,read_source=source,contexts=contexts,models=models,
        policy=value['numerical_policy'],authorize=lambda a:canonical(a) in allowed,guard=guard)
    if actual.to_dict()!=body:raise ValueError('original weather numerical replay differs')
    return actual


def encode_weather_original(value,weather):
    validate_weather_original(value,weather);raw=canonical(value)
    capsule=dict(schema='earthship-cycle-weather-capsule/v1',weather_id=weather['weather_id'],evidence_id=value['evidence_id'],
        uncompressed_bytes=len(raw),original_bytes_sha256=sha256(raw).hexdigest(),gzip_base64=base64.b64encode(gzip.compress(raw,mtime=0)).decode())
    capsule['capsule_id']=identity(capsule);encoded=canonical(capsule)
    if len(encoded)>MAX_ORIGINAL:raise ValueError('bounded compressed weather original required')
    return encoded


def read_weather_original(root,weather):
    raw=_private_file(Path(root)/'weather-originals'/(weather['weather_id']+'.json'),MAX_ORIGINAL)[0];v=loads(raw)
    if isinstance(v,dict) and v.get('schema') in ('earthship-cycle-weather-capsule/v2','earthship-cycle-weather-capsule/v3'):
        from .weather_blob_storage import decode
        if v.get('weather_id')!=weather['weather_id']:raise ValueError('original weather capsule differs')
        value=decode(v,lambda pin:read_weather_blob(root,pin,MAX_ORIGINAL))
        return validate_weather_original(value,weather)
    if (not isinstance(v,dict) or set(v)!=set('schema weather_id evidence_id uncompressed_bytes original_bytes_sha256 gzip_base64 capsule_id'.split()) or
            v['schema']!='earthship-cycle-weather-capsule/v1' or v['weather_id']!=weather['weather_id'] or
            identity({k:x for k,x in v.items() if k!='capsule_id'})!=v['capsule_id'] or
            type(v['uncompressed_bytes']) is not int or not 1<=v['uncompressed_bytes']<=MAX_ORIGINAL):
        raise ValueError('original weather capsule differs')
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(v['gzip_base64'],validate=True))) as stream:original=stream.read(MAX_ORIGINAL+1)
        if len(original)!=v['uncompressed_bytes'] or sha256(original).hexdigest()!=v['original_bytes_sha256']:raise ValueError('weather capsule length or bytes differ')
    except (OSError,EOFError,ValueError) as error:raise ValueError('bounded original weather capsule required') from error
    value=loads(original)
    if value['evidence_id']!=v['evidence_id']:raise ValueError('original weather evidence identity differs')
    return validate_weather_original(value,weather)


def _ordinary_archive_metadata(root,reserve,*,guard=None):
    """Read bounded ordinary names and sizes without allocating a path per entry."""
    if type(reserve) is not int or reserve<0:
        raise ValueError('bounded state archive object reserve required')
    if reserve>MAX_OBJECTS:
        raise ValueError('state archive object-count budget exhausted')
    root=Path(root)
    count=0
    owner=os.getuid()
    for name in OPPORTUNITY_FILES:
        if guard is not None:guard()
        checkpoint=root/name
        if checkpoint.exists() or checkpoint.is_symlink():
            if count>=MAX_OBJECTS-reserve:
                raise ValueError('state archive object-count budget exhausted')
            raw,_=_private_file(checkpoint,4096)
            count+=1
            yield root,name,len(raw)
    for name in ('objects','weather-originals','weather-emissions','weather-blobs','advice-originals',
                 'state-emissions','observation-originals'):
        directory=root/name
        if not directory.exists():
            continue
        _directory(directory)
        with os.scandir(directory) as scan:
            for index,entry in enumerate(scan):
                if guard is not None:guard()
                if index>=MAX_DIRECTORY_OBJECTS or count>=MAX_OBJECTS-reserve:
                    raise ValueError('state archive object-count budget exhausted')
                info=entry.stat(follow_symlinks=False)
                if not stat.S_ISREG(info.st_mode) or info.st_uid!=owner or info.st_mode&0o077:
                    raise ValueError('private state archive object required')
                count+=1
                yield directory,entry.name,info.st_size



def _archive_entries(root,reserve,*,include_packed=True,guard=None):
    """Walk bounded charged archive paths for consumers that require the names."""
    count=0
    for directory,name,size in _ordinary_archive_metadata(root,reserve,guard=guard):
        count+=1
        yield directory/name,size
    if include_packed:
        yield from _packed_archive_charges(root,reserve=reserve,ordinary_objects=count,scan_guard=guard)


def _ordinary_archive_inventory(root,*,reserve):
    return list(_archive_entries(root,reserve,include_packed=False))


def archive_inventory(root,*,reserve=0):
    return list(_archive_entries(root,reserve))


def archive_size(root,*,reserve=0):
    selected=_PACKED_ARCHIVE_ACCOUNTING.get()
    if selected is None:
        return sum(size for _,_,size in _ordinary_archive_metadata(root,reserve))
    from .packed_archive_admission import packed_archive_totals
    ordinary_objects=ordinary_bytes=0
    for _,_,size in _ordinary_archive_metadata(root,reserve):
        ordinary_objects+=1
        ordinary_bytes+=size
    scope,index,guard=_checked_packed_archive(root,selected)
    packed_objects,packed_bytes=packed_archive_totals(scope,index,guard=guard)
    _check_packed_archive_limits(scope,reserve=reserve,ordinary_objects=ordinary_objects,
                                 packed_objects=packed_objects)
    return ordinary_bytes+packed_bytes


def retain_under_lock(path,raw):
    """Caller holds the common state publication lock and checked quota."""
    from .state_storage import write_exclusive as _write
    path=Path(path);path.parent.mkdir(mode=0o700,exist_ok=True);_directory(path.parent)
    recover_pending_links(path.parent,maximum=MAX_ORIGINAL)
    try:
        if _PACKED_ARCHIVE_ACCOUNTING.get() is not None and path.parent.name=='weather-blobs':
            old=read_weather_blob_for_retention(path.parent.parent,path.stem,MAX_ORIGINAL)
        else:old=_private_file(path,MAX_ORIGINAL)[0]
    except FileNotFoundError:old=None
    if old is not None:
        if old!=raw:raise ValueError('immutable weather custody already differs')
        return
    temp=path.parent/('.pending-'+secrets.token_hex(16))
    try:
        _write(temp,raw);os.link(temp,path)
        fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    finally:temp.unlink(missing_ok=True)
    if _private_file(path,MAX_ORIGINAL)[0]!=raw:raise ValueError('weather custody readback differs')


def confirm_weather_publication(state,*,store,now,guard,maximum_store_bytes):
    """Confirm a real current.json readback, separately from prepared physics."""
    from .state_pointer import read_current
    if type(maximum_store_bytes) is not int or not 1<=maximum_store_bytes<=MAX_ARCHIVE_BYTES:raise ValueError('bounded state retention budget required')
    root=Path(store);_directory(root);weather=state['forecast']['weather']
    fd=os.open(root/'publication.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
    try:
        acquire_publication_lock(fd,guard=guard)
        current=read_current(root)
        if current!=state:raise ValueError('actual current state readback required for weather emission')
        if not clock(state['published_at'])<=clock(now)<clock(weather['valid_until']):raise ValueError('actual weather confirmation clock required')
        original=read_weather_original(root,weather);raw=canonical(state)
        receipt=dict(schema='earthship-confirmed-shared-weather-emission/v2',state_id=state['state_id'],bundle_id=state['forecast']['bundle_id'],
            weather_id=weather['weather_id'],production_issue_id=weather['production']['issue_id'],evidence_id=original['evidence_id'],
            state_bytes_sha256=sha256(raw).hexdigest(),root_published_at=state['published_at'],confirmed_at=now,
            issued=True,publication_target='household_shared_state',local_coverage_qualified=False,probability_claim=False,automatic_actuation=False)
        from .weather_score_targets import declare_shared_weather_targets
        receipt.update(declare_shared_weather_targets(original,weather,confirmed_at=now))
        receipt['emission_id']=identity(receipt);encoded=canonical(receipt);path=root/'weather-emissions'/(receipt['emission_id']+'.json')
        if path.parent.exists():recover_pending_links(path.parent,maximum=MAX_ORIGINAL)
        try:existing=_private_file(path,MAX_ORIGINAL)[0]
        except FileNotFoundError:existing=None
        if existing is not None:
            if existing!=encoded:raise ValueError('immutable weather emission already differs')
            guard();return receipt
        if archive_size(root,reserve=1)+len(encoded)>maximum_store_bytes:raise ValueError('state retention budget exhausted')
        if shutil.disk_usage(root).free<len(encoded)+32*1024**2:raise ValueError('weather confirmation disk reserve exhausted')
        guard();retain_under_lock(path,encoded);return receipt
    finally:os.close(fd)


# Thermal custody shares this owner, archive lock, object count and byte quota.
THERMAL_INPUT_SCHEMA='earthship-retained-thermal-inputs/v1'
THERMAL_INPUT_FIELDS=set('schema inputs_id capsule sources retained_at receipt_id'.split())
THERMAL_BLOB_FIELDS={'blob_sha256','blob_signature'}


def _thermal_blob_reference(value):
    if (not isinstance(value,dict) or set(value)!=THERMAL_BLOB_FIELDS or
            not isinstance(value['blob_sha256'],str) or not DIGEST.fullmatch(value['blob_sha256'])):
        raise ValueError('original thermal input blob reference required')
    signature=value['blob_signature']
    if (not isinstance(signature,list) or len(signature)!=5 or
            any(type(n) is not int or n<0 for n in signature)):
        raise ValueError('original thermal input blob signature required')
    return value


def _thermal_input_receipt(reference):
    if (not isinstance(reference,dict) or set(reference)!=THERMAL_INPUT_FIELDS or reference['schema']!=THERMAL_INPUT_SCHEMA or
            reference['receipt_id']!=identity({k:v for k,v in reference.items() if k!='receipt_id'}) or
            not isinstance(reference['inputs_id'],str) or not DIGEST.fullmatch(reference['inputs_id']) or
            not isinstance(reference['sources'],list) or not 1<=len(reference['sources'])<=4):
        raise ValueError('closed original thermal input receipt required')
    retained=clock(reference['retained_at']);seen=set();refs=[_thermal_blob_reference(reference['capsule'])]
    for row in reference['sources']:
        if (not isinstance(row,dict) or set(row)!={'path','blob'} or
                not isinstance(row['path'],str) or not 1<=len(row['path'])<=1024 or
                not Path(row['path']).is_absolute() or row['path'] in seen):
            raise ValueError('complete unique original thermal query references required')
        seen.add(row['path']);refs.append(_thermal_blob_reference(row['blob']))
    birth=int(retained.timestamp())*1_000_000_000+retained.microsecond*1000
    if any(max(ref['blob_signature'][-2:])>birth for ref in refs):
        raise ValueError('thermal input blob changed after original readback')
    return refs


def validate_thermal_retention(reference,frozen):
    from .frozen_thermal import FrozenThermalInputs
    _thermal_input_receipt(reference)
    if type(frozen) is not FrozenThermalInputs:raise ValueError('original frozen thermal inputs required')
    value=frozen.to_dict()
    if (reference['inputs_id']!=value['inputs_id'] or
            not clock(value['captured_at'])<=clock(reference['retained_at'])<=clock(value['issue']) or
            reference['capsule']['blob_sha256']!=sha256(frozen.content).hexdigest() or
            [(r['path'],r['blob']['blob_sha256']) for r in reference['sources']]!=
                [(path,sha256(raw).hexdigest()) for path,raw in frozen.source_buffers]):
        raise ValueError('same preissue thermal inputs and complete original inventory required')
    return reference


def retain_thermal_inputs(frozen,*,store,clock_now,guard,maximum_store_bytes=16*1024**2):
    """Admit the complete batch before writing; capsule last, receipt last."""
    from .frozen_thermal import FrozenThermalInputs
    if type(frozen) is not FrozenThermalInputs:raise ValueError('original frozen thermal inputs required')
    if type(maximum_store_bytes) is not int or not 1<=maximum_store_bytes<=MAX_ARCHIVE_BYTES:
        raise ValueError('bounded shared state retention budget required')
    value=frozen.to_dict();captured,issue=map(clock,(value['captured_at'],value['issue']))
    def check():
        guard();now=clock(clock_now().isoformat())
        if not captured<=now<=issue:raise ValueError('preissue thermal retention opportunity elapsed or future')
        return now
    check();frozen.verify_sources(guard=check)
    # Original source order is retained, including where multiple roles share a
    # manifest. Hash deduplication changes storage only, never original paths.
    source_pins=[(path,sha256(raw).hexdigest()) for path,raw in frozen.source_buffers]
    blobs={}
    for _,raw in frozen.source_buffers:
        check();pin=sha256(raw).hexdigest();encoded=encode_input_blob(raw)
        if pin in blobs and blobs[pin]!=encoded:raise ValueError('thermal original digest collision')
        blobs[pin]=encoded
    pin=sha256(frozen.content).hexdigest();encoded=encode_input_blob(frozen.content)
    if pin in blobs and blobs[pin]!=encoded:raise ValueError('thermal capsule digest collision')
    blobs[pin]=encoded  # Sources precede the capsule in insertion order.
    root=Path(store);root.mkdir(mode=0o700,parents=True,exist_ok=True);_directory(root)
    directory=root/'weather-blobs';directory.mkdir(mode=0o700,exist_ok=True);_directory(directory)
    fd=os.open(root/'publication.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
    try:
        acquire_publication_lock(fd,guard=check)
        recover_pending_links(directory,maximum=MAX_ORIGINAL)
        additional=0;new_count=0
        for digest,raw in blobs.items():
            check();target=directory/(digest+'.json')
            try:old=read_weather_blob_for_retention(root,digest,MAX_ORIGINAL)
            except FileNotFoundError:old=None
            if old is None:additional+=len(raw);new_count+=1
            elif old!=raw:raise ValueError('immutable thermal input blob differs')
        if archive_size(root,reserve=new_count)+additional>maximum_store_bytes:
            raise ValueError('state retention budget exhausted; preserve thermal originals')
        refs={}
        for digest,raw in blobs.items():
            check();target=directory/(digest+'.json');retain_under_lock(target,raw);check()
            signature=weather_blob_signature_for_retention(root,digest)
            if (read_weather_blob_for_retention(root,digest,MAX_ORIGINAL)!=raw or
                    weather_blob_signature_for_retention(root,digest)!=signature):
                raise ValueError('thermal input original readback changed')
            refs[digest]=dict(blob_sha256=digest,blob_signature=signature)
        frozen.verify_sources(guard=check)
        reference=dict(schema=THERMAL_INPUT_SCHEMA,inputs_id=value['inputs_id'],capsule=refs[pin],
            sources=[dict(path=path,blob=refs[digest]) for path,digest in source_pins],retained_at=check().isoformat())
        reference['receipt_id']=identity(reference);validate_thermal_retention(reference,frozen)
        # All readbacks remain stable at the same terminal boundary. No pointer
        # or receipt is exposed when a partial batch/deadline/source check fails.
        check()
        for digest,ref in refs.items():
            if weather_blob_signature_for_retention(root,digest)!=ref['blob_signature']:
                raise ValueError('thermal retained batch changed during capture')
        from .frozen_thermal import source_signature as _signature
        for path,original in value['native_sources'].items():
            if _signature(path)!=original['signature']:
                raise ValueError('original thermal query changed at batch boundary')
        _remember_input(_input_read_key(store,reference,'thermal'),frozen)
        return reference
    finally:os.close(fd)


def read_thermal_inputs(store,reference,*,guard=lambda:None):
    """Restore literal immutable bytes, without current inputs or model grants."""
    # Snapshot before callbacks: caller mutations cannot redirect original reads.
    from .frozen_thermal import FrozenThermalInputs
    reference=loads(canonical(reference));refs=_thermal_input_receipt(reference)
    guard();content=_read_input_blob(store,reference['capsule'])
    buffers=[]
    for row in reference['sources']:
        guard();buffers.append((row['path'],_read_input_blob(store,row['blob'])))
    key=_input_read_key(store,reference,'thermal');cache=_INPUT_READS.get()
    frozen=None if cache is None else cache.get(key)
    if frozen is None or frozen.content!=content or frozen.source_buffers!=tuple(buffers):
        frozen=FrozenThermalInputs(content,tuple(buffers))
    validate_thermal_retention(reference,frozen)
    guard()
    for ref in refs:
        if retained_blob_signature(store,ref['blob_sha256'])!=ref['blob_signature']:
            raise ValueError('thermal retained batch changed during restore')
    _remember_input(key,frozen)
    return frozen
