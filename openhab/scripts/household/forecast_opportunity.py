"""Durable phase receipts for the existing writer; no inference or selection.

One private operational head references immutable records in the existing blob
bucket. Every phase retains its predecessor. It grants no source/model authority
and never replaces the public household-state pointer.
"""
from .state_storage import MAX_ARCHIVE_BYTES
from pathlib import Path
from hashlib import sha256
from datetime import timedelta
import os,fcntl,secrets,shutil,time
from .state_storage import acquire_publication_lock
from .codec import canonical,loads,identity
from .state_fields import clock,DIGEST
from .state_storage import read_private_file as _private_file,require_private_directory as _directory

HEAD='forecast-opportunity.json'
READY='forecast-capture-ready.json'
REQUEST='forecast-capture-request.json'
SCHEMA='earthship-forecast-opportunity/v1'
OBSERVATION_SCHEMA='earthship-forecast-opportunity/v2'
MAX_OBSERVATION_PREDECESSORS=33
POINTER='earthship-forecast-opportunity-pointer/v1'
MAX_BYTES=131072
FIELDS=set('schema checkpoint_id previous_checkpoint phase handoff_id input_retention runtime_manifest recorded_at physical_state_id candidate_state_id candidate_bundle_id numerical_original automatic_actuation'.split())


def validate(value):
    try:
        rebased=isinstance(value,dict) and value.get('schema')==OBSERVATION_SCHEMA
        if (not isinstance(value,dict) or set(value)!=(FIELDS|{'observation_predecessor_ids'} if rebased else FIELDS)
                or value['schema'] not in (SCHEMA,OBSERVATION_SCHEMA) or
                len(canonical(value))>MAX_BYTES or value['automatic_actuation'] is not False or
                value['checkpoint_id']!=identity({k:v for k,v in value.items() if k!='checkpoint_id'}) or
                value['phase'] not in ('captured','preparing','prepared')):raise ValueError()
        for key in ('checkpoint_id','handoff_id'):
            if not isinstance(value[key],str) or not DIGEST.fullmatch(value[key]):raise ValueError()
        for key in ('previous_checkpoint','physical_state_id','candidate_state_id','candidate_bundle_id','numerical_original'):
            if value[key] is not None and (not isinstance(value[key],str) or not DIGEST.fullmatch(value[key])):raise ValueError()
        if (value['phase']=='captured' and any(value[k] is not None for k in ('physical_state_id','candidate_state_id','candidate_bundle_id','numerical_original')) or
                value['phase']!='captured' and value['physical_state_id'] is None or
                value['phase']=='preparing' and any(value[k] is not None for k in ('candidate_state_id','candidate_bundle_id','numerical_original')) or
                value['phase']=='prepared' and any(value[k] is None for k in ('candidate_state_id','candidate_bundle_id','numerical_original'))):raise ValueError()
        if rebased:
            ids=value['observation_predecessor_ids']
            if (value['phase']!='prepared' or not isinstance(ids,list) or not 2<=len(ids)<=MAX_OBSERVATION_PREDECESSORS
                    or any(not isinstance(pin,str) or not DIGEST.fullmatch(pin) for pin in ids)
                    or len(set(ids))!=len(ids) or ids[-1]!=value['physical_state_id']):raise ValueError()
        if not isinstance(value['runtime_manifest'],dict) or not 1<=len(value['runtime_manifest'])<=4096:raise ValueError()
        for k,v in value['runtime_manifest'].items():
            if not isinstance(k,str) or not isinstance(v,str) or not DIGEST.fullmatch(v):raise ValueError()
        clock(value['recorded_at'])
        ref=value['input_retention']
        if not isinstance(ref,dict) or ref.get('schema')!='earthship-retained-forecast-inputs/v1':raise ValueError()
        return value
    except (KeyError,TypeError,AttributeError):raise ValueError('closed original forecast checkpoint required') from None
    except ValueError:raise ValueError('closed original forecast checkpoint required') from None


def _blob(value):
    from .weather_blob_storage import _pack
    raw=canonical(value);pin=sha256(raw).hexdigest()
    return pin,canonical(dict(schema='earthship-weather-original-blob/v1',bytes_sha256=pin,
        uncompressed_bytes=len(raw),gzip_base64=_pack(raw)))


