"""One bounded Denver-date outcome projection. The first issue remains immutable."""
from datetime import datetime, timedelta, time
from zoneinfo import ZoneInfo

from .codec import canonical, identity
from .decision_outcomes import later_review
from .state_fields import clock
from .state_confirmation import read_confirmed_state
from .state_outcome_store import read_checkpoint

ZONE = ZoneInfo('America/Denver')
MAX_BYTES = 8192


def yesterday(captured):
    local = clock(captured).astimezone(ZONE)
    return datetime.combine(local.date() - timedelta(days=1), time(9, 0, 15), ZONE)


def choose(reports, target):
    """Select the specified six-hour outcome. Never join two similar roots."""
    refs = [r for r in reports if clock(r['issued_at']) == target and
            (r['owner'], r['horizon_hours']) in {('shared_energy', None), ('shared_thermal', 6)}]
    keys = {r['state_id'] for r in refs}
    if not refs or len(keys) != 1 or len({r['owner'] for r in refs}) != len(refs):
        raise ValueError('no unique earlier root for the requested lead')
    return keys.pop()


def projection(decision, review):
    hold, rival = decision['scenarios']
    t = yesterday(review['as_of'])
    if (review['state_id'] != decision['state_id'] or review['comparison_id'] != rival['comparison_id']
            or clock(hold['origin']) != t or clock(hold['end']) != t + timedelta(hours=6)
            or review['end'] != hold['end'] or review['alternative_outcome'] is not None
            or review['automatic_actuation'] is not False or review['training_allowed'] is not False
            or review['delivered'] is not None or review['response'] is not None
            or hold['values'] != {k: row['forecast'] for k, row in review['hold'].items()}):
        raise ValueError('historical review differs from this comparison')
    value = dict(schema='earthship-household-day-review/v1',
                 origin=hold['origin'], confirmed_at=decision['confirmed_at'], valid_until=hold['valid_until'],
                 start=hold['start'], end=hold['end'], as_of=review['as_of'],
                 comparison_issued=not decision['reconstructed'],
                 state_id=review['state_id'], bundle_id=hold['bundle_id'], scenario_id=hold['scenario_id'],
                 decision_id=identity(decision), review_id=review['review_id'],
                 checkpoint=review['checkpoint'], confirmed_state_id=review['confirmed_state_id'],
                 confirmation=review['confirmation'], covered_ac_seconds=review['covered_ac_seconds'],
                 hold=review['hold'], delivered=None, response=None, alternative_outcome=None,
                 training_allowed=False, automatic_actuation=False)
    value['view_sha256'] = identity(value)
    if len(canonical(value)) > MAX_BYTES:
        raise ValueError('historical view is too large')
    return value


def produce(store, folders, later_state_id, *, guard, read_decision):
    _, state = read_confirmed_state(store, later_state_id, guard=guard)
    history = state['history']
    checkpoint, refs = read_checkpoint(store, history['outcome_watermark'], count=history['outcome_count'],
                                       known_at=state['published_at'], guard=guard)
    key = choose(refs, yesterday(checkpoint['captured_at']))
    decision = read_decision(store, key, guard=guard)
    if decision is None:
        return None
    review = later_review(store, folders, decision=decision, later_state_id=later_state_id, guard=guard)
    return projection(decision, review)
