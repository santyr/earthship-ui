"""Exclude declared existing archive owners without changing their schedules.

Nonblocking ordered acquisition releases partial acquisitions on contention.
Declaring locks is not proof of complete consumer coverage or deletion authority.
"""
from contextlib import contextmanager, ExitStack
from pathlib import Path
from openhab_runtime_io import SharedScoreLock
from .state_reader_lease import publication_exclusive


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
        def verify():
            guard()
            for check in verifiers:check()
        verify()
        try:yield verify
        finally:verify()
