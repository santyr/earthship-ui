"""Storage headroom does not widen graph/default directory enumeration."""
import os
import pytest
from household import state_storage as storage
from household.weather_originals import archive_inventory


def test_storage_directory_crosses_old_limit_and_recovers_literal_pending(tmp_path):
    root=tmp_path/'weather-blobs';root.mkdir(mode=0o700)
    for i in range(32768):
        (root/(f'{i:064x}'+'.json')).touch(mode=0o600)
    original=root/('f'*64+'.json');original.write_bytes(b'original');original.chmod(0o600)
    before=original.stat()
    pending=root/('.pending-'+'a'*32);pending.write_bytes(b'interrupted');pending.chmod(0o600)
    with pytest.raises(ValueError,match='object-count'):
        storage.entries(root)
    assert len(archive_inventory(tmp_path))==32768+2
    storage.recover_pending_links(root,maximum=1024)
    assert not pending.exists()
    assert (root/('.interrupted-'+'a'*32)).read_bytes()==b'interrupted'
    assert original.read_bytes()==b'original' and original.stat().st_mtime_ns==before.st_mtime_ns
    assert storage.MAX_OBJECTS==16384


def test_explicit_directory_ceiling_and_aggregate_reservation(tmp_path):
    folder=tmp_path/'weather-blobs';folder.mkdir(mode=0o700)
    for i in range(storage.MAX_DIRECTORY_OBJECTS):
        (folder/(f'{i:064x}'+'.json')).touch(mode=0o600)
    assert len(storage.entries(folder,maximum=storage.MAX_DIRECTORY_OBJECTS))==196608
    assert len(archive_inventory(tmp_path))==196608
    with pytest.raises(ValueError,match='object-count'):
        storage.entries(folder,maximum=storage.MAX_DIRECTORY_OBJECTS,reserve=1)
    (folder/('f'*64+'.json')).touch(mode=0o600)
    with pytest.raises(ValueError,match='object-count'):
        archive_inventory(tmp_path)
    with pytest.raises(ValueError,match='object-count'):
        storage.recover_pending_links(folder,maximum=1024)


@pytest.mark.parametrize('kwargs',[{'maximum':True},{'maximum':196609},{'reserve':-1},{'reserve':True},{'maximum':1,'reserve':2}])
def test_invalid_directory_capacity_refuses_before_read(tmp_path,kwargs):
    with pytest.raises(ValueError,match='bounded directory'):
        storage.entries(tmp_path/'missing',**kwargs)


def test_quota_reader_counts_current_bytes_and_reserves_objects(tmp_path, monkeypatch):
    from household import weather_originals as archive
    folder = tmp_path / 'objects'
    folder.mkdir(mode=0o700)
    names = [tmp_path/'forecast-opportunity.json', folder/'original', folder/'.interrupted-last']
    for i,path in enumerate(names, start=1):
        path.write_bytes(b'x' * i)
        path.chmod(0o600)
    monkeypatch.setattr(archive, 'MAX_OBJECTS', 4)
    assert archive.archive_size(tmp_path, reserve=1) == 6
    assert dict(archive_inventory(tmp_path)) == dict(zip(names, [1,2,3]))
    names[1].write_bytes(b'more bytes')
    assert archive.archive_size(tmp_path) == 14
    with pytest.raises(ValueError, match='object-count'):
        archive.archive_size(tmp_path, reserve=2)
    link = folder/'alias'
    link.symlink_to(names[1])
    with pytest.raises(ValueError, match='private state archive object'):
        archive.archive_size(tmp_path)
