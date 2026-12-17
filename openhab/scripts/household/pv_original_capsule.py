"""Bounded lossless custody; original bytes and clocks are never rewritten."""
import base64,binascii,zlib
from hashlib import sha256
from .codec import canonical,loads
from .state_fields import DIGEST
SCHEMA='earthship-pv-original-capsule/v1'
MAX_ORIGINAL=8*1024**2
MAX_CAPSULE=2*1024**2
FIELDS=set('schema original_schema uncompressed_bytes original_sha256 encoding data'.split())

def encode(value):
    if not isinstance(value,dict) or not isinstance(value.get('schema'),str):raise ValueError('identified PV original required')
    raw=canonical(value)
    if not 1<=len(raw)<=MAX_ORIGINAL:raise ValueError('bounded PV original required')
    result=canonical(dict(schema=SCHEMA,original_schema=value['schema'],uncompressed_bytes=len(raw),
        original_sha256=sha256(raw).hexdigest(),encoding='zlib-base64-v1',data=base64.b64encode(zlib.compress(raw,9)).decode()))
    if len(result)>MAX_CAPSULE:raise ValueError('bounded compressed PV original required')
    return result

def decode(raw):
    try:
        if not isinstance(raw,bytes) or len(raw)>MAX_CAPSULE:raise ValueError()
        v=loads(raw)
        if (not isinstance(v,dict) or set(v)!=FIELDS or canonical(v)!=raw or v['schema']!=SCHEMA
                or not isinstance(v['original_schema'],str) or not 1<=len(v['original_schema'])<=128
                or type(v['uncompressed_bytes']) is not int or not 1<=v['uncompressed_bytes']<=MAX_ORIGINAL
                or not isinstance(v['original_sha256'],str) or not DIGEST.fullmatch(v['original_sha256'])
                or v['encoding']!='zlib-base64-v1' or not isinstance(v['data'],str)):raise ValueError()
        packed=base64.b64decode(v['data'],validate=True)
        if base64.b64encode(packed).decode()!=v['data']:raise ValueError()
        stream=zlib.decompressobj();original=stream.decompress(packed,v['uncompressed_bytes']+1)
        if (not stream.eof or stream.unconsumed_tail or stream.unused_data or len(original)!=v['uncompressed_bytes']
                or sha256(original).hexdigest()!=v['original_sha256']):raise ValueError()
        result=loads(original)
        if not isinstance(result,dict) or result.get('schema')!=v['original_schema'] or canonical(result)!=original:raise ValueError()
        return result
    except (ValueError,TypeError,KeyError,RecursionError,UnicodeError,binascii.Error,zlib.error):
        raise ValueError('exact bounded original PV capsule required') from None
