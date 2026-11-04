"""Exclude declared existing archive owners without changing their schedules.

Nonblocking ordered acquisition releases partial acquisitions on contention.
Declaring locks is not proof of complete consumer coverage or deletion authority.
"""
from contextlib import contextmanager, ExitStack
from pathlib import Path
from openhab_runtime_io import SharedScoreLock
from .state_reader_lease import publication_exclusive

_OWNER_AUTHORITY=object()

class OwnerExclusion:
    """Live ownership capability; never a serialized proof or reusable lease."""
    def __init__(self, paths, verifiers, guard, *, authority=None):
        if authority is not _OWNER_AUTHORITY:raise ValueError('owner exclusion must be acquired')
        self._paths=frozenset(paths);self._verifiers=tuple(verifiers)
        self._guard=guard;self._active=True

    def verify(self):
        if not self._active:raise ValueError('archive owner exclusion has ended')
        self._guard()
        for check in self._verifiers:check()

    def __call__(self):self.verify()

    def require(self,path):
        self.verify()
        if Path(path) not in self._paths:raise ValueError('required archive owner lock not held')

    @contextmanager
    def borrow(self,path):
        self.require(path)
        try:yield self
        finally:self.require(path)


def inventory_owner_lock(path, *, exclusion=None, shared_store=None):
    """Use this capture's existing lock or borrow exact live collector ownership."""
    if exclusion is None:return SharedScoreLock(path)
    if type(exclusion) is not OwnerExclusion or shared_store is None:
        raise ValueError('explicit live archive owner exclusion required')
    exclusion.require(Path(shared_store)/'publication.lock')
    return exclusion.borrow(path)


@contextmanager
def archive_owner_exclusion(store, *, owner_locks=(), guard=lambda: None):
    store=Path(store); publication=store/'publication.lock'
    if (not isinstance(owner_locks,(list,tuple)) or len(owner_locks)>16
            or not store.is_absolute() or store.resolve()!=store):
        raise ValueError('bounded explicit original owner locks required')
    paths=[Path(p) for p in owner_locks]
    if (len(set(paths))!=len(paths) or publication in paths
            or any(not p.is_absolute() or p.resolve()!=p for p in paths)):
        raise ValueError('unique literal owner lock paths required')
    with ExitStack() as stack:
        verifiers=[]
        for path in sorted([publication,*paths]):
            guard()
            if path==publication:
                verifiers.append(stack.enter_context(publication_exclusive(store,guard=guard)))
            else:
                verifiers.append(stack.enter_context(SharedScoreLock(path)).verify)
        lease=OwnerExclusion([publication,*paths],verifiers,guard,authority=_OWNER_AUTHORITY)
        lease.verify()
        try:yield lease
        finally:
            try:lease.verify()
            finally:lease._active=False
