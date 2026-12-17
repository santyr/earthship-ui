"""Synthetic input/admission clocks; no operational publication qualification."""
from datetime import timedelta
from pathlib import Path

import pytest
from test_household_thermal_inputs import source_context,originals,freeze
from test_native_thermal_forecast import ISSUE
from household.codec import identity
from household.weather_originals import retain_thermal_inputs,read_thermal_inputs,validate_thermal_retention
from household import weather_originals as storage


@pytest.fixture
def case(source_context,tmp_path,monkeypatch):
    real=storage._input_blob_signature
    # Like the query fixture, new storage files have explicit synthetic birth
    # clocks because admitted fixture ISSUE is historical. Inode/size stay real.
    monkeypatch.setattr(storage,'_input_blob_signature',lambda path:real(path)[:3]+[0,0])
    return source_context,tmp_path/'shared',monkeypatch


def retain(frozen,root,**changes):
    args=dict(store=root,clock_now=lambda:ISSUE,guard=lambda:None)
    args.update(changes);return retain_thermal_inputs(frozen,**args)


def inventory(root):
    return {str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*') if p.is_file()}


def reseal(value):
    value.pop('receipt_id');value['receipt_id']=identity(value);return value


@pytest.mark.parametrize('prior_entries',[0,3,6,8])
def test_lease_reuses_only_pure_thermal_decoding_and_still_reads_every_blob(case,prior_entries):
    from household.thermal_inputs import FrozenThermalInputs
    c,root,monkeypatch=case;frozen=freeze(c);reference=retain(frozen,root)
    counts=dict(decoded=0,reads=0);decode=FrozenThermalInputs.__post_init__;read=storage._read_input_blob
    def decoding(self):counts['decoded']+=1;return decode(self)
    def reading(*args,**kwargs):counts['reads']+=1;return read(*args,**kwargs)
    monkeypatch.setattr(FrozenThermalInputs,'__post_init__',decoding)
    monkeypatch.setattr(storage,'_read_input_blob',reading)
    with storage.retained_input_reads():
        from types import SimpleNamespace
        for i in range(prior_entries):storage._remember_input(('prior',i),SimpleNamespace(content=b'original'))
        first=read_thermal_inputs(root,reference)
        assert read_thermal_inputs(root,reference) is first
        assert counts==dict(decoded=1,reads=2*(1+len(frozen.source_buffers)))
        child=root/'weather-blobs'/(reference['sources'][0]['blob']['blob_sha256']+'.json')
        child.write_bytes(child.read_bytes()+b' ')
        with pytest.raises(ValueError):read_thermal_inputs(root,reference)
    assert storage._INPUT_READS.get() is None


def test_backbone_origin_cache_keeps_original_byte_limit_including_source_buffers(monkeypatch):
    from types import SimpleNamespace
    monkeypatch.setattr(storage,'MAX_ORIGINAL',10)
    with storage.retained_input_reads():
        storage._remember_input('oversize',SimpleNamespace(content=b'abc',source_buffers=(('raw',b'x'*18),)))
        assert not storage._INPUT_READS.get()
        storage._remember_input('exact',SimpleNamespace(content=b'abc',source_buffers=(('raw',b'x'*17),)))
        storage._remember_input('extra',SimpleNamespace(content=b'x'))
        assert list(storage._INPUT_READS.get())==['exact']
    with storage.retained_input_reads():
        names=[(origin,domain) for origin in ('prior','current','backbone') for domain in ('forecast','weather','thermal')]
        for name in [*names,'extra']:storage._remember_input(name,SimpleNamespace(content=b'x'))
        assert list(storage._INPUT_READS.get())==names


@pytest.mark.parametrize('profile',['compressed-v2','segmented-v1'])
def test_restore_literal_batch_without_original_queries_and_reuse(case,profile):
    c,root,monkeypatch=case
    if profile=='segmented-v1':
        from test_native_temperature_segmented_integration import retained_inputs
        retained_inputs(c[3]/'segments',c[1],monkeypatch)
    frozen=freeze(c,source_profile=profile);reference=retain(frozen,root)
    assert validate_thermal_retention(reference,frozen)==reference
    before=inventory(root);assert not (root/'current.json').exists()
    assert retain(frozen,root)==reference and inventory(root)==before
    assert len(list((root/'weather-blobs').glob('*.json')))==1+len(frozen.source_buffers)
    for path,_ in frozen.source_buffers:Path(path).unlink()
    restored=read_thermal_inputs(root,reference)
    assert restored==frozen and restored.to_dict()==frozen.to_dict()
    assert inventory(root)==before
    with pytest.raises((ValueError,OSError)):restored.verify_sources()


@pytest.mark.parametrize('bucket',['objects','weather-originals','weather-emissions','weather-blobs','advice-originals'])
def test_entire_shared_archive_counts_before_first_batch_write(case,bucket):
    c,root,_=case;frozen=freeze(c);directory=root/bucket;directory.mkdir(parents=True,mode=0o700)
    root.chmod(0o700);path=directory/('c'*64+'.json');path.write_bytes(b'x'*37);path.chmod(0o600)
    total=sum(len(storage.encode_input_blob(raw)) for _,raw in frozen.source_buffers)+len(storage.encode_input_blob(frozen.content))
    before=inventory(root)
    with pytest.raises(ValueError,match='budget'):retain(frozen,root,maximum_store_bytes=total+36)
    after=inventory(root);after.pop('publication.lock',None)
    assert after==before
    reference=retain(frozen,root,maximum_store_bytes=total+37)
    assert read_thermal_inputs(root,reference)==frozen
    assert path.read_bytes()==b'x'*37


def test_interrupted_partial_batch_retained_counted_and_reused(case):
    c,root,monkeypatch=case;frozen=freeze(c);real=storage.retain_under_lock;written=[]
    def interrupted(path,raw):
        real(path,raw);written.append(path)
        if len(written)==1:raise RuntimeError('simulated owner interruption')
    monkeypatch.setattr(storage,'retain_under_lock',interrupted)
    with pytest.raises(RuntimeError):retain(frozen,root)
    before=inventory(root);assert len(written)==1 and len(before)==2
    assert not (root/'current.json').exists()
    with pytest.raises(ValueError,match='budget'):retain(frozen,root,maximum_store_bytes=1)
    assert inventory(root)==before
    monkeypatch.setattr(storage,'retain_under_lock',real)
    reference=retain(frozen,root)
    assert all(inventory(root)[key]==raw for key,raw in before.items())
    assert read_thermal_inputs(root,reference)==frozen


@pytest.mark.parametrize('damage',['missing','bytes','replace','signature','clock','inventory','id','duplicate'])
def test_changed_resealed_or_incomplete_retention_refused(case,damage):
    c,root,_=case;frozen=freeze(c);reference=retain(frozen,root)
    child=reference['sources'][0]['blob'];path=root/'weather-blobs'/(child['blob_sha256']+'.json')
    if damage=='missing':path.unlink()
    elif damage=='bytes':
        raw=path.read_bytes();path.write_bytes(b'!'+raw[1:])
    elif damage=='replace':
        # Keep the old inode allocated until replacement. This fixture masks
        # clocks, so unlink/create can accidentally reuse its entire signature.
        replacement=path.with_suffix('.replacement')
        replacement.write_bytes(path.read_bytes());replacement.chmod(0o600)
        replacement.replace(path)
    elif damage=='signature':child['blob_signature'][1]+=1;reseal(reference)
    elif damage=='clock':reference['retained_at']=(ISSUE+timedelta(seconds=1)).isoformat();reseal(reference)
    elif damage=='inventory':reference['sources'].pop();reseal(reference)
    elif damage=='id':reference['inputs_id']='d'*64;reseal(reference)
    else:reference['sources'].append(reference['sources'][0]);reseal(reference)
    with pytest.raises((ValueError,OSError)):read_thermal_inputs(root,reference)


def test_original_blob_birth_cannot_follow_receipt(case):
    c,root,_=case;reference=retain(freeze(c),root)
    reference['capsule']['blob_signature'][-1]=int(ISSUE.timestamp())*10**9+1;reseal(reference)
    with pytest.raises(ValueError,match='readback'):read_thermal_inputs(root,reference)


def test_expiry_and_caller_mutation_do_not_redirect_restore(case):
    c,root,_=case;frozen=freeze(c)
    with pytest.raises(ValueError):retain(frozen,root,clock_now=lambda:ISSUE+timedelta(microseconds=1))
    assert not root.exists()
    reference=retain(frozen,root);changed=[]
    def mutate():
        if not changed:reference['sources'].clear();changed.append(True)
    restored=read_thermal_inputs(root,reference,guard=mutate)
    assert restored==frozen and reference['sources']==[]


def test_complete_batch_obeys_object_count_before_writing(case):
    c,root,monkeypatch=case;frozen=freeze(c)
    monkeypatch.setattr(storage,'MAX_OBJECTS',len(frozen.source_buffers))
    with pytest.raises(ValueError,match='object-count'):retain(frozen,root)
    assert list((root/'weather-blobs').iterdir())==[]


def test_checkpoint_and_interrupted_originals_count_toward_quota(case):
    c,root,_=case;frozen=freeze(c);root.mkdir(mode=0o700)
    checkpoint=root/'forecast-opportunity.json';checkpoint.write_bytes(b'{}');checkpoint.chmod(0o600)
    directory=root/'weather-blobs';directory.mkdir(mode=0o700)
    pending=directory/('.pending-'+'a'*32);pending.write_bytes(b'unfinished');pending.chmod(0o600)
    total=sum(len(storage.encode_input_blob(raw)) for _,raw in frozen.source_buffers)+len(storage.encode_input_blob(frozen.content))
    with pytest.raises(ValueError,match='budget'):retain(frozen,root,maximum_store_bytes=total+len(b'{}unfinished')-1)
    retained=directory/('.interrupted-'+'a'*32)
    assert retained.read_bytes()==b'unfinished' and checkpoint.read_bytes()==b'{}'
    assert len(list(directory.iterdir()))==1
    reference=retain(frozen,root,maximum_store_bytes=total+len(b'{}unfinished'))
    assert read_thermal_inputs(root,reference)==frozen and retained.read_bytes()==b'unfinished'


def test_lock_contention_cannot_expose_a_partial_receipt(case):
    import fcntl,os
    c,root,_=case;frozen=freeze(c);root.mkdir(mode=0o700)
    fd=os.open(root/'publication.lock',os.O_CREAT|os.O_RDWR,0o600)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError):retain(frozen,root)
        assert list((root/'weather-blobs').iterdir())==[]
    finally:os.close(fd)