def read_checkpoint(store,pin):
    from .weather_blob_storage import _unpack
    from .weather_originals import read_weather_blob
    if not isinstance(pin,str) or not DIGEST.fullmatch(pin):raise ValueError('checkpoint byte identity required')
    blob=loads(read_weather_blob(store,pin,MAX_BYTES))
    if (set(blob)!=set('schema bytes_sha256 uncompressed_bytes gzip_base64'.split()) or
            blob['schema']!='earthship-weather-original-blob/v1' or blob['bytes_sha256']!=pin):raise ValueError('checkpoint storage differs')
    content=_unpack(blob['gzip_base64']);value=loads(content)
    if len(content)!=blob['uncompressed_bytes'] or sha256(content).hexdigest()!=pin or canonical(value)!=content:raise ValueError('checkpoint original bytes differ')
    return validate(value)


def read_head(store):
    return _read_pointer(store,HEAD)


def _read_pointer(store,name):
    try:raw=_private_file(Path(store)/name,4096)[0]
    except FileNotFoundError:return None
    value=loads(raw)
    if (not isinstance(value,dict) or set(value)!=set('schema checkpoint_sha256 pointer_id'.split()) or
            value['schema']!=POINTER or canonical(value)!=raw or value['pointer_id']!=identity({k:v for k,v in value.items() if k!='pointer_id'})):
        raise ValueError('original forecast opportunity pointer differs')
    return value['checkpoint_sha256'],read_checkpoint(store,value['checkpoint_sha256'])


