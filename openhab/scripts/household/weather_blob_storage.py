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
PRODUCTION_SCHEMA='earthship-production-issue-shared-capsule/v1'
PRODUCTION_FIELDS=('source_originals','model_originals','admissions')


def _pack(raw):
    return base64.b64encode(gzip.compress(raw,mtime=0)).decode()


def _unpack(value, *, maximum=MAX_BYTES):
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(value,validate=True))) as stream:
            raw=stream.read(maximum+1)
    except (OSError,EOFError,ValueError,TypeError) as error:
        raise ValueError('bounded weather storage payload required') from error
    if len(raw)>maximum:raise ValueError('bounded weather storage payload required')
    return raw


def encode(value):
    return _encode(value,production_issue=False)


def encode_production_issue(value,*,read_existing_blob=None):
    """Return the descriptor and only the absent blobs. The caller owns retention."""
    if read_existing_blob is not None and not callable(read_existing_blob):
        raise ValueError('explicit existing blob reader required')
    if (not isinstance(value,dict) or value.get('schema')!='earthship-selected-production-weather/v1'
            or value.get('issue_sha256')!=identity({k:v for k,v in value.items() if k!='issue_sha256'})
            or any(not isinstance(value.get(key),dict) for key in PRODUCTION_FIELDS)):
        raise ValueError('original production issue required')
    for field in PRODUCTION_FIELDS:
        for key,entry in value[field].items():
            if not isinstance(key,str) or not DIGEST.fullmatch(key) or not isinstance(entry,dict):
                raise ValueError('bounded original production constituent required')
    return _encode(value,production_issue=True,read_existing_blob=read_existing_blob)


def _encode(value,*,production_issue,read_existing_blob=None):
    raw=canonical(value)
    if len(raw)>MAX_BYTES:raise ValueError('bounded weather original required')
    body=loads(raw);refs=[];blobs={}
    # Split individual immutable source/model originals, rather than a changing
    # aggregate map, so one new forecast does not duplicate all fitted models.
    paths=[]
    native=body.get('native_forecast',{})
    if not production_issue and isinstance(native,dict) and 'source_original' in native:paths.append(('native_forecast','source_original'))
    production=body if production_issue else body.get('production',{})
    prefix=() if production_issue else ('production',)
    for field in PRODUCTION_FIELDS:
        entries=production.get(field,{}) if isinstance(production,dict) else {}
        if isinstance(entries,dict):paths.extend(prefix+(field,k) for k in sorted(entries))
    independent=body.get('schema')=='earthship-cycle-weather-original/v2'
    if independent:
        paths.extend((('source_receipt',),('input_snapshot',),('frozen_inputs',)))
    if len(paths)>64:raise ValueError('bounded weather original references required')
    for path in paths:
        parent=body
        for key in path[:-1]:parent=parent[key]
        original=parent.pop(path[-1]);encoded=canonical(original);pin=sha256(encoded).hexdigest()
        refs.append(dict(path=list(path),bytes_sha256=pin))
        if read_existing_blob is not None:
            try:stored=read_existing_blob(pin)
            except FileNotFoundError:pass
            else:
                if _original_blob(stored,pin)!=encoded:
                    raise ValueError('existing production constituent differs')
                continue
        blob=dict(schema='earthship-weather-original-blob/v1',bytes_sha256=pin,
                  uncompressed_bytes=len(encoded),gzip_base64=_pack(encoded))
        blob_raw=canonical(blob)
        if len(blob_raw)>MAX_BYTES:raise ValueError('bounded compressed weather blob required')
        blobs[pin]=blob_raw
    header=(dict(schema=PRODUCTION_SCHEMA,issue_sha256=value['issue_sha256']) if production_issue else
            dict(schema=INDEPENDENT_SCHEMA if independent else SCHEMA,weather_id=value['weather_id'],evidence_id=value['evidence_id']))
    capsule=dict(**header,
                 uncompressed_bytes=len(raw),original_bytes_sha256=sha256(raw).hexdigest(),
                 gzip_base64=_pack(canonical(body)),references=refs)
    capsule['capsule_id']=identity(capsule)
    capsule_raw=canonical(capsule)
    if len(capsule_raw)>MAX_BYTES:raise ValueError('bounded compressed weather capsule required')
    return capsule_raw,blobs


