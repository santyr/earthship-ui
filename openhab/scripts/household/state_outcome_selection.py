"""Bounded outcome selection for the existing observation publisher."""
from datetime import timedelta
from pathlib import Path
from time import monotonic

from . import shared_energy_schedule as energy, shared_thermal_schedule as thermal
from .codec import canonical, loads
from .state_fields import clock
from .state_outcome_checkpoint import STATUS
from .state_outcome_store import OutcomeUpdate, read_checkpoint, read_owner_reference
from .state_storage import read_private_file

WINDOW = timedelta(days=7)
# Drain the backlog incrementally. The protected observation opportunity
# still owns the outer deadline and has priority over score history.
NEW_REPORTS = 12
SELECTION_SECONDS = 5


def select(store, previous, *, energy_owner, thermal_config, clock_now, guard):
    deadline = monotonic() + SELECTION_SECONDS

    def check_deadline():
        if monotonic() >= deadline:
            raise TimeoutError('outcome selection exceeded its publisher allowance')

    def check():
        guard()
        check_deadline()

    check()
    now = clock_now()
    floor = now - WINDOW
    prior = []
    if previous is not None and STATUS in previous['component_status']:
        history = previous['history']
        checkpoint, prior = read_checkpoint(store, history['outcome_watermark'], count=history['outcome_count'],
                                            known_at=previous['published_at'], guard=check)
        if clock(checkpoint['captured_at']) >= now:
            return None
    config = Path(thermal_config)
    config_original = read_private_file(config, 8192)
    settings = loads(config_original[0])
    if settings.get('schema') != 'earthship-weathernext-thermal-live-config/v2':
        raise ValueError('selected native thermal outcome owner required')

    reports = {(row['owner'], row['origin_id'], row['horizon_hours']): row
               for row in prior if clock(row['issued_at']) >= floor}
    candidates = []
    captures = []
    for owner, module, folder, index_name in (
        ('shared_energy', energy, Path(energy_owner) / 'outcomes', 'shared-index.json'),
        ('shared_thermal', thermal, Path(settings['evidence_directory']) / 'shared-thermal-outcomes', 'index.json'),
    ):
        check()
        path = folder / index_name
        original = read_private_file(path, module.INDEX_MAX)
        index = module._index(path, Path(store), now)
        if canonical(index) != original[0]:
            raise ValueError('original outcome index changed during selection')
        captures.append((path, module.INDEX_MAX, original))
        for row in index['origins'].values():
            check_deadline()
            issued = clock(row['issued_at'])
            if issued < floor:
                continue
            pins = ([(None, row['score_file_sha256'])] if owner == 'shared_energy'
                    else [(int(h), job['score_file_sha256']) for h, job in row['horizons'].items()])
            for horizon, pin in pins:
                key = owner, row['origin_id'], horizon
                if pin is not None and (key not in reports or reports[key]['score_file_sha256'] != pin):
                    candidates.append((issued, owner, row['origin_id'], horizon or 0, folder, row))

    candidates.sort(key=lambda entry: entry[:4], reverse=True)
    for _, owner, origin_id, horizon, folder, row in candidates[:NEW_REPORTS]:
        check()
        horizon = horizon or None
        report = read_owner_reference(store, folder, owner, row, horizon_hours=horizon, guard=check)
        reports[owner, origin_id, horizon] = report
    for path, maximum, original in captures:
        check()
        if read_private_file(path, maximum) != original:
            raise ValueError('original outcome index changed during selection')
    if read_private_file(config, 8192) != config_original:
        raise ValueError('selected native thermal outcome owner changed')
    if not reports or not candidates and len(reports) == len(prior):
        return None
    return OutcomeUpdate(list(reports.values()), captured_at=now.isoformat(),
                         energy_owner=energy_owner, thermal_config=config)


OFFER_SCHEMA = 'earthship-household-outcome-offer/v1'
MAX_OFFER_BYTES = 1024 * 1024
OFFER_VERIFICATION_SECONDS = 2


def retain_offer(path, *, store, previous, energy_owner, thermal_config, clock_now, guard):
    """Prepare an offer after forecast delivery, under the existing writer."""
    from household_native_training import save
    from .codec import identity

    update = select(store, previous, energy_owner=energy_owner, thermal_config=thermal_config,
                    clock_now=clock_now, guard=guard)
    if update is None:
        return False
    body = dict(schema=OFFER_SCHEMA, shared_store=str(store), captured_at=update.captured_at,
                base_watermark=previous['history'].get('outcome_watermark'),
                reports=update.report_references())
    envelope = {**body, 'offer_id': identity(body)}
    if len(canonical(envelope)) > MAX_OFFER_BYTES:
        raise ValueError('outcome offer exceeds the bounded private handoff')
    guard()
    save(path, envelope)
    return True


def read_offer(path, *, store, previous, now, energy_owner, thermal_config):
    """Follow an exact predecessor selection without opening scorer indexes."""
    from .codec import identity

    try:
        raw = read_private_file(path, MAX_OFFER_BYTES)[0]
    except FileNotFoundError:
        return None
    envelope = loads(raw)
    fields = {'schema', 'shared_store', 'captured_at', 'base_watermark', 'reports', 'offer_id'}
    if (not isinstance(envelope, dict) or envelope.keys() != fields
            or envelope['schema'] != OFFER_SCHEMA or envelope['shared_store'] != str(store)
            or envelope['offer_id'] != identity({k: v for k, v in envelope.items() if k != 'offer_id'})):
        raise ValueError('bound original outcome offer required')
    base = None if previous is None else previous['history'].get('outcome_watermark')
    captured = clock(envelope['captured_at'])
    if envelope['base_watermark'] != base or not clock(now) - WINDOW <= captured <= clock(now):
        return None
    return OutcomeUpdate(envelope['reports'], captured_at=envelope['captured_at'],
                         energy_owner=energy_owner, thermal_config=thermal_config,
                         verification_seconds=OFFER_VERIFICATION_SECONDS)
