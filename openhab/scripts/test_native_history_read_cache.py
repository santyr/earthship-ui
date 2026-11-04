"""History scans preserve custody while limiting completed immutable-read cache."""
from hashlib import sha256
from pathlib import Path
import json,os
import pytest
import household_native_history as history


def original(tmp_path,*,large=True,name=None):
    raw=json.dumps({'original':True,'payload':'x'*(70000 if large else 20)}).encode()
    path=tmp_path/(name or (sha256(raw).hexdigest()+'.household-model-plan-v6.json'))
    path.write_bytes(raw);path.chmod(0o600)
    with path.open('rb') as f:os.fsync(f.fileno())
    return path,raw


def test_large_immutable_history_read_releases_cache_without_changing_custody(tmp_path,monkeypatch):
    path,raw=original(tmp_path);before=path.stat();calls=[];normal=os.posix_fadvise
    def advise(fd,offset,length,advice):
        calls.append((fd,offset,length,advice));return normal(fd,offset,length,advice)
    monkeypatch.setattr(os,'posix_fadvise',advise)
    inv=history.Inventory(lambda:None);value=inv.read(path)
    assert value==json.loads(raw) and path.read_bytes()==raw
    assert inv.files[str(path)]['sha256']==sha256(raw).hexdigest()
    after=path.stat()
    assert (before.st_ino,before.st_size,before.st_mode,before.st_mtime_ns,before.st_ctime_ns)==(after.st_ino,after.st_size,after.st_mode,after.st_mtime_ns,after.st_ctime_ns)
    assert len(calls)==1
    fd,offset,length,advice=calls[0]
    assert offset==0 and length==0 and advice==os.POSIX_FADV_DONTNEED
    with pytest.raises(OSError):os.fstat(fd)


@pytest.mark.parametrize('large,name',[(False,None),(True,'samples.json')])
def test_small_or_mutable_index_reads_do_not_evict_hot_cache(tmp_path,monkeypatch,large,name):
    path,raw=original(tmp_path,large=large,name=name)
    def refuse(*args):raise AssertionError('hot metadata cache must be preserved')
    monkeypatch.setattr(os,'posix_fadvise',refuse)
    assert history.Inventory(lambda:None).read(path)==json.loads(raw)


def test_cache_advice_failure_preserves_original_validation_and_bytes(tmp_path,monkeypatch):
    path,raw=original(tmp_path);calls=[]
    def unsupported(*args):calls.append(1);raise OSError('advice unavailable')
    monkeypatch.setattr(os,'posix_fadvise',unsupported)
    inv=history.Inventory(lambda:None)
    assert inv.read(path)==json.loads(raw) and len(calls)==1
    assert inv.files[str(path)]['sha256']==sha256(raw).hexdigest() and path.read_bytes()==raw


def test_cache_advice_cannot_hide_replaced_history_original(tmp_path,monkeypatch):
    path,raw=original(tmp_path)
    def replace(fd,*args):
        changed=path.with_name('replacement');changed.write_bytes(raw);changed.chmod(0o600);os.replace(changed,path)
    monkeypatch.setattr(os,'posix_fadvise',replace)
    with pytest.raises(ValueError,match='history original changed'):
        history.Inventory(lambda:None).read(path)


def test_cache_advice_never_accepts_invalid_original_json(tmp_path,monkeypatch):
    path,raw=original(tmp_path);path.write_bytes(raw[:-1]);calls=[]
    monkeypatch.setattr(os,'posix_fadvise',lambda *args:calls.append(1))
    with pytest.raises(ValueError):history.Inventory(lambda:None).read(path)