def _original_blob(stored,pin,*,maximum=MAX_BYTES):
    if type(stored) is not bytes or not 0<len(stored)<=maximum:
        raise ValueError('bounded weather storage blob required')
    blob=loads(stored)
    if (set(blob)!=set('schema bytes_sha256 uncompressed_bytes gzip_base64'.split()) or
            blob['schema']!='earthship-weather-original-blob/v1' or blob['bytes_sha256']!=pin or
            type(blob['uncompressed_bytes']) is not int or not 1<=blob['uncompressed_bytes']<=maximum):
        raise ValueError('weather storage blob differs')
    original=_unpack(blob['gzip_base64'],maximum=maximum)
    if len(original)!=blob['uncompressed_bytes'] or sha256(original).hexdigest()!=pin:
        raise ValueError('weather storage blob bytes differ')
    return original


def decode(capsule,read_blob):
    return _decode(capsule,read_blob,production_issue=False)


def decode_production_issue(capsule,read_blob,expected_issue):
    if not isinstance(capsule,dict) or capsule.get('issue_sha256')!=expected_issue:
        raise ValueError('original production issue identity differs')
    return _decode(capsule,read_blob,production_issue=True)


def _decode(capsule,read_blob,*,production_issue):
    identity_fields=('issue_sha256',) if production_issue else ('weather_id','evidence_id')
    schemas=(PRODUCTION_SCHEMA,) if production_issue else (SCHEMA,INDEPENDENT_SCHEMA)
    fields=set('schema uncompressed_bytes original_bytes_sha256 gzip_base64 references capsule_id'.split()).union(identity_fields)
    if (not isinstance(capsule,dict) or set(capsule)!=fields or capsule['schema'] not in schemas or
        identity({k:v for k,v in capsule.items() if k!='capsule_id'})!=capsule['capsule_id'] or
        type(capsule['uncompressed_bytes']) is not int or not 1<=capsule['uncompressed_bytes']<=MAX_BYTES or
        not isinstance(capsule['references'],list) or len(capsule['references'])>64):
        raise ValueError('weather storage capsule differs')
    body=loads(_unpack(capsule['gzip_base64']));seen=set();expanded=len(canonical(body))
    if production_issue and any(body.get(field)!={} for field in PRODUCTION_FIELDS):
        raise ValueError('production constituent maps must be reconstructed from references')
    for ref in capsule['references']:
        if not isinstance(ref,dict) or set(ref)!={'path','bytes_sha256'}:raise ValueError('weather storage reference differs')
        path=ref['path'];pin=ref['bytes_sha256']
        original_path=(isinstance(path,list) and (path==['native_forecast','source_original'] or len(path)==3 and path[0]=='production' and path[1] in ('source_originals','model_originals','admissions')))
        if production_issue:
            original_path=isinstance(path,list) and len(path)==2 and path[0] in PRODUCTION_FIELDS and isinstance(path[1],str) and DIGEST.fullmatch(path[1])
        independent_path=(capsule['schema']==INDEPENDENT_SCHEMA and isinstance(path,list) and
            path in (['source_receipt'],['input_snapshot'],['frozen_inputs']))
        if (not isinstance(path,list) or not all(isinstance(k,str) for k in path) or not (original_path or independent_path) or
            tuple(path) in seen or not isinstance(pin,str) or not DIGEST.fullmatch(pin)):
            raise ValueError('weather storage reference differs')
        seen.add(tuple(path))
        original=_original_blob(read_blob(pin),pin)
        expanded+=len(original)
        if expanded>MAX_BYTES:raise ValueError('weather storage blob bytes differ')
        parent=body
        try:
            for key in path[:-1]:parent=parent[key]
            if not isinstance(parent,dict) or path[-1] in parent:raise ValueError('weather storage path differs')
            parent[path[-1]]=loads(original)
        except (KeyError,TypeError) as error:raise ValueError('weather storage path differs') from error
    raw=canonical(body)
    if capsule['schema']==INDEPENDENT_SCHEMA and body.get('schema')!='earthship-cycle-weather-original/v2':raise ValueError('independent weather storage version differs')
    if (len(raw)!=capsule['uncompressed_bytes'] or sha256(raw).hexdigest()!=capsule['original_bytes_sha256'] or
        any(body.get(k)!=capsule[k] for k in identity_fields)):
        raise ValueError('reconstructed original weather differs')
    if production_issue and (body.get('schema')!='earthship-selected-production-weather/v1' or
            identity({k:v for k,v in body.items() if k!='issue_sha256'})!=body['issue_sha256']):
        raise ValueError('reconstructed production issue differs')
    return body
