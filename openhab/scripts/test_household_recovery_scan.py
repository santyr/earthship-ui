import os
import pytest
from household import state_storage as storage


def test_recovery_counts_all_entries_before_mutating_pending(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'MAX_DIRECTORY_OBJECTS',3)
    pending=tmp_path/('.pending-'+'a'*32)
    pending.write_bytes(b'original')
    pending.chmod(0o600)
    for name in ('ordinary','.pending-bad','excess'):
        (tmp_path/name).touch()
    with pytest.raises(ValueError,match='object-count'):
        storage.recover_pending_links(tmp_path,maximum=8)
    assert pending.read_bytes()==b'original'
    (tmp_path/'excess').unlink()
    storage.recover_pending_links(tmp_path,maximum=8)
    assert (tmp_path/('.interrupted-'+'a'*32)).read_bytes()==b'original'
    assert (tmp_path/'.pending-bad').exists()


def test_recovery_requires_the_linked_peer_to_have_an_immutable_name(tmp_path):
    ordinary=tmp_path/'ordinary'
    ordinary.touch(mode=0o600)
    pending=tmp_path/('.pending-'+'a'*32)
    os.link(ordinary,pending)
    with pytest.raises(ValueError,match='unique immutable peer'):
        storage.recover_pending_links(tmp_path,maximum=8)
    assert ordinary.samefile(pending)
