"""Original physical predecessor context, never forecast or writer authority."""
from dataclasses import dataclass
from pathlib import Path
import os,fcntl,shutil
from hashlib import sha256
from .codec import canonical,loads,identity
from .state_fields import clock,DIGEST
from .state_contracts import MAX_STATE_BYTES,validate_household_state
from .state_storage import MAX_ARCHIVE_BYTES,recover_pending_links
from .observation_update import validate_observation_advance
from .observation_update_storage import read_observation_update,_reference as update_reference
from . import weather_originals as blobs
from household_observation import _private_file,_directory

SCHEMA='earthship-observation-predecessor-context/v1'
REFERENCE='earthship-retained-observation-predecessor/v1'
MAX_BYTES=MAX_STATE_BYTES+8192
FIELDS=set('schema context_id update_id retention original_state prepared_at automatic_actuation'.split())
REF_FIELDS=set('schema context_id blob_sha256 blob_signature retained_at receipt_id'.split())


@dataclass(frozen=True)
class PredecessorContext:
    content:bytes
    def __post_init__(self):
        if not isinstance(self.content,bytes) or not 1<=len(self.content)<=MAX_BYTES:
            raise ValueError('bounded immutable observation predecessor context required')
        v=loads(self.content)
        if (not isinstance(v,dict) or set(v)!=FIELDS or v['schema']!=SCHEMA or v['automatic_actuation'] is not False
                or v['context_id']!=identity({k:x for k,x in v.items() if k!='context_id'}) or canonical(v)!=self.content):
            raise ValueError('identified original observation predecessor context required')
        if not isinstance(v['update_id'],str) or not DIGEST.fullmatch(v['update_id']):raise ValueError('original observation identity required')
        update_reference(v['retention'])
        state=validate_household_state(v['original_state'],now=v['prepared_at'])
        if clock(state['published_at'])>clock(v['prepared_at']):raise ValueError('future observation predecessor context')
    def to_dict(self):return loads(self.content)


def _validate_update(context,update):
    v=context.to_dict();u=update.to_dict();original=v['original_state']
    update_reference(v['retention'],update)
    if (v['update_id']!=u['update_id'] or original['state_id']!=u['expected_previous_state_id']
            or clock(original['published_at'])>clock(u['prepared_at']) or clock(u['prepared_at'])>clock(v['prepared_at'])
            or clock(v['retention']['retained_at'])>clock(v['prepared_at'])):
        raise ValueError('exact captured observation predecessor required')
    validate_observation_advance(update,previous_state=original,now=v['prepared_at'])
    return original


def applicable(context,update,previous):
    original=_validate_update(context,update)
    if (previous is None or previous['snapshot']!=original['snapshot']
            or previous['generation_sequence']<=original['generation_sequence']
            or clock(previous['published_at'])<clock(original['published_at'])):
        raise ValueError('observation predecessor physical snapshot changed')
    return original


def prepare(store,retention,*,previous,clock_now,guard):
    guard();update=read_observation_update(store,retention,guard=guard)
    pin=update.to_dict()['expected_previous_state_id']
    if pin is None:raise ValueError('captured observation predecessor required')
    path=Path(store)/'objects'/(pin+'.json');raw=_private_file(path,MAX_STATE_BYTES)[0]
    original=loads(raw)
    if original.get('state_id')!=pin or canonical(original)!=raw:raise ValueError('original observation predecessor bytes differ')
    v=dict(schema=SCHEMA,update_id=update.to_dict()['update_id'],retention=retention,
        original_state=original,prepared_at=clock_now().isoformat(),automatic_actuation=False)
    v['context_id']=identity(v);context=PredecessorContext(canonical(v));_validate_update(context,update)
    if previous!=original:applicable(context,update,previous)
    guard()
    if _private_file(path,MAX_STATE_BYTES)[0]!=raw:raise ValueError('original observation predecessor changed')
    return context


def _reference(value,context=None):
    if (not isinstance(value,dict) or set(value)!=REF_FIELDS or value['schema']!=REFERENCE
            or len(canonical(value))>4096 or value['receipt_id']!=identity({k:v for k,v in value.items() if k!='receipt_id'})):
        raise ValueError('closed observation predecessor retention required')
    for key in ('context_id','blob_sha256'):
        if not isinstance(value[key],str) or not DIGEST.fullmatch(value[key]):raise ValueError('original predecessor identity required')
    signature=value['blob_signature']
    if not isinstance(signature,list) or len(signature)!=5 or any(type(x) is not int or x<0 for x in signature):
        raise ValueError('original predecessor blob signature required')
    at=clock(value['retained_at'])
    if max(signature[-2:])>int(at.timestamp()*1_000_000_000):raise ValueError('predecessor blob changed after retention')
    if context is not None:
        if (value['context_id']!=context.to_dict()['context_id'] or value['blob_sha256']!=sha256(context.content).hexdigest()
                or clock(context.to_dict()['prepared_at'])>at):raise ValueError('original predecessor bytes or clocks differ')
    return loads(canonical(value))


def retain(context,*,store,clock_now,guard,maximum_store_bytes):
    if not isinstance(context,PredecessorContext):raise ValueError('immutable observation predecessor context required')
    if type(maximum_store_bytes) is not int or not 1<=maximum_store_bytes<=MAX_ARCHIVE_BYTES:raise ValueError('bounded shared archive required')
    root=Path(store);_directory(root);folder=root/'weather-blobs';_directory(folder)
    context=PredecessorContext(context.content);pin=sha256(context.content).hexdigest();encoded=blobs.encode_input_blob(context.content)
    _validate_update(context,read_observation_update(store,context.to_dict()['retention'],guard=guard))
    def check():
        guard()
        if clock(clock_now().isoformat())<clock(context.to_dict()['prepared_at']):raise ValueError('predecessor retention precedes preparation')
    check();fd=os.open(root/'publication.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);check();recover_pending_links(folder,maximum=blobs.MAX_ORIGINAL)
        target=folder/(pin+'.json')
        try:old=blobs.read_weather_blob_for_retention(root,pin,blobs.MAX_ORIGINAL)
        except FileNotFoundError:old=None
        if old is not None and old!=encoded:raise ValueError('immutable observation predecessor differs')
        additional=len(encoded) if old is None else 0
        if blobs.archive_size(root,reserve=int(old is None))+additional>maximum_store_bytes:
            raise ValueError('shared state retention budget exhausted; retain originals')
        if additional and shutil.disk_usage(root).free<2*additional+32*1024**2:raise ValueError('predecessor retention disk reserve exhausted')
        check();blobs.retain_under_lock(target,encoded);check()
        ref=dict(schema=REFERENCE,context_id=context.to_dict()['context_id'],blob_sha256=pin,
            blob_signature=blobs.weather_blob_signature_for_retention(root,pin),retained_at=clock_now().isoformat())
        ref['receipt_id']=identity(ref);ref=_reference(ref,context)
        check()
        if (blobs.weather_blob_signature_for_retention(root,pin)!=ref['blob_signature'] or
                blobs.read_weather_blob_for_retention(root,pin,blobs.MAX_ORIGINAL)!=encoded):
            raise ValueError('observation predecessor custody changed')
        return ref
    finally:os.close(fd)


def read(store,reference,*,guard=lambda:None):
    guard();reference=_reference(reference);raw=blobs._read_input_blob(store,reference)
    context=PredecessorContext(raw);_reference(reference,context)
    update=read_observation_update(store,context.to_dict()['retention'],guard=guard);_validate_update(context,update)
    guard()
    if blobs._read_input_blob(store,reference)!=raw:raise ValueError('observation predecessor changed during replay')
    return context
