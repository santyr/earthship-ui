"""Calibrated archive recovery preserves originals and legacy admission bounds."""
from pathlib import Path
from types import SimpleNamespace
import os, stat
import pytest

LEGACY='legacy-v1'
RECOVERY='expanded-4g-20k-20261107-v1'
NAMESPACE='expanded-8g-32k-forecast20k-20261114-v1'


def namespace(tmp_path, monkeypatch, count, used=0, *, disk_free=10*1024**3,
              mode=stat.S_IFREG|0o600, links=1):
    import component_household_capacity as module
    root=tmp_path.resolve();before={p.name for p in root.iterdir()};owner=os.getuid()
    class Entries:
        def __enter__(self):
            for i in range(count):
                yield SimpleNamespace(name='original-'+str(i),path=str(root/('original-'+str(i))),
                    stat=lambda follow_symlinks=False,i=i:SimpleNamespace(st_uid=owner,st_mode=mode,
                        st_nlink=links,st_size=used if i==0 else 0))
        def __exit__(self,*args):pass
    monkeypatch.setattr(module.os,'scandir',lambda path:Entries())
    monkeypatch.setattr(module.shutil,'disk_usage',lambda path:SimpleNamespace(free=disk_free))
    return module,root,before


def test_default_policy_preserves_existing_four_entry_reservation(tmp_path,monkeypatch):
    monkeypatch.delenv('EARTHSHIP_CALIBRATED_ARCHIVE_POLICY',raising=False)
    module,root,_=namespace(tmp_path,monkeypatch,9997)
    with pytest.raises(ValueError,match='original household capacity exhausted'):
        module.capacity(root,0,guard=lambda:None)


def test_explicit_recovery_admits_the_observed_size_without_removing_originals(tmp_path,monkeypatch):
    module,root,before=namespace(tmp_path,monkeypatch,9997,1950728738)
    guarded=[]
    module.capacity(root,1024**2,guard=lambda:guarded.append(True),policy=RECOVERY)
    # The fake metadata namespace permits only stat-based inspection, not writes.
    assert guarded and {p.name for p in root.iterdir()}==before


@pytest.mark.parametrize('policy,count,used,additional,accept',[
    (LEGACY,9996,0,0,True),(LEGACY,9997,0,0,False),
    (RECOVERY,19996,0,0,True),(RECOVERY,19997,0,0,False),
    (NAMESPACE,32764,0,0,True),(NAMESPACE,32765,0,0,False),
    (LEGACY,1,2*1024**3-1,1,True),(LEGACY,1,2*1024**3,1,False),
    (RECOVERY,1,4*1024**3-1,1,True),(RECOVERY,1,4*1024**3,1,False),
    (NAMESPACE,1,8*1024**3-1,1,True),(NAMESPACE,1,8*1024**3,1,False),
])
def test_selected_byte_and_entry_boundaries_remain_finite(tmp_path,monkeypatch,policy,count,used,additional,accept):
    module,root,_=namespace(tmp_path,monkeypatch,count,used)
    if accept:module.capacity(root,additional,guard=lambda:None,policy=policy)
    else:
        with pytest.raises(ValueError,match='original household capacity exhausted'):
            module.capacity(root,additional,guard=lambda:None,policy=policy)


def test_policy_is_explicit_and_unknown_selection_fails_before_reading(tmp_path,monkeypatch):
    import component_household_capacity as module
    def forbidden(*a,**kw):raise AssertionError('invalid policy inspected archive')
    monkeypatch.setattr(module.os,'scandir',forbidden)
    for value in ['unknown','',True,32768]:
        with pytest.raises(ValueError,match='calibrated archive policy'):
            module.capacity(tmp_path,0,guard=lambda:None,policy=value)
    monkeypatch.setenv('EARTHSHIP_CALIBRATED_ARCHIVE_POLICY','unknown')
    with pytest.raises(ValueError,match='calibrated archive policy'):
        module.capacity(tmp_path,0,guard=lambda:None)


def test_selected_environment_is_shared_by_existing_capacity_callers(tmp_path,monkeypatch):
    module,root,_=namespace(tmp_path,monkeypatch,9997)
    monkeypatch.setenv('EARTHSHIP_CALIBRATED_ARCHIVE_POLICY',RECOVERY)
    module.capacity(root,0,guard=lambda:None)
    # Explicit legacy replay/qualification is not replaced by current selection.
    with pytest.raises(ValueError,match='original household capacity exhausted'):
        module.capacity(root,0,guard=lambda:None,policy=LEGACY)


@pytest.mark.parametrize('damage',['public','hardlink','other_owner','disk','deadline'])
def test_recovery_keeps_original_filesystem_and_deadline_guards(tmp_path,monkeypatch,damage):
    mode=stat.S_IFREG|(0o644 if damage=='public' else 0o600)
    module,root,_=namespace(tmp_path,monkeypatch,1,mode=mode,links=2 if damage=='hardlink' else 1,
        disk_free=31*1024**2 if damage=='disk' else 10*1024**3)
    if damage=='other_owner':monkeypatch.setattr(module.os,'getuid',lambda:-1)
    def guard():
        if damage=='deadline':raise TimeoutError('original deadline')
    with pytest.raises((ValueError,TimeoutError)):
        module.capacity(root,0,guard=guard,policy=RECOVERY)


def test_existing_worker_uses_the_shared_capacity_owner():
    import component_household_capacity as module
    import component_household_worker as worker
    assert worker.capacity is module.capacity