def transition(*,store,phase,frozen,reference,runtime_manifest,clock_now,guard,maximum_store_bytes,
               physical_state_id=None,candidate_state=None,under_lock=False):
    """Retain a monotonic phase and atomically advance its private head.

    The prepared phase is written by the publisher while holding its existing
    lock, after numerical/weather originals and the candidate object exist.
    """
    from .weather_originals import read_forecast_inputs,archive_size,retain_under_lock
    from .state_storage import write_exclusive as _write
    if type(maximum_store_bytes) is not int or not 1<=maximum_store_bytes<=MAX_ARCHIVE_BYTES:raise ValueError('bounded state retention budget required')
    root=Path(store);root.mkdir(mode=0o700,parents=True,exist_ok=True);_directory(root)
    fd=None
    if not under_lock:
        fd=os.open(root/'publication.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
        try:acquire_publication_lock(fd,guard=guard)
        except BaseException:os.close(fd);raise
    temp=root/'weather-blobs'/('.pending-'+secrets.token_hex(16))
    try:
        guard();data=frozen.to_dict();source=data['handoff']['sources'];now=clock_now().isoformat();at=clock(now)
        if not clock(data['captured_at'])<=at<clock(source['captured_at'])+timedelta(seconds=85):raise ValueError('original forecast checkpoint opportunity elapsed or future')
        if phase=='captured' and at>clock(source['issue']):raise ValueError('pre-issue checkpoint completed after issue')
        if read_forecast_inputs(root,reference).content!=frozen.content:raise ValueError('same retained forecast input required')
        observation_ids=None
        previous=read_head(root);same=previous is not None and previous[1]['handoff_id']==data['handoff']['handoff_id']
        if same:
            prior=previous[1]
            if prior['input_retention']!=reference or prior['runtime_manifest']!=runtime_manifest:raise ValueError('original opportunity authority differs')
            order=('captured','preparing','prepared')
            if phase==prior['phase']:
                if phase!='captured' and physical_state_id!=prior['physical_state_id']:raise ValueError('original physical predecessor required')
                if phase=='prepared' and (candidate_state is None or candidate_state['forecast']['bundle_id']!=prior['candidate_bundle_id'] or
                        candidate_state['forecast']['selection_id']!=prior['numerical_original']):raise ValueError('original retained numerical result required')
                return previous
            if order.index(phase)!=order.index(prior['phase'])+1:raise ValueError('monotonic forecast phase required')
            if phase=='prepared' and physical_state_id!=prior['physical_state_id']:
                from .observation_originals import verify_observation_successors
                from .state_pointer import read_current
                current=read_current(root)
                if (current is None or current['state_id']!=physical_state_id or candidate_state is None
                        or candidate_state['previous_state_id']!=physical_state_id):
                    raise ValueError('current observation predecessor required')
                observation_ids=list(reversed(verify_observation_successors(root,prior['physical_state_id'],physical_state_id,
                    guard=guard,return_state_ids=True)))
        elif phase!='captured':raise ValueError('original captured opportunity required')
        elif previous is not None:
            from .weather_originals import read_forecast_inputs
            old=read_forecast_inputs(root,previous[1]['input_retention']).to_dict()
            if clock(source['issue'])<=clock(old['handoff']['sources']['issue']):raise ValueError('older forecast opportunity refused')
        candidate=None if candidate_state is None else candidate_state['forecast']
        value=dict(schema=SCHEMA,previous_checkpoint=None if previous is None else previous[0],phase=phase,
            handoff_id=data['handoff']['handoff_id'],input_retention=reference,runtime_manifest=runtime_manifest,recorded_at=now,
            physical_state_id=physical_state_id,candidate_state_id=None if candidate_state is None else candidate_state['state_id'],
            candidate_bundle_id=None if candidate is None else candidate['bundle_id'],numerical_original=None if candidate is None else candidate['selection_id'],automatic_actuation=False)
        if observation_ids is not None:value.update(schema=OBSERVATION_SCHEMA,observation_predecessor_ids=observation_ids)
        value['checkpoint_id']=identity(value);validate(value);pin,encoded=_blob(value)
        pointer=dict(schema=POINTER,checkpoint_sha256=pin);pointer['pointer_id']=identity(pointer);head=canonical(pointer)
        path=root/'weather-blobs'/(pin+'.json');path.parent.mkdir(mode=0o700,exist_ok=True);_directory(path.parent)
        from .weather_originals import read_weather_blob_for_retention
        try:old=read_weather_blob_for_retention(root,pin,MAX_BYTES)
        except FileNotFoundError:old=None
        if old is not None and old!=encoded:raise ValueError('immutable checkpoint differs')
        prior_head=0 if previous is None else len(_private_file(root/HEAD,4096)[0])
        needed=(len(encoded) if old is None else 0)+max(0,len(head)-prior_head)
        if archive_size(root,reserve=int(old is None)+int(previous is None))+needed>maximum_store_bytes:
            raise ValueError('state retention budget exhausted')
        if shutil.disk_usage(root).free<len(encoded)+len(head)+32*1024**2:raise ValueError('checkpoint disk reserve exhausted')
        guard();retain_under_lock(path,encoded)
        if phase=='captured':
            from .weather_originals import weather_blob_signature_for_retention
            signature=weather_blob_signature_for_retention(root,pin)
            if max(signature[-2:])>int(min(clock(clock_now().isoformat()),clock(source['issue'])).timestamp()*1_000_000_000):
                raise ValueError('checkpoint file born after its retention opportunity')
        _write(temp,head);guard()
        if phase=='captured' and clock(clock_now().isoformat())>clock(source['issue']):raise ValueError('pre-issue checkpoint completed after issue')
        os.replace(temp,root/HEAD)
        directory=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(directory)
        finally:os.close(directory)
        if read_head(root)!=(pin,value):raise ValueError('forecast checkpoint readback differs')
        return pin,value
    finally:
        temp.unlink(missing_ok=True)
        if fd is not None:os.close(fd)


def read_for_input(store,document):
    """Return only this exact input's opportunity; never choose older forcing."""
    return _read_for_input(store,document)


def _read_for_input(store,document,*,captured_only=False):
    from .weather_originals import read_forecast_inputs,retained_blob_signature
    current=read_head(store)
    if current is None or current[1]['handoff_id']!=document['handoff_id']:return None
    pin,value=current;frozen=read_forecast_inputs(store,value['input_retention'])
    if frozen.to_dict()['handoff']!=document:raise ValueError('same original forecast handoff required')
    cursor=value;capture_pin=pin
    for _ in range(3):
        if not clock(frozen.to_dict()['captured_at'])<=clock(cursor['recorded_at'])<clock(document['sources']['captured_at'])+timedelta(seconds=85):
            raise ValueError('original forecast checkpoint clock differs')
        if cursor['phase']=='captured':break
        parent=cursor['previous_checkpoint']
        if parent is None:raise ValueError('original capture checkpoint required')
        prior=read_checkpoint(store,parent)
        if (prior['handoff_id']!=value['handoff_id'] or prior['input_retention']!=value['input_retention'] or
                prior['runtime_manifest']!=value['runtime_manifest'] or clock(prior['recorded_at'])>clock(cursor['recorded_at'])):
            raise ValueError('original forecast checkpoint chain differs')
        order=('captured','preparing','prepared')
        if order.index(prior['phase'])+1!=order.index(cursor['phase']):raise ValueError('original forecast phase order differs')
        if (prior['phase']=='preparing' and cursor['physical_state_id']!=prior['physical_state_id']):
            from .observation_originals import verify_observation_successors
            ids=list(reversed(verify_observation_successors(store,prior['physical_state_id'],cursor['physical_state_id'],return_state_ids=True)))
            if cursor['schema']!=OBSERVATION_SCHEMA or cursor['observation_predecessor_ids']!=ids:
                raise ValueError('exact retained observation predecessor chain required')
        elif cursor['schema']==OBSERVATION_SCHEMA:raise ValueError('original observation predecessor change required')
        cursor=prior;capture_pin=parent
    if cursor['phase']!='captured':raise ValueError('bounded original forecast phase chain required')
    issue=clock(document['sources']['issue'])
    if clock(cursor['recorded_at'])>issue or max(retained_blob_signature(store,capture_pin)[-2:])>int(issue.timestamp()*1_000_000_000):
        raise ValueError('original forecast capture checkpoint is not pre-issue')
    return (capture_pin,cursor,frozen) if captured_only else (pin,value,frozen)


def read_capture_ready(store):
    """One immutable captured checkpoint, independent of later numerical phases."""
    result=_read_pointer(store,READY)
    if result is None:return None
    return _captured_value(store,*result)


def read_capture_checkpoint(store,pin):
    """Validate the exact claimed checkpoint inside the admitted worker."""
    return _captured_value(store,pin,read_checkpoint(store,pin))


def _captured_value(store,pin,value):
    from .weather_originals import read_forecast_inputs,retained_blob_signature
    frozen=read_forecast_inputs(store,value['input_retention'])
    document=frozen.to_dict()['handoff'];issue=clock(document['sources']['issue'])
    if (value['phase']!='captured' or value['handoff_id']!=document['handoff_id'] or
            not clock(frozen.to_dict()['captured_at'])<=clock(value['recorded_at'])<=issue or
            max(retained_blob_signature(store,pin)[-2:])>int(issue.timestamp()*1_000_000_000)):
        raise ValueError('original preissue captured dispatch required')
    return pin,value,frozen


def claim_capture_ready(*,store,guard):
    """Claim one signal before admission, without inference or input decoding.

    The admitted worker independently qualifies the exact immutable checkpoint.
    Moving the operational pointer prevents admission refusal or a supervisor
    crash from creating a PathExists retry loop. The last request remains for
    explicit restart/recovery; no scientific checkpoint or input is removed.
    """
    root=Path(store);_directory(root)
    fd=os.open(root/'publication.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
    try:
        # PathExists can wake us as soon as the producer renames READY,
        # before its final readback releases publication.lock. Wait only for
        # that metadata lock within the dispatcher's existing claim budget;
        # this never retries resource admission or numerical execution.
        deadline=time.monotonic()+10
        while True:
            guard()
            try:
                fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
                break
            except BlockingIOError:
                remaining=deadline-time.monotonic()
                if remaining<=0:raise TimeoutError('bounded capture publication lock wait elapsed')
                time.sleep(min(.025,remaining))
        guard()
        pending=_read_pointer(root,READY);previous=_read_pointer(root,REQUEST)
        if any(row is not None and row[1]['phase']!='captured' for row in (pending,previous)):
            raise ValueError('original captured dispatch request required')
        if pending is None:
            return None if previous is None else dict(status='recovered_request',checkpoint_sha256=previous[0])
        if previous is not None and clock(previous[1]['recorded_at'])>clock(pending[1]['recorded_at']):
            raise ValueError('older captured dispatch request refused')
        before=_private_file(root/READY,4096);guard()
        if _private_file(root/READY,4096)!=before:raise ValueError('capture signal changed before claim')
        os.replace(root/READY,root/REQUEST)
        directory=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(directory)
        finally:os.close(directory)
        if _read_pointer(root,REQUEST)!=pending:raise ValueError('capture request readback differs')
        return dict(status='claimed',checkpoint_sha256=pending[0])
    finally:os.close(fd)


def mark_capture_ready(*,store,document,clock_now,guard,maximum_store_bytes):
    """Dispatch completed inputs after the caller releases its capture lock.

    Reuse the existing pointer/checkpoint schema and total archive quota. The
    ready pointer always references the original captured phase, so preparation
    and publication never create another capture wakeup or renew any clock.
    """
    from .weather_originals import archive_size
    from .state_storage import write_exclusive as _write
    if type(maximum_store_bytes) is not int or not 1<=maximum_store_bytes<=MAX_ARCHIVE_BYTES:
        raise ValueError('bounded state retention budget required')
    root=Path(store);_directory(root)
    def check():
        guard()
        if clock(clock_now().isoformat())>=clock(document['sources']['captured_at'])+timedelta(seconds=85):
            raise ValueError('original captured dispatch opportunity expired')
    fd=os.open(root/'publication.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
    temp=root/('.pending-'+secrets.token_hex(16))
    try:
        acquire_publication_lock(fd,guard=check)
        captured=_read_for_input(root,document,captured_only=True)
        if captured is None:raise ValueError('complete captured opportunity required for dispatch')
        pin,_,_=captured;previous=read_capture_ready(root)
        if previous is not None:
            if previous[0]==pin:return dict(checkpoint_sha256=pin,status='already_ready')
            old=previous[2].to_dict()['handoff']['sources']['issue']
            if clock(old)>=clock(document['sources']['issue']):raise ValueError('older captured dispatch refused')
        pointer=dict(schema=POINTER,checkpoint_sha256=pin);pointer['pointer_id']=identity(pointer);raw=canonical(pointer)
        old_size=0 if previous is None else len(_private_file(root/READY,4096)[0])
        if archive_size(root,reserve=int(previous is None))+max(0,len(raw)-old_size)>maximum_store_bytes:
            raise ValueError('state retention budget exhausted')
        if shutil.disk_usage(root).free<len(raw)+32*1024**2:raise ValueError('captured dispatch disk reserve exhausted')
        check();_write(temp,raw);check();os.replace(temp,root/READY)
        directory=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(directory)
        finally:os.close(directory)
        if read_capture_ready(root)[0]!=pin:raise ValueError('captured dispatch readback differs')
        check();return dict(checkpoint_sha256=pin,status='ready')
    finally:
        temp.unlink(missing_ok=True);os.close(fd)


def acknowledge_capture_ready(*,store,checkpoint_sha256,guard):
    """Consume only the handled operational signal; retain every checkpoint.

    The publication lock makes this compare/remove atomic with dispatch. A
    newer signal survives completion of an older invocation and PathExists
    schedules it after that invocation exits. No scientific original is removed.
    """
    if not isinstance(checkpoint_sha256,str) or not DIGEST.fullmatch(checkpoint_sha256):
        raise ValueError('original handled capture checkpoint required')
    root=Path(store);_directory(root)
    fd=os.open(root/'publication.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
    try:
        acquire_publication_lock(fd,guard=guard)
        ready=_read_pointer(root,READY)
        if ready is None:return dict(status='already_acknowledged')
        if ready[0]!=checkpoint_sha256:return dict(status='newer_capture_preserved')
        before=_private_file(root/READY,4096);guard()
        if _private_file(root/READY,4096)!=before:raise ValueError('capture signal changed before acknowledgement')
        (root/READY).unlink()
        directory=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(directory)
        finally:os.close(directory)
        return dict(status='acknowledged',checkpoint_sha256=checkpoint_sha256)
    finally:os.close(fd)
