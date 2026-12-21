import os
import pytest
from household import state_storage as storage


def test_recovery_counts_all_entries_before_mutating_pending(tmp_path):
    pending=tmp_path/('.pending-'+'a'*32)
    pending.write_bytes(b'original')
    pending.chmod(0o600)
    for name in ('ordinary','.pending-bad','excess'):
        (tmp_path/name).touch()
    with pytest.raises(ValueError,match='object-count'):
        storage.recover_pending_links(tmp_path,maximum=8,maximum_entries=3)
    assert pending.read_bytes()==b'original'
    (tmp_path/'excess').unlink()
    storage.recover_pending_links(tmp_path,maximum=8,maximum_entries=3)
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


def test_only_interrupted_hard_link_can_use_the_last_extra_entry(tmp_path):
    immutable=tmp_path/('e'*64+'.json')
    immutable.write_bytes(b'original')
    immutable.chmod(0o600)
    pending=tmp_path/('.pending-'+'f'*32)
    os.link(immutable,pending)
    storage.recover_pending_links(tmp_path,maximum=8,maximum_entries=1)
    assert not pending.exists() and immutable.read_bytes()==b'original'
    pending.touch(mode=0o600)
    with pytest.raises(ValueError,match='object-count'):
        storage.recover_pending_links(tmp_path,maximum=8,maximum_entries=1)
    assert pending.exists() and immutable.read_bytes()==b'original'


def test_ordinary_recovery_streams_large_inventories(tmp_path,monkeypatch):
    import tracemalloc
    def scan(root,limit):
        for i in range(196609):
            yield f'{i:064x}.json'
    monkeypatch.setattr(storage,'_scan_names',scan)
    tracing=tracemalloc.is_tracing()
    if not tracing:tracemalloc.start()
    try:
        before=tracemalloc.get_traced_memory()[0]
        tracemalloc.reset_peak()
        storage.recover_pending_links(tmp_path,maximum=8)
        assert tracemalloc.get_traced_memory()[1]-before<2*1024**2
    finally:
        if not tracing:tracemalloc.stop()
