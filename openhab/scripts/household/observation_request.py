"""Immutable exact observation delivery requests, without operational pointers."""
from pathlib import Path
from hashlib import sha256
from datetime import timedelta
import re,fcntl,os,shutil
from .codec import canonical,loads,identity
from .state_fields import clock,DIGEST
from .state_storage import MAX_ARCHIVE_BYTES,recover_pending_links
from .observation_update_storage import _reference,read_observation_update
from .weather_originals import (encode_input_blob,archive_size,retain_under_lock,MAX_ORIGINAL,
    read_weather_blob, read_weather_blob_for_retention, retained_blob_signature)
from household_observation import _directory

SCHEMA='earthship-observation-request/v1'
PREDECESSOR_SCHEMA='earthship-observation-request/v2'
MAX_BYTES=4096
MAX_STORAGE=8192
FIELDS=set('schema request_id selected producer_revision retention source_binding_sha256 started_at recorded_at expires_at automatic_actuation'.split())


def validate(value):
    contextual=isinstance(value,dict) and value.get('schema')==PREDECESSOR_SCHEMA
    if (not isinstance(value,dict) or set(value)!=(FIELDS|{'predecessor_context'} if contextual else FIELDS) or value['schema'] not in (SCHEMA,PREDECESSOR_SCHEMA)
            or value['request_id']!=identity({k:v for k,v in value.items() if k!='request_id'})
            or value['automatic_actuation'] is not False or len(canonical(value))>MAX_BYTES):
        raise ValueError('closed identified observation request required')
    selected=value['selected']
    if (not isinstance(selected,dict) or set(selected)!=set(('stage','deployment_sha256'))
            or not isinstance(selected['stage'],str) or not 1<=len(selected['stage'])<=4096
            or not Path(selected['stage']).is_absolute() or '..' in Path(selected['stage']).parts):
        raise ValueError('original observation deployment selection required')
    for pin in (selected['deployment_sha256'],value['source_binding_sha256']):
        if not isinstance(pin,str) or not DIGEST.fullmatch(pin):raise ValueError('observation request source identity required')
    if not isinstance(value['producer_revision'],str) or not re.fullmatch('[0-9a-f]{40}',value['producer_revision']):
        raise ValueError('observation request producer required')
    reference=_reference(value['retention'])
    captured,recorded,expires=(clock(value[k]) for k in ('started_at','recorded_at','expires_at'))
    if not captured<=clock(reference['retained_at'])<=recorded<expires<=captured+timedelta(seconds=80):
        raise ValueError('original bounded observation request deadline required')
    if contextual:
        from .observation_predecessor import _reference as context_reference
        context=context_reference(value['predecessor_context'])
        if not clock(reference['retained_at'])<=clock(context['retained_at'])<=recorded:
            raise ValueError('original observation predecessor context chronology required')
    return loads(canonical(value))


def read_request(store,pin,*,guard):
    if not isinstance(pin,str) or not DIGEST.fullmatch(pin):raise ValueError('exact observation request byte identity required')
    from .weather_blob_storage import _unpack
    guard();signature=retained_blob_signature(store,pin)
    original=read_weather_blob(store,pin,MAX_STORAGE);blob=loads(original)
    if (not isinstance(blob,dict) or set(blob)!=set('schema bytes_sha256 uncompressed_bytes gzip_base64'.split())
            or blob['schema']!='earthship-weather-original-blob/v1' or blob['bytes_sha256']!=pin):
        raise ValueError('observation request storage differs')
    raw=_unpack(blob['gzip_base64'])
    if len(raw)!=blob['uncompressed_bytes'] or sha256(raw).hexdigest()!=pin or len(raw)>MAX_BYTES:
        raise ValueError('observation request original bytes differ')
    value=validate(loads(raw))
    if canonical(value)!=raw:raise ValueError('canonical observation request required')
    update=read_observation_update(store,value['retention'],guard=guard);body=update.to_dict()
    if (body['producer_revision']!=value['producer_revision']
            or not clock(value['started_at'])<=clock(body['prepared_at'])<=clock(value['retention']['retained_at'])):
        raise ValueError('observation request original producer or chronology differs')
    if value['schema']==PREDECESSOR_SCHEMA:
        from .observation_predecessor import read
        if read(store,value['predecessor_context'],guard=guard).to_dict()['retention']!=value['retention']:
            raise ValueError('observation request predecessor context differs')
    guard()
    if (read_weather_blob(store,pin,MAX_STORAGE)!=original or
            retained_blob_signature(store,pin)!=signature):
        raise ValueError('observation request changed during read')
    return value,update


def retain_request(*,store,retention,selected,producer_revision,source_binding_sha256,
                   started_at,expires_at,clock_now,guard,maximum_store_bytes,predecessor_context=None):
    if type(maximum_store_bytes) is not int or not 1<=maximum_store_bytes<=MAX_ARCHIVE_BYTES:
        raise ValueError('bounded observation request archive budget required')
    guard();update=read_observation_update(store,retention,guard=guard)
    if update.to_dict()['producer_revision']!=producer_revision:
        raise ValueError('observation request original producer differs')
    if clock(started_at)>clock(update.to_dict()['prepared_at']):
        raise ValueError('observation request precedes its original opportunity')
    value=dict(schema=SCHEMA,selected=selected,producer_revision=producer_revision,retention=retention,
        source_binding_sha256=source_binding_sha256,started_at=started_at,
        recorded_at=clock_now().isoformat(),expires_at=expires_at,automatic_actuation=False)
    if predecessor_context is not None:value.update(schema=PREDECESSOR_SCHEMA,predecessor_context=predecessor_context)
    value['request_id']=identity(value);value=validate(value)
    raw=canonical(value);pin=sha256(raw).hexdigest();encoded=encode_input_blob(raw)
    if len(encoded)>MAX_STORAGE:raise ValueError('bounded observation request storage required')
    root=Path(store);_directory(root);blobs=root/'weather-blobs';_directory(blobs)
    fd=os.open(root/'publication.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);guard()
        if clock(clock_now().isoformat())>=clock(expires_at):raise ValueError('original observation request expired')
        recover_pending_links(blobs,maximum=MAX_ORIGINAL);target=blobs/(pin+'.json')
        try:prior=read_weather_blob_for_retention(root,pin,MAX_STORAGE)
        except FileNotFoundError:prior=None
        if prior is not None and prior!=encoded:raise ValueError('immutable observation request differs')
        additional=len(encoded) if prior is None else 0
        used=archive_size(root,reserve=int(prior is None))
        if used+additional>maximum_store_bytes:raise ValueError('observation request archive budget exhausted')
        if additional and shutil.disk_usage(root).free<2*additional+32*1024**2:
            raise ValueError('observation request disk reserve exhausted')
        guard();retain_under_lock(target,encoded);guard()
        if read_request(root,pin,guard=guard)!=(value,update):raise ValueError('observation request readback differs')
        if clock(clock_now().isoformat())>=clock(expires_at):raise ValueError('original observation request expired')
        return pin,value
    finally:os.close(fd)
