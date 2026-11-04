from pathlib import Path
import pytest
from openhab_runtime_io import SharedScoreLock
from household.state_archive_exclusion import archive_owner_exclusion
from household.state_reader_lease import publication_reader
from test_household_state_reader_lease import store


@pytest.fixture
def locks(store):
    result=[]
    for name in ('a-score.lock','z-score.lock'):
        path=store/name;path.write_bytes(b'');path.chmod(0o600);result.append(path)
    return result


def test_all_existing_owners_and_publication_excluded_together(store,locks):
    with archive_owner_exclusion(store,owner_locks=list(reversed(locks))) as verify:
        verify()
        for path in locks:
            with pytest.raises(BlockingIOError):
                with SharedScoreLock(path):pytest.fail('owner overlapped collector')
        with pytest.raises(BlockingIOError):
            with publication_reader(store):pytest.fail('reader overlapped collector')
    for path in locks:
        with SharedScoreLock(path):pass
    with publication_reader(store):pass


def test_borrow_checks_exact_owner_and_does_not_release_outer_lock(store,locks):
    from household.state_archive_exclusion import inventory_owner_lock
    with archive_owner_exclusion(store,owner_locks=locks[:1]) as lease:
        with inventory_owner_lock(locks[0],exclusion=lease,shared_store=store) as borrowed:
            borrowed.verify()
        with pytest.raises(BlockingIOError):
            with SharedScoreLock(locks[0]):pytest.fail('borrow unlocked owner')
        with pytest.raises(ValueError,match='not held'):
            with inventory_owner_lock(locks[1],exclusion=lease,shared_store=store):pass
        with pytest.raises(ValueError,match='not held'):
            inventory_owner_lock(locks[0],exclusion=lease,shared_store=store/'other')
    with pytest.raises(ValueError,match='ended'):lease.verify()
    with pytest.raises(ValueError,match='ended'):
        with inventory_owner_lock(locks[0],exclusion=lease,shared_store=store):pass
    with SharedScoreLock(locks[0]):pass


def test_unacquired_or_duck_typed_ownership_cannot_bypass_locks(store,locks):
    from household.state_archive_exclusion import OwnerExclusion,inventory_owner_lock
    with pytest.raises(ValueError,match='acquired'):OwnerExclusion(locks,[],lambda:None)
    class Pretend:
        def require(self,*a):pass
        def borrow(self,*a):return self
    with pytest.raises(ValueError,match='explicit live'):
        inventory_owner_lock(locks[0],exclusion=Pretend(),shared_store=store)


def test_busy_later_owner_releases_all_earlier_acquisitions(store,locks):
    with SharedScoreLock(locks[-1]):
        with pytest.raises(BlockingIOError):
            with archive_owner_exclusion(store,owner_locks=locks):pytest.fail('busy owner ignored')
        with SharedScoreLock(locks[0]):pass
        with publication_reader(store):pass


def test_caller_failure_releases_every_owner(store,locks):
    with pytest.raises(RuntimeError):
        with archive_owner_exclusion(store,owner_locks=locks):raise RuntimeError('planning failed')
    with archive_owner_exclusion(store,owner_locks=locks):pass


@pytest.mark.parametrize('kind',['duplicate','publication','relative','symlink','missing','too_many'])
def test_invalid_owner_inventory_refuses(store,locks,kind):
    if kind=='duplicate':paths=[locks[0],locks[0]]
    elif kind=='publication':paths=[store/'publication.lock']
    elif kind=='relative':paths=['relative.lock']
    elif kind=='missing':paths=[store/'missing.lock']
    elif kind=='too_many':paths=[store/str(i) for i in range(17)]
    else:
        alias=store/'alias';alias.symlink_to(locks[0]);paths=[alias]
    with pytest.raises((ValueError,OSError)):
        with archive_owner_exclusion(store,owner_locks=paths):pytest.fail('invalid owner accepted')
    with publication_reader(store):pass
