"""Storage headroom does not widen graph/default directory enumeration."""
import os
import pytest
from household import state_storage as storage
from household.weather_originals import archive_inventory


def test_storage_directory_crosses_old_limit_and_recovers_literal_pending(tmp_path):
    root=tmp_path/'weather-blobs';root.mkdir(mode=0o700)
    for i in range(storage.MAX_OBJECTS):
        (root/(f'{i:064x}'+'.json')).touch(mode=0o600)
    original=root/('f'*64+'.json');original.write_bytes(b'original');original.chmod(0o600)
    before=original.stat()
    pending=root/('.pending-'+'a'*32);pending.write_bytes(b'interrupted');pending.chmod(0o600)
    with pytest.raises(ValueError,match='object-count'):
        storage.entries(root)
    assert len(archive_inventory(tmp_path))==storage.MAX_OBJECTS+2
    storage.recover_pending_links(root,maximum=1024)
    assert not pending.exists()
    assert (root/('.interrupted-'+'a'*32)).read_bytes()==b'interrupted'
    assert original.read_bytes()==b'original' and original.stat().st_mtime_ns==before.st_mtime_ns
    assert storage.MAX_OBJECTS==16384


def test_explicit_directory_ceiling_and_aggregate_reservation(tmp_path):
    folder=tmp_path/'weather-blobs';folder.mkdir(mode=0o700)
    for i in range(storage.MAX_DIRECTORY_OBJECTS):
        (folder/(f'{i:064x}'+'.json')).touch(mode=0o600)
    assert len(storage.entries(folder,maximum=storage.MAX_DIRECTORY_OBJECTS))==32768
    assert len(archive_inventory(tmp_path))==32768
    with pytest.raises(ValueError,match='object-count'):
        storage.entries(folder,maximum=storage.MAX_DIRECTORY_OBJECTS,reserve=1)
    (folder/('f'*64+'.json')).touch(mode=0o600)
    with pytest.raises(ValueError,match='object-count'):
        archive_inventory(tmp_path)
    with pytest.raises(ValueError,match='object-count'):
        storage.recover_pending_links(folder,maximum=1024)


@pytest.mark.parametrize('kwargs',[{'maximum':True},{'maximum':32769},{'reserve':-1},{'reserve':True},{'maximum':1,'reserve':2}])
def test_invalid_directory_capacity_refuses_before_read(tmp_path,kwargs):
    with pytest.raises(ValueError,match='bounded directory'):
        storage.entries(tmp_path/'missing',**kwargs)
