from copy import deepcopy
import base64,zlib
import pytest
from household.codec import canonical
from household.pv_original_capsule import encode,decode,MAX_ORIGINAL


def test_lossless_custody_preserves_literal_clock_and_original_bytes():
    value=dict(schema='synthetic-original/v1',clock='2026-11-01T01:30:00-06:00',rows=[dict(value=i/7) for i in range(300)])
    encoded=encode(value);assert decode(encoded)==value
    assert canonical(decode(encoded))==canonical(value)


@pytest.mark.parametrize('damage',['digest','length','negative','boolean_length','extra','encoding','base64','truncated','trailing','schema','noncanonical'])
def test_invalid_or_unbounded_compressed_custody_is_refused(damage):
    raw=encode(dict(schema='synthetic-original/v1',data=list(range(100))));v=__import__('json').loads(raw)
    if damage=='digest':v['original_sha256']='f'*64
    elif damage=='length':v['uncompressed_bytes']=MAX_ORIGINAL+1
    elif damage=='negative':v['uncompressed_bytes']=-1
    elif damage=='boolean_length':v['uncompressed_bytes']=True
    elif damage=='extra':v['unknown']=True
    elif damage=='encoding':v['encoding']='gzip'
    elif damage=='base64':v['data']='!'
    elif damage=='schema':v['original_schema']='different/v1'
    elif damage in ('truncated','trailing'):
        compressed=base64.b64decode(v['data']);v['data']=base64.b64encode(compressed[:-1] if damage=='truncated' else compressed+b'tail').decode()
    raw=canonical(v)+(b'\n' if damage=='noncanonical' else b'')
    with pytest.raises(ValueError):decode(raw)


def test_bomb_length_and_nonfinite_originals_are_refused():
    value=dict(schema='synthetic-original/v1',data='x'*(MAX_ORIGINAL+1))
    with pytest.raises(ValueError):encode(value)
    with pytest.raises(ValueError):encode(dict(schema='synthetic/v1',value=float('nan')))
    with pytest.raises(ValueError):decode(b'[]')
