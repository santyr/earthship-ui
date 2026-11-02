"""Source storage policy and quota accounting; no live-data or retention deletion."""
from datetime import timedelta
from pathlib import Path
import gzip,os
import pytest
from household.codec import canonical
import household.source_handoff as handoff
from test_household_source_handoff import packet,later_packet,NOW,REV,RUNTIME

POLICY={'encoding':'gzip','maximum_store_bytes':1024**3}

def test_lossless_packed_source_and_legacy_originals_coexist(tmp_path):
    store=tmp_path/'intake';first=packet(tmp_path)
    handoff.retain(first,store=store,guard=lambda:None)
    old=store/'originals'/(first['handoff_id']+'.json');original=old.read_bytes();info=old.stat()
    second=later_packet(first)
    handoff.retain(second,store=store,guard=lambda:None,encoding='gzip')
    item=handoff.read(store)
    assert item['document']==second and item['path'].suffix=='.gz'
    assert gzip.decompress(item['path'].read_bytes())==canonical(second)
    assert item['path'].stat().st_size<len(canonical(second))
    assert old.read_bytes()==original and old.stat().st_mtime_ns==info.st_mtime_ns
    handoff.unchanged(item)

def test_acquisition_uses_explicit_storage_policy(tmp_path):
    first=packet(tmp_path)
    result=handoff.retain_collection(dict(status='collected',originals=first['sources']),producer=first['producer'],
        code_revision=REV,runtime_manifest=RUNTIME,store=tmp_path/'intake',guard=lambda:None,
        clock_now=lambda:NOW+timedelta(seconds=2),storage=POLICY)
    item=handoff.read(tmp_path/'intake')
    assert result['handoff_id']==first['handoff_id'] and item['document']==first
    assert item['path'].suffix=='.gz'

@pytest.mark.parametrize('damage',['encoding','maximum','boolean','extra'])
def test_bad_storage_policy_cannot_create_intake(tmp_path,damage):
    policy=dict(POLICY)
    if damage=='encoding':policy['encoding']='arbitrary'
    elif damage=='maximum':policy['maximum_store_bytes']=2*1024**3+1
    elif damage=='boolean':policy['maximum_store_bytes']=True
    else:policy['delete_originals']=True
    first=packet(tmp_path)
    with pytest.raises(ValueError):handoff.retain_collection(dict(status='collected',originals=first['sources']),
        producer=first['producer'],code_revision=REV,runtime_manifest=RUNTIME,store=tmp_path/'intake',
        guard=lambda:None,clock_now=lambda:NOW+timedelta(seconds=2),storage=policy)
    assert not (tmp_path/'intake').exists()

@pytest.mark.parametrize('damage',['truncated','crc','expanded','different_document'])
def test_packed_original_damage_cannot_be_current(tmp_path,damage):
    first=packet(tmp_path);store=tmp_path/'intake'
    handoff.retain(first,store=store,guard=lambda:None,encoding='gzip')
    item=handoff.read(store);raw=item['path'].read_bytes()
    if damage=='truncated':changed=raw[:-8]
    elif damage=='crc':changed=raw[:-8]+bytes([raw[-8]^1])+raw[-7:]
    elif damage=='expanded':changed=gzip.compress(b'x'*(handoff.MAX_BYTES+1),mtime=0)
    else:changed=gzip.compress(canonical(later_packet(first)),mtime=0)
    item['path'].write_bytes(changed)
    with pytest.raises(ValueError):handoff.read(store)

def test_quota_does_not_reread_thirty_days_of_historical_payload(tmp_path,monkeypatch):
    first=packet(tmp_path);store=tmp_path/'intake';originals=store/'originals'
    store.mkdir(mode=0o700);originals.mkdir(mode=0o700)
    # Sparse, deliberately unqualified historical bytes are quota occupants,
    # never decoded or treated as measurements. They simulate actual size/count.
    for i in range(8640):
        fd=os.open(originals/f'unknown-{i:05}.bin',os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        try:os.ftruncate(fd,62035)
        finally:os.close(fd)
    actual=handoff._private_file;reads=[];guards=[]
    def bounded_read(path,maximum):
        reads.append(Path(path))
        assert len(reads)<16,'publication reread historical payloads'
        return actual(path,maximum)
    monkeypatch.setattr(handoff,'_private_file',bounded_read)
    handoff.retain(first,store=store,guard=lambda:guards.append(True),encoding='gzip',maximum_store_bytes=POLICY['maximum_store_bytes'])
    assert handoff.read(store)['document']==first and len(guards)<600
    assert (originals/'unknown-00000.bin').stat().st_size==62035

def test_late_quota_inventory_mutation_keeps_prior_pointer(tmp_path):
    store=tmp_path/'intake';first=packet(tmp_path);second=later_packet(first)
    handoff.retain(first,store=store,guard=lambda:None,encoding='gzip')
    pointer=(store/'current.json').read_bytes();other=store/'unknown';other.write_bytes(b'a');other.chmod(0o600)
    target=store/'originals'/(second['handoff_id']+'.json.gz');changed=[]
    def guard():
        if target.exists() and not changed:other.write_bytes(b'b');changed.append(True)
    with pytest.raises(ValueError,match='inventory'):
        handoff.retain(second,store=store,guard=guard,encoding='gzip')
    assert (store/'current.json').read_bytes()==pointer and target.exists()
