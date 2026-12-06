"""Bounded lossless byte custody shared by preparations and original reports.

This is transport, not a numerical model or evidence-lifetime policy. Original
canonical bytes, clocks and identities are never rewritten. Content-defined
boundaries permit reuse despite changed surrounding metadata. Existing owner
quota, immutable-write and readback gates still own every physical write.
"""
from hashlib import sha256
from pathlib import Path
from .contracts import canonical,identity,digest

SCHEMA='earthship-sensitivity-byte-stream/v1'
BLOCK_SCHEMA='earthship-sensitivity-byte-block/v1'
ALGORITHM='gear64-min64k-mask17-max256k/v1'
MAX_BYTES=16*1024**2
MIN_BLOCK=64*1024
MAX_BLOCK=256*1024
MAX_BLOCKS=MAX_BYTES//MIN_BLOCK+1
MAX_ENCODED_BLOCK=4*MAX_BLOCK//3+4096
_MASK=(1<<64)-1
_GEAR=tuple(int.from_bytes(sha256(b'earthship-sensitivity-gear/v1'+bytes([n])).digest()[:8],'big') for n in range(256))


def split_bytes(raw,*,guard=lambda:None):
    if type(raw) is not bytes or not 0<len(raw)<=MAX_BYTES:
        raise ValueError('bounded original sensitivity bytes required')
    start=rolling=0
    for end,byte in enumerate(raw,1):
        rolling=((rolling<<1)+_GEAR[byte])&_MASK
        size=end-start
        if size%MIN_BLOCK==0:guard()
        if size>=MIN_BLOCK and (rolling&((1<<17)-1)==0 or size>=MAX_BLOCK):
            yield raw[start:end]
            start=end;rolling=0
    if start<len(raw):yield raw[start:]
    guard()


def validate_block(value,*,expected_sha256=None):
    from .scenario_retention import _unzip
    if (not isinstance(value,dict) or set(value)!={'schema','bytes','bytes_sha256','gzip_base64'}
            or value['schema']!=BLOCK_SCHEMA or type(value['bytes']) is not int
            or not 0<value['bytes']<=MAX_BLOCK):
        raise ValueError('closed bounded sensitivity byte block required')
    digest(value['bytes_sha256'])
    if expected_sha256 is not None and value['bytes_sha256']!=digest(expected_sha256):
        raise ValueError('original sensitivity byte block identity differs')
    raw=_unzip(value['gzip_base64'],MAX_BLOCK)
    if len(raw)!=value['bytes'] or sha256(raw).hexdigest()!=value['bytes_sha256']:
        raise ValueError('original sensitivity byte block bytes differ')
    return raw


def _descriptor(value):
    if (not isinstance(value,dict) or set(value)!={'schema','algorithm','bytes','bytes_sha256','blocks','storage_id'}
            or value['schema']!=SCHEMA or value['algorithm']!=ALGORITHM
            or value['storage_id']!=identity({k:v for k,v in value.items() if k!='storage_id'})
            or type(value['bytes']) is not int or not 0<value['bytes']<=MAX_BYTES
            or not isinstance(value['blocks'],list) or not 1<=len(value['blocks'])<=MAX_BLOCKS):
        raise ValueError('closed bounded original sensitivity byte stream required')
    digest(value['bytes_sha256']);total=0
    for n,row in enumerate(value['blocks']):
        if (not isinstance(row,dict) or set(row)!={'sha256','bytes'} or type(row['bytes']) is not int
                or not 0<row['bytes']<=MAX_BLOCK or n<len(value['blocks'])-1 and row['bytes']<MIN_BLOCK):
            raise ValueError('ordered bounded sensitivity byte block reference required')
        digest(row['sha256']);total+=row['bytes']
    if total!=value['bytes']:raise ValueError('original sensitivity byte stream length differs')


def archive_bytes(root,raw,*,guard=lambda:None):
    from .scenario_retention import _read,_write,_zip
    from .shadow import ShadowStore,_directory
    state=ShadowStore(Path(root));directory=state.root/'scenario-reports';_directory(directory)
    refs=[]
    for block in split_bytes(raw,guard=guard):
        pin=sha256(block).hexdigest()
        path=directory/('block-'+pin+'.json')
        try:existing=_read(path,MAX_ENCODED_BLOCK)
        except FileNotFoundError:existing=None
        if existing is not None:
            if validate_block(existing,expected_sha256=pin)!=block:
                raise ValueError('retained sensitivity byte block differs')
        else:
            value=dict(schema=BLOCK_SCHEMA,bytes=len(block),bytes_sha256=pin,gzip_base64=_zip(block))
            if len(canonical(value))>MAX_ENCODED_BLOCK:raise ValueError('bounded encoded sensitivity byte block required')
            _write(state,path,value,guard)
        refs.append(dict(sha256=pin,bytes=len(block)))
    value=dict(schema=SCHEMA,algorithm=ALGORITHM,bytes=len(raw),bytes_sha256=sha256(raw).hexdigest(),blocks=refs)
    value['storage_id']=identity(value);_descriptor(value);guard()
    if restore_bytes(root,value,guard=guard)!=raw:raise ValueError('original sensitivity byte stream readback differs')
    return value


def restore_bytes(root,value,*,guard=lambda:None):
    from .scenario_retention import _read
    _descriptor(value);directory=Path(root)/'scenario-reports';result=bytearray()
    for row in value['blocks']:
        guard()
        raw=validate_block(_read(directory/('block-'+row['sha256']+'.json'),MAX_ENCODED_BLOCK),expected_sha256=row['sha256'])
        if len(raw)!=row['bytes'] or len(result)+len(raw)>value['bytes']:
            raise ValueError('original sensitivity byte stream block length differs')
        result.extend(raw)
    raw=bytes(result)
    if len(raw)!=value['bytes'] or sha256(raw).hexdigest()!=value['bytes_sha256']:
        raise ValueError('original sensitivity byte stream bytes differ')
    guard();return raw
