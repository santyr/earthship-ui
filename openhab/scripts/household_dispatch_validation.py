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


@contextmanager
def installation_dispatch_validation(guard):
    if not callable(guard):raise ValueError('installation verification guard required')
    frame={'roots':{},'guard':guard};token=_frame.set(frame)
    def final_check():
        for (path,pin),schema in tuple(frame['roots'].items()):
            guard()
            if _cold(Path(path),pin)['schema']!=schema:raise ValueError('historical dispatch schema changed')
        guard()
    try:yield final_check
    finally:
        frame['roots'].clear();_frame.reset(token)


@contextmanager
def readback_dispatch_validation(guard):
    """Share immutable history checks within one observation schedule readback."""
    if _frame.get() is not None:
        yield
        return
    with installation_dispatch_validation(guard) as final_check:
        yield
        final_check()