def test_expiry_mid_batch_preserves_written_originals_and_withholds_capsule(case):
    c,root,monkeypatch=case;frozen=freeze(c);now=[ISSUE];written=[];real=storage.retain_under_lock
    def late(path,raw):
        real(path,raw);written.append(path);now[0]=ISSUE+timedelta(seconds=1)
    monkeypatch.setattr(storage,'retain_under_lock',late)
    with pytest.raises(ValueError,match='opportunity'):retain(frozen,root,clock_now=lambda:now[0])
    assert len(written)==1 and written[0].exists()
    assert len(list((root/'weather-blobs').iterdir()))==1
    assert not (root/'current.json').exists()


def test_shared_encoder_preserves_original_weather_blob_bytes():
    from household.codec import canonical
    from household.weather_blob_storage import _pack
    from hashlib import sha256
    raw=b'\x00\xfforiginal query bytes\n'
    expected=canonical(dict(schema='earthship-weather-original-blob/v1',bytes_sha256=sha256(raw).hexdigest(),
        uncompressed_bytes=len(raw),gzip_base64=_pack(raw)))
    assert storage.encode_input_blob(raw)==expected


def test_receipt_birth_validator_uses_actual_filesystem_times(tmp_path):
    from datetime import datetime,timezone
    from household.weather_originals import _thermal_input_receipt
    path=tmp_path/'original';path.write_bytes(b'original');path.chmod(0o600)
    blob=dict(blob_sha256='a'*64,blob_signature=storage._input_blob_signature(path))
    now=datetime.now(timezone.utc)
    reference=dict(schema='earthship-retained-thermal-inputs/v1',inputs_id='b'*64,capsule=blob,
        sources=[dict(path=str(path),blob=blob)],retained_at=now.isoformat())
    reference['receipt_id']=identity(reference)
    assert len(_thermal_input_receipt(reference))==2
    reference['retained_at']=(now-timedelta(seconds=1)).isoformat();reseal(reference)
    with pytest.raises(ValueError,match='readback'):_thermal_input_receipt(reference)


def test_no_callbacks_follow_terminal_batch_signature_checks(case):
    c,root,monkeypatch=case;frozen=freeze(c);reference=retain(frozen,root)
    refs=[reference['capsule'],*(row['blob'] for row in reference['sources'])]
    paths={root/'weather-blobs'/(ref['blob_sha256']+'.json') for ref in refs}
    counts={path:0 for path in paths};real=storage._input_blob_signature
    def signature(path):
        path=Path(path)
        if path in counts:counts[path]+=1
        return real(path)
    def guard():
        assert not all(n>=3 for n in counts.values()), 'callback after complete terminal custody'
    monkeypatch.setattr(storage,'_input_blob_signature',signature)
    assert read_thermal_inputs(root,reference,guard=guard)==frozen
    assert all(n==3 for n in counts.values())
