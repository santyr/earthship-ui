"""Lossless content-addressed storage for repeated private weather originals.

No original identities or clocks change. Publication owns quota admission and
writes every blob before exposing the capsule or public pointer.
"""
import base64,gzip,io
from hashlib import sha256
from .codec import canonical,loads,identity
from .state_fields import DIGEST

MAX_BYTES=16*1024**2
SCHEMA='earthship-cycle-weather-capsule/v2'
INDEPENDENT_SCHEMA='earthship-cycle-weather-capsule/v3'


def _pack(raw):
    return base64.b64encode(gzip.compress(raw,mtime=0)).decode()


def _unpack(value):
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(value,validate=True))) as stream:
            raw=stream.read(MAX_BYTES+1)
    except (OSError,EOFError,ValueError,TypeError) as error:
        raise ValueError('bounded weather storage payload required') from error
    if len(raw)>MAX_BYTES:raise ValueError('bounded weather storage payload required')
    return raw


def encode(value):
    raw=canonical(value)
    if len(raw)>MAX_BYTES:raise ValueError('bounded weather original required')
    body=loads(raw);refs=[];blobs={}
    # Split individual immutable source/model originals, rather than a changing
    # aggregate map, so one new forecast does not duplicate all fitted models.
    paths=[]
    native=body.get('native_forecast',{})
    if isinstance(native,dict) and 'source_original' in native:paths.append(('native_forecast','source_original'))
    production=body.get('production',{})
    for field in ('source_originals','model_originals','admissions'):
        entries=production.get(field,{}) if isinstance(production,dict) else {}
        if isinstance(entries,dict):paths.extend(('production',field,k) for k in sorted(entries))
    independent=body.get('schema')=='earthship-cycle-weather-original/v2'
    if independent:
        paths.extend((('source_receipt',),('input_snapshot',),('frozen_inputs',)))
    if len(paths)>64:raise ValueError('bounded weather original references required')
    for path in paths:
        parent=body
        for key in path[:-1]:parent=parent[key]
        original=parent.pop(path[-1]);encoded=canonical(original);pin=sha256(encoded).hexdigest()
        blob=dict(schema='earthship-weather-original-blob/v1',bytes_sha256=pin,
                  uncompressed_bytes=len(encoded),gzip_base64=_pack(encoded))
        blob_raw=canonical(blob)
        if len(blob_raw)>MAX_BYTES:raise ValueError('bounded compressed weather blob required')
        blobs[pin]=blob_raw;refs.append(dict(path=list(path),bytes_sha256=pin))
    capsule=dict(schema=INDEPENDENT_SCHEMA if independent else SCHEMA,weather_id=value['weather_id'],evidence_id=value['evidence_id'],
                 uncompressed_bytes=len(raw),original_bytes_sha256=sha256(raw).hexdigest(),
                 gzip_base64=_pack(canonical(body)),references=refs)
    capsule['capsule_id']=identity(capsule)
    capsule_raw=canonical(capsule)
    if len(capsule_raw)>MAX_BYTES:raise ValueError('bounded compressed weather capsule required')
    return capsule_raw,blobs


def decode(capsule,read_blob):
    fields=set('schema weather_id evidence_id uncompressed_bytes original_bytes_sha256 gzip_base64 references capsule_id'.split())
    if (not isinstance(capsule,dict) or set(capsule)!=fields or capsule['schema'] not in (SCHEMA,INDEPENDENT_SCHEMA) or
        identity({k:v for k,v in capsule.items() if k!='capsule_id'})!=capsule['capsule_id'] or
        type(capsule['uncompressed_bytes']) is not int or not 1<=capsule['uncompressed_bytes']<=MAX_BYTES or
        not isinstance(capsule['references'],list) or len(capsule['references'])>64):
        raise ValueError('weather storage capsule differs')
    body=loads(_unpack(capsule['gzip_base64']));seen=set();expanded=len(canonical(body))
    for ref in capsule['references']:
        if not isinstance(ref,dict) or set(ref)!={'path','bytes_sha256'}:raise ValueError('weather storage reference differs')
        path=ref['path'];pin=ref['bytes_sha256']
        original_path=(isinstance(path,list) and (path==['native_forecast','source_original'] or len(path)==3 and path[0]=='production' and path[1] in ('source_originals','model_originals','admissions')))
        independent_path=(capsule['schema']==INDEPENDENT_SCHEMA and isinstance(path,list) and
            path in (['source_receipt'],['input_snapshot'],['frozen_inputs']))
        if (not isinstance(path,list) or not all(isinstance(k,str) for k in path) or not (original_path or independent_path) or
            tuple(path) in seen or not isinstance(pin,str) or not DIGEST.fullmatch(pin)):
            raise ValueError('weather storage reference differs')
        seen.add(tuple(path));blob=loads(read_blob(pin))
        if (set(blob)!=set('schema bytes_sha256 uncompressed_bytes gzip_base64'.split()) or
            blob['schema']!='earthship-weather-original-blob/v1' or blob['bytes_sha256']!=pin or
            type(blob['uncompressed_bytes']) is not int or not 1<=blob['uncompressed_bytes']<=MAX_BYTES):
            raise ValueError('weather storage blob differs')
        original=_unpack(blob['gzip_base64']);expanded+=len(original)
        if expanded>MAX_BYTES or len(original)!=blob['uncompressed_bytes'] or sha256(original).hexdigest()!=pin:
            raise ValueError('weather storage blob bytes differ')
        parent=body
        try:
            for key in path[:-1]:parent=parent[key]
            if not isinstance(parent,dict) or path[-1] in parent:raise ValueError('weather storage path differs')
            parent[path[-1]]=loads(original)
        except (KeyError,TypeError) as error:raise ValueError('weather storage path differs') from error
    raw=canonical(body)
    if capsule['schema']==INDEPENDENT_SCHEMA and body.get('schema')!='earthship-cycle-weather-original/v2':raise ValueError('independent weather storage version differs')
    if (len(raw)!=capsule['uncompressed_bytes'] or sha256(raw).hexdigest()!=capsule['original_bytes_sha256'] or
        any(body.get(k)!=capsule[k] for k in ('weather_id','evidence_id'))):
        raise ValueError('reconstructed original weather differs')
    return body
