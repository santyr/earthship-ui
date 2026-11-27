"""Private lossless weather originals and actual shared-root readback receipts.

These objects share the existing state's archive quota and writer lock. They
never create an OpenHAB emission or renew original forecast/model clocks.
"""
import base64,gzip,io,os,secrets,fcntl,stat,shutil
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from hashlib import sha256
from .codec import canonical,loads,identity
from .state_fields import clock,DIGEST
from .state_storage import entries,MAX_ARCHIVE_OBJECTS as MAX_OBJECTS,MAX_DIRECTORY_OBJECTS,OPPORTUNITY_FILES,recover_pending_links
from household_observation import _private_file,_directory

MAX_ORIGINAL=16*1024**2
_PACKED_ARCHIVE_ACCOUNTING=ContextVar('household_packed_archive_accounting',default=None)
_PACKED_INPUT_CUSTODY=ContextVar('household_packed_input_custody',default=None)
_ORIGINAL_READ_GUARDS=ContextVar('household_original_read_guards',default=())
FIELDS=set('schema evidence_id weather_id input_snapshot_id plan_receipt_sha256 native_forecast provider production production_available_by configuration_originals configuration_sha256s numerical_policy runtime_manifest automatic_actuation'.split())


def validate_weather_original(value,weather):
    from .weather_view import build_weather_view
    from weather_learning.provider import ProviderSnapshot
    from weather_learning.production_forecast import ProductionForecast
    if (not isinstance(value,dict) or set(value)!=FIELDS or value['schema']!='earthship-cycle-weather-original/v1' or
            len(canonical(value))>MAX_ORIGINAL or value['automatic_actuation'] is not False or
            identity({k:v for k,v in value.items() if k!='evidence_id'})!=value['evidence_id'] or
            any(value[k]!=weather[k] for k in ('weather_id','input_snapshot_id'))):
        raise ValueError('original shared weather custody differs')
    if any(not isinstance(value[k],str) or not DIGEST.fullmatch(value[k]) for k in ('evidence_id','weather_id','input_snapshot_id','plan_receipt_sha256')):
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
    from .cycle_weather import cycle_weather_runtime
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


def _archive_entries(root,reserve,*,include_packed=True):
    """Walk bounded archive metadata without retaining ordinary path lists."""
    if type(reserve) is not int or not 0<=reserve<=MAX_OBJECTS:
        raise ValueError('bounded state archive object reserve required')
    root=Path(root)
    count=0
    owner=os.getuid()
    for name in OPPORTUNITY_FILES:
        checkpoint=root/name
        if checkpoint.exists() or checkpoint.is_symlink():
            if count>=MAX_OBJECTS-reserve:
                raise ValueError('state archive object-count budget exhausted')
            raw,_=_private_file(checkpoint,4096)
            count+=1
            yield checkpoint,len(raw)
    for name in ('objects','weather-originals','weather-emissions','weather-blobs','advice-originals',
                 'state-emissions','observation-originals'):
        directory=root/name
        if not directory.exists():
            continue
        _directory(directory)
        with os.scandir(directory) as scan:
            for index,entry in enumerate(scan):
                if index>=MAX_DIRECTORY_OBJECTS or count>=MAX_OBJECTS-reserve:
                    raise ValueError('state archive object-count budget exhausted')
                info=entry.stat(follow_symlinks=False)
                if not stat.S_ISREG(info.st_mode) or info.st_uid!=owner or info.st_mode&0o077:
                    raise ValueError('private state archive object required')
                count+=1
                yield Path(entry.path),info.st_size
    if include_packed:
        yield from _packed_archive_charges(root,reserve=reserve,ordinary_objects=count)


def archive_inventory(root,*,reserve=0):
    return list(_archive_entries(root,reserve))


def archive_size(root, *, reserve=0):
    """Quota-only callers need the total bytes without retaining every path."""
    return sum(size for _, size in _archive_entries(root, reserve))


def retain_under_lock(path,raw):
    """Caller holds the common state publication lock and checked quota."""
    from .state_publication import _write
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
    from .state_publication import read_current
    if type(maximum_store_bytes) is not int or not 1<=maximum_store_bytes<=2*1024**3:raise ValueError('bounded state retention budget required')
    root=Path(store);_directory(root);weather=state['forecast']['weather']
    fd=os.open(root/'publication.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);guard()
        current=read_current(root)
        if current!=state:raise ValueError('actual current state readback required for weather emission')
        if not clock(state['published_at'])<=clock(now)<clock(weather['valid_until']):raise ValueError('actual weather confirmation clock required')
        original=read_weather_original(root,weather);raw=canonical(state)
        receipt=dict(schema='earthship-confirmed-shared-weather-emission/v1',state_id=state['state_id'],bundle_id=state['forecast']['bundle_id'],
            weather_id=weather['weather_id'],production_issue_id=weather['production']['issue_id'],evidence_id=original['evidence_id'],
            state_bytes_sha256=sha256(raw).hexdigest(),root_published_at=state['published_at'],confirmed_at=now,
            issued=True,publication_target='household_shared_state',local_coverage_qualified=False,probability_claim=False,automatic_actuation=False)
        receipt['emission_id']=identity(receipt);encoded=canonical(receipt);path=root/'weather-emissions'/(receipt['emission_id']+'.json')
        if path.parent.exists():recover_pending_links(path.parent,maximum=MAX_ORIGINAL)
        try:existing=_private_file(path,MAX_ORIGINAL)[0]
        except FileNotFoundError:existing=None
        if existing is not None:
            if existing!=encoded:raise ValueError('immutable weather emission already differs')
            guard();return receipt
        if sum(size for _,size in archive_inventory(root,reserve=1))+len(encoded)>maximum_store_bytes:raise ValueError('state retention budget exhausted')
        if shutil.disk_usage(root).free<len(encoded)+32*1024**2:raise ValueError('weather confirmation disk reserve exhausted')
        guard();retain_under_lock(path,encoded);return receipt
    finally:os.close(fd)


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


def _packed_archive_charges(root,*,reserve,ordinary_objects):
    selected=_PACKED_ARCHIVE_ACCOUNTING.get()
    if selected is None:return ()
    scope,index,guard,verify_selection=selected
    if Path(root)!=scope:
        raise ValueError('packed publication archive namespace changed')
    verify_selection()
    from .packed_archive_admission import packed_archive_files
    standby,packed=packed_archive_files(scope,index,guard=guard)
    if ordinary_objects+len(standby)+len(packed)+reserve>MAX_OBJECTS:
        raise ValueError('state archive object-count budget exhausted')
    disk=os.statvfs(scope)
    if disk.f_favail<reserve:
        raise ValueError('state archive inode reserve unavailable')
    return (*standby,*packed)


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
