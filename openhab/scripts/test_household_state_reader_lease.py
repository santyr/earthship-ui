import fcntl
import os
from pathlib import Path
import subprocess
import sys
import pytest
from household.state_reader_lease import publication_reader


@pytest.fixture
def store(tmp_path):
    tmp_path.chmod(0o700)
    lock=tmp_path/'publication.lock';lock.write_bytes(b'');lock.chmod(0o600)
    return tmp_path


def exclusive(store):
    fd=os.open(store/'publication.lock',os.O_RDONLY)
    try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    finally:os.close(fd)


def test_reader_excludes_writer_and_collector_but_allows_readers(store):
    with publication_reader(store) as verify:
        with publication_reader(store):
            verify()
            with pytest.raises(BlockingIOError):exclusive(store)
    exclusive(store)


def test_exclusive_owner_refuses_reader_without_waiting(store):
    fd=os.open(store/'publication.lock',os.O_RDONLY)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError):
            with publication_reader(store):pytest.fail('owner bypassed')
    finally:os.close(fd)


def test_failed_consumer_releases_lease(store):
    with pytest.raises(RuntimeError,match='insert failed'):
        with publication_reader(store):raise RuntimeError('insert failed')
    exclusive(store)


@pytest.mark.parametrize('mode',['publication_reader','publication_exclusive'])
def test_process_exit_releases_lease(store,mode):
    code=f'from household.state_reader_lease import {mode}; import os,sys\nwith {mode}(sys.argv[1]): os._exit(17)'
    result=subprocess.run([sys.executable,'-B','-c',code,str(store)],timeout=5)
    assert result.returncode==17
    exclusive(store)


@pytest.mark.parametrize('damage',['missing','symlink','hardlink','mode','replacement'])
def test_lock_identity_and_permissions_are_required(store,damage):
    path=store/'publication.lock'
    if damage=='missing':path.unlink()
    elif damage=='symlink':path.rename(store/'other');path.symlink_to(store/'other')
    elif damage=='hardlink':os.link(path,store/'other')
    elif damage=='mode':path.chmod(0o644)
    with pytest.raises((ValueError,OSError)):
        with publication_reader(store):
            assert damage=='replacement'
            path.rename(store/'old');path.write_bytes(b'');path.chmod(0o600)


def test_guard_refusal_during_consumer_releases_lease(store):
    expired=False
    def guard():
        if expired:raise TimeoutError('deadline')
    with pytest.raises(TimeoutError):
        with publication_reader(store,guard=guard):expired=True
    exclusive(store)
