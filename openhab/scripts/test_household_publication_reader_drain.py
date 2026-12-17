"""A short optional reader cannot randomly discard a publication opportunity."""
import fcntl
import os
from pathlib import Path
import threading
import gc
import weakref
import pytest
from household import state_publication as publication
from household import state_storage as storage
from contextlib import contextmanager


@contextmanager
def _owner(store,operation):
    # This retained publisher predates the newer reader helper. Exercise its
    # exact existing kernel lock with local test fixtures, without adding a
    # production dependency or weakening any publication checks.
    fd=os.open(Path(store)/'publication.lock',os.O_RDONLY|os.O_NOFOLLOW)
    try:
        fcntl.flock(fd,operation|fcntl.LOCK_NB)
        yield
    finally:os.close(fd)


def publication_reader(store):return _owner(store,fcntl.LOCK_SH)
def publication_exclusive(store):return _owner(store,fcntl.LOCK_EX)
from test_household_state_contracts import snapshot,NOW


def state(previous=None):
    return publication.assemble_household_state(snapshot=snapshot([]).to_dict(),
        forecast=None,advisories=None,history={'event_count':0},applicability={},
        previous_state=previous,now=NOW)


def test_real_reader_drains_before_one_atomic_publication(tmp_path,monkeypatch):
    first=state();publication.publish_household_state(first,store=tmp_path,
        expected_current_id=None,guard=lambda:None)
    ready=threading.Event();release=threading.Event();closed=threading.Event()
    failures=[];pauses=[]
    def reader():
        try:
            with publication_reader(tmp_path):
                ready.set()
                if not release.wait(5):raise TimeoutError('test reader not released')
        except BaseException as error:failures.append(error)
        finally:closed.set()
    thread=threading.Thread(target=reader);thread.start()
    def drain(seconds):
        pauses.append(seconds)
        # This is reached only after the real kernel refuses the writer's EX.
        assert publication.read_current(tmp_path)==first
        release.set();assert closed.wait(2)
    monkeypatch.setattr(storage,'sleep',drain)
    try:
        assert ready.wait(2)
        second=state(first)
        publication.publish_household_state(second,store=tmp_path,
            expected_current_id=first['state_id'],guard=lambda:None)
        assert pauses and all(0<value<=0.01 for value in pauses)
        assert publication.read_current(tmp_path)==second
        assert second['generation_sequence']==first['generation_sequence']+1
        assert len(list((tmp_path/'objects').glob('*.json')))==2
    finally:release.set();thread.join(5)
    assert not thread.is_alive() and not failures


@pytest.mark.parametrize('owner',[publication_reader,publication_exclusive])
def test_busy_owner_keeps_original_pointer_and_refuses_at_bounded_deadline(tmp_path,monkeypatch,owner):
    first=state();publication.publish_household_state(first,store=tmp_path,
        expected_current_id=None,guard=lambda:None)
    original=(tmp_path/'current.json').read_bytes();elapsed=[0.0];pauses=[]
    monkeypatch.setattr(storage,'monotonic',lambda:elapsed[0])
    def pause(seconds):elapsed[0]+=seconds;pauses.append(seconds)
    monkeypatch.setattr(storage,'sleep',pause)
    with owner(tmp_path):
        with pytest.raises(BlockingIOError):
            publication.publish_household_state(state(first),store=tmp_path,
                expected_current_id=first['state_id'],guard=lambda:None)
    assert elapsed[0]==publication.MAX_READER_DRAIN_SECONDS
    assert pauses and (tmp_path/'current.json').read_bytes()==original
    assert len(list((tmp_path/'objects').glob('*.json')))==1
    with publication_exclusive(tmp_path):pass


def test_original_job_guard_can_refuse_before_reader_drain_budget(tmp_path,monkeypatch):
    first=state();publication.publish_household_state(first,store=tmp_path,
        expected_current_id=None,guard=lambda:None)
    calls=[]
    def guard():
        calls.append(True)
        if len(calls)==2:raise TimeoutError('original job deadline')
    monkeypatch.setattr(storage,'sleep',lambda _:pytest.fail('deadline ignored'))
    with publication_reader(tmp_path):
        with pytest.raises(TimeoutError,match='original job deadline'):
            publication.publish_household_state(state(first),store=tmp_path,
                expected_current_id=first['state_id'],guard=guard)
    assert publication.read_current(tmp_path)==first
    with publication_exclusive(tmp_path):pass


def test_other_lock_errors_are_not_retried(tmp_path,monkeypatch):
    path=tmp_path/'lock';path.write_bytes(b'');fd=os.open(path,os.O_RDONLY)
    def refused(*args):raise PermissionError('lock denied')
    monkeypatch.setattr(storage.fcntl,'flock',refused)
    monkeypatch.setattr(storage,'sleep',lambda _:pytest.fail('noncontention retried'))
    try:
        with pytest.raises(PermissionError,match='lock denied'):
            publication._acquire_publication_lock(fd,guard=lambda:None)
    finally:os.close(fd)


def test_successful_drain_releases_input_guard_without_cyclic_collection(tmp_path,monkeypatch):
    class InputGuard:
        def __call__(self):pass

    path=tmp_path/'lock';path.write_bytes(b'')
    held=[os.open(path,os.O_RDONLY)];writer=os.open(path,os.O_RDWR)
    fcntl.flock(held[0],fcntl.LOCK_SH|fcntl.LOCK_NB)
    def release_reader(seconds):
        assert 0<seconds<=0.01
        os.close(held.pop())
    monkeypatch.setattr(storage,'sleep',release_reader)
    enabled=gc.isenabled();gc.disable()
    try:
        guard=InputGuard();reference=weakref.ref(guard)
        storage.acquire_publication_lock(writer,guard=guard)
        assert not held,'real reader contention must have drained'
        del guard
        assert reference() is None,'successful lock must release frozen-input ownership immediately'
    finally:
        os.close(writer)
        for fd in held:os.close(fd)
        if enabled:gc.enable()
