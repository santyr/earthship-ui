"""Transaction-local historical verification with cold checks at commit gates.

Only inactive historical dispatch roots are reused. Current stage, family,
manifest/configuration reads, writer pairing and deadline guards remain fresh.
Coordinated installation checks cold before reload and after effective checks;
standalone file installation checks cold before returning its undo journal.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from hashlib import sha256

_frame=ContextVar('native_install_historical_dispatch_validation',default=None)
MAX_HISTORICAL_SCORE_SELECTIONS=70
MAX_ROOTS=3*MAX_HISTORICAL_SCORE_SELECTIONS  # Three family roles.


def _cold(stage,pin):
    import household_cycle_deploy as deploy
    path=stage/'deployment.json'
    before=deploy._bytes(path,private=True,maximum=131072)
    if sha256(before).hexdigest()!=pin:raise ValueError('retained score deployment changed')
    result=deploy.verify_stage(stage,expected_deployment_sha256=pin)
    if deploy._bytes(path,private=True,maximum=131072)!=before:
        raise ValueError('retained score deployment changed during readback')
    return result


def historical_stage_record(stage,pin):
    frame=_frame.get();key=(str(stage),pin)
    if frame is None:return _cold(stage,pin)
    frame['guard']()
    if key in frame['roots']:return {'schema':frame['roots'][key]}
    if len(frame['roots'])>=MAX_ROOTS:raise ValueError('bounded installation dispatch roots required')
    result=_cold(stage,pin);frame['roots'][key]=result['schema']
    return result


def historical_inventory(proof, *, proof_bytes, now, guard, custody=False):
    """Reuse one validated retirement inventory only within the current transaction."""
    from household_native_history import revalidate, snapshot_guard

    frame = _frame.get()
    if frame is None:
        current = revalidate(proof, now=now, guard=guard)
        return current, snapshot_guard(current) if custody else None

    proof_pin = sha256(proof_bytes).digest()
    previous = frame['history']
    guard()
    if previous is None:
        current = revalidate(proof, now=now, guard=guard)
        check = snapshot_guard(current)
        frame['history'] = (proof_pin, now, current, check)
    else:
        pinned_proof, assessed_at, current, check = previous
        if proof_pin != pinned_proof:
            raise ValueError('history proof changed within installation')
        if now.date() != assessed_at.date() or now < assessed_at:
            raise ValueError('history proof clock changed within installation')
        # On the same UTC date the retirement windows only age forward.
        # A fixed earlier inventory is conservative for that interval.
        check()
    guard()
    return current, check


@contextmanager
def installation_dispatch_validation(guard):
    if not callable(guard):raise ValueError('installation verification guard required')
    active=_frame.get()
    if active is not None and active['guard'] is guard:
        # Source preparation and installation share the same reservation and
        # lock. A different guard must start a fresh inventory.
        yield active['final_check']
        return
    frame={'roots':{},'guard':guard,'history':None}
    def final_check():
        for (path,pin),schema in tuple(frame['roots'].items()):
            guard()
            if _cold(Path(path),pin)['schema']!=schema:raise ValueError('historical dispatch schema changed')
        if frame['history'] is not None:frame['history'][3]()
        guard()
    frame['final_check']=final_check
    token=_frame.set(frame)
    try:yield final_check
    finally:
        frame['roots'].clear();frame['history']=None;_frame.reset(token)


@contextmanager
def readback_dispatch_validation(guard):
    """Share immutable history checks within one observation schedule readback."""
    if _frame.get() is not None:
        yield
        return
    with installation_dispatch_validation(guard) as final_check:
        yield
        final_check()
