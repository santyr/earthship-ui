"""Optional read-only presentation after common delivery and acknowledgement.

One atomic file in the existing energy owner. No new job, issue, source
acquisition, report index, promotion or score writer. Never reconstruct a
non-issued comparison for automatic publication.
"""
from pathlib import Path
from time import monotonic

from .codec import canonical, identity, loads
from .decision_day import MAX_BYTES, produce, yesterday
from .decision_originals import read_confirmed_comparison
from .state_fields import clock
from .state_storage import read_private_file

NAME = 'last-shared-day-review.json'
SCHEMA = 'earthship-household-day-review/v1'


def _decision(store,key,*,guard):
    d = read_confirmed_comparison(store,key,guard=guard)
    return None if d is None else dict(d,reconstructed=False)


def _existing(path):
    try:
        stamp = read_private_file(path,MAX_BYTES)
    except FileNotFoundError:
        return None,None
    v = loads(stamp[0])
    if (v['schema'] != SCHEMA or v['comparison_issued'] is not True or canonical(v) != stamp[0]
            or v['automatic_actuation'] is not False or v['training_allowed'] is not False
            or identity({k:r for k,r in v.items() if k!='view_sha256'}) != v['view_sha256']):
        raise ValueError('existing review has a different owner')
    return stamp,v


def publish(*, owner, config, store, current, now, guard, reserve):
    from household_native_training import save
    guard()
    path = Path(owner)/NAME
    prior, old = _existing(path)
    expected = yesterday(now)
    if old:
        when = clock(old['origin'])
        if when > expected:
            raise ValueError('refuse clock reversal')
        if when == expected:
            return 'already_retained'
    settings = read_private_file(Path(config),8192)
    cfg = loads(settings[0])
    if cfg['schema']!='earthship-weathernext-thermal-live-config/v2':
        raise ValueError('selected native thermal outcome owner required')
    folders = dict(shared_energy=Path(owner)/'outcomes',
                   shared_thermal=Path(cfg['evidence_directory'])/'shared-thermal-outcomes')
    view = produce(store,folders,current,guard=guard,read_decision=_decision)
    if view is None:
        return 'no_issued_comparison'
    if (clock(view['origin'])!=expected or view['confirmed_state_id']!=current or
            not clock(view['end']) <= clock(view['as_of']) <= clock(now) or not view['comparison_issued']):
        return 'awaiting_checkpoint'
    raw = canonical(view)
    if len(raw) > MAX_BYTES:
        raise ValueError('oversized review')
    guard()
    reserve(2*MAX_BYTES+16384,guard=guard)
    if settings != read_private_file(Path(config),8192) or _existing(path)[0]!=prior:
        raise ValueError('review original changed')
    guard()
    save(path,view)
    if read_private_file(path,MAX_BYTES)[0]!=raw:
        raise ValueError('review publication not confirmed')
    return 'retained'


def after_delivery(outcome, sources, *, store, started, clock_now, guard, reserve):
    """Use only slack in the ordinary opportunity, after all critical work."""
    if (not sources or outcome.get('capture_dispatch',{}).get('status')!='acknowledged' or
            outcome.get('outcome_offer',{}).get('status') not in ('prepared','unchanged')):
        return None
    state_id = outcome.get('state_id')
    delivery = outcome['shared_state'].get('openhab_projection',{})
    if (not state_id or delivery.get('state_id')!=state_id or delivery.get('status')!='confirmed'
            or delivery.get('readback_verified') is not True):
        return None
    # Never spend the tail of the operational delivery/cleanup allowance.
    began = monotonic()
    if began-started > 70:
        return 'no_slack'
    def check():
        if monotonic() >= began+4:
            raise TimeoutError('optional retrospective review deferred')
        guard()
    owner,config = sources
    return publish(owner=owner,config=config,store=store,current=state_id,
                   now=clock_now().isoformat(),guard=check,reserve=reserve)
