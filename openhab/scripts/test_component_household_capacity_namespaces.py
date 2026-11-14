"""Aggregate recovery must preserve finite reader namespaces and full custody."""
import os, stat
from pathlib import Path
from types import SimpleNamespace
import pytest

LEGACY='legacy-v1'
RECOVERY='expanded-4g-20k-20261107-v1'
NAMESPACE='expanded-8g-32k-forecast20k-20261114-v1'


@pytest.mark.parametrize('policy,files,admitted',[
    (LEGACY,9995,True),(LEGACY,9996,False),
    (RECOVERY,9996,True),(RECOVERY,9997,False),
    (NAMESPACE,9997,True),(NAMESPACE,19996,True),(NAMESPACE,19997,False),
])
@pytest.mark.parametrize('bucket_name',['forecasts','outcomes','owners','packages'])
def test_bucket_policy_preserves_legacy_and_other_reader_ceilings(tmp_path,monkeypatch,policy,files,admitted,bucket_name):
    import component_household_capacity as owner
    root=tmp_path.resolve();bucket=root/bucket_name;bucket.mkdir(mode=0o700);uid=os.getuid()
    if bucket_name!='forecasts' and policy==NAMESPACE:admitted=files<=9996
    def entry(name,path,directory=False):
        return SimpleNamespace(name=name,path=str(path),stat=lambda follow_symlinks=False:
            SimpleNamespace(st_uid=uid,st_mode=(stat.S_IFDIR|0o700) if directory else (stat.S_IFREG|0o600),st_nlink=1,st_size=0))
    class Entries:
        def __init__(self,path):self.path=Path(path)
        def __enter__(self):
            if self.path==root:yield entry(bucket_name,bucket,True)
            else:
                assert self.path==bucket
                for i in range(files):yield entry('original-'+str(i),bucket/str(i))
        def __exit__(self,*args):pass
    monkeypatch.setattr(owner.os,'scandir',Entries)
    monkeypatch.setattr(owner.shutil,'disk_usage',lambda path:SimpleNamespace(free=10*1024**3))
    if admitted:owner.capacity(root,0,guard=lambda:None,policy=policy)
    else:
        with pytest.raises(ValueError,match='original household capacity exhausted'):
            owner.capacity(root,0,guard=lambda:None,policy=policy)


def test_expanded_whole_owner_audit_covers_all_files_without_collection(tmp_path,monkeypatch):
    from household.state_archive_owner_inventory import capture_calibrated_owner
    monkeypatch.delenv('EARTHSHIP_CALIBRATED_ARCHIVE_POLICY',raising=False)
    root=tmp_path/'owner';root.mkdir(mode=0o700)
    for bucket in ['forecasts','outcomes']:(root/bucket).mkdir(mode=0o700)
    for i in range(10000):
        path=root/('forecasts' if i<5000 else 'outcomes')/('retained-'+str(i)+'.original')
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600);os.close(fd)
    with pytest.raises(ValueError,match='existing owner entry budget exhausted'):
        capture_calibrated_owner(root)
    proof=capture_calibrated_owner(root,archive_policy=RECOVERY)
    assert proof['entries']==10002 and len(proof['objects'])==10000
    assert proof['file_inventory_complete'] and proof['total_bytes']==0
    assert proof['counts']=={'protected_owner_control_or_unknown':10000}
    assert not proof['execution_authorized'] and not proof['lifecycle_qualified']
    assert all(row['retain_until'] is None for row in proof['objects'])
    assert sum(1 for folder in root.iterdir() for _ in folder.iterdir())==10000


def test_legacy_owner_proof_is_identical_with_an_explicit_policy(tmp_path,monkeypatch):
    from household.state_archive_owner_inventory import capture_calibrated_owner
    monkeypatch.delenv('EARTHSHIP_CALIBRATED_ARCHIVE_POLICY',raising=False)
    root=tmp_path/'owner';root.mkdir(mode=0o700)
    p=root/'last-result.json';p.write_bytes(b'original');p.chmod(0o600)
    assert capture_calibrated_owner(root)==capture_calibrated_owner(root,archive_policy=LEGACY)


def test_unknown_owner_policy_refuses_before_census(tmp_path,monkeypatch):
    import household.state_archive_owner_inventory as inventory
    def forbidden(*args,**kwargs):raise AssertionError('unknown policy scanned originals')
    monkeypatch.setattr(inventory.os,'scandir',forbidden)
    with pytest.raises(ValueError,match='calibrated archive policy'):
        inventory.capture_calibrated_owner(tmp_path.resolve(),archive_policy='unrecognized')
