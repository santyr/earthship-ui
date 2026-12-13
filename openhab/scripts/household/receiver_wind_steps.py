"""Two bounded phases for the existing weather monitor under its owner lock."""
from datetime import timedelta
from weather_learning.contracts import canonical, identity, instant
from weather_learning.shadow import _read
from weather_learning.station_wind import POLICY_ID
from weather_learning.station_wind_projection import MAX_BYTES, PAGES, read_hour, replay
from .receiver_wind_evaluation import evaluate, registered_wind


def _read_if_present(path, size):
    try:
        return _read(path, size)
    except FileNotFoundError:
        return None


def step(state, store, db, *, start, now, budget, guard, clock, admit, opener=None):
    """One capture OR one assessment. Never reuse a change-only label identity.

    Caller supplies the existing HTTP budget, owner admission and deadline.
    A changed registered target set gets a distinct immutable assessment.
    """
    if not callable(admit):
        raise ValueError('explicit archive admission required')
    guard()
    end = start + timedelta(hours=1)
    if (start != start.replace(minute=0,second=0,microsecond=0)
            or start.utcoffset()!=timedelta(0) or now < end+timedelta(minutes=2)):
        raise ValueError('mature receiver hour required')
    refs = registered_wind(db, end.isoformat())
    if not refs:
        return dict(status='no_registered_targets')
    key = identity(dict(policy=POLICY_ID, start=start.isoformat()))
    folder = state.root/'weather-outcomes'
    path = folder/(key+'.receiver.json')
    projection = _read_if_present(path, MAX_BYTES)
    if projection is None:
        if now > end+timedelta(days=7):
            return dict(status='outside_acquisition_window')
        if budget.max_requests-budget.requests < PAGES or budget.remaining()<9:
            return dict(status='deferred')
        initial = budget.requests
        projection, obs = read_hour(start, budget=budget, clock=clock, opener=opener)
        guard()
        if (instant(projection['acquired_from']) < now
                or instant(projection['acquired_until']) > clock()):
            raise ValueError('acquisition clock outside monitor run')
        if not obs['source_rows']:
            return dict(status='empty_history', requests=budget.requests-initial)
        state._write(path, projection, immutable=True, admit=admit)
        return dict(status='captured', projection=projection['projection_sha256'],
                    requests=budget.requests-initial, withheld=obs['withheld_reason'])
    if (projection['start'] != start.isoformat()
            or instant(projection['acquired_until']) > now):
        raise ValueError('retained receiver hour differs')
    observation = replay(projection)
    population = identity(dict(projection=projection['projection_sha256'], targets=refs))
    output = folder/(population+'.receiver-score.json')
    current = _read_if_present(output, 128*1024)
    if current is not None:
        report = current['assessment']
        expected_ids = sorted(ref[0] for ref in refs) if observation['withheld_reason'] is None else []
        if (current['population'] != population
                or current['digest'] != identity({k:v for k,v in current.items() if k!='digest'})
                or report['diagnostic_sha256'] != identity({k:v for k,v in report.items() if k!='diagnostic_sha256'})
                or report['observation'] != observation
                or report['schema'] != 'earthship-receiver-wind-diagnostic/v1'
                or any(report[k] is not False for k in ('training_eligible','automatic_actuation',
                                                         'probability_claim','measurement_cohort_compatible'))
                or report['registered'] != len(refs)
                or [s['target_id'] for s in report['scores']] != expected_ids
                or not max(end+timedelta(minutes=2), instant(observation['acquired_at'])) <=
                       instant(report['assessed_at']) <= now):
            raise ValueError('retained assessment differs')
        return dict(status='already_assessed', digest=current['digest'])
    diagnostic = evaluate(store,refs,projection,assessed_at=now.isoformat(),guard=guard)
    body = dict(population=population,assessment=diagnostic)
    body['digest'] = identity(body)
    if len(canonical(body))>128*1024:
        raise ValueError('receiver result exceeds budget')
    guard()
    state._write(output,body,immutable=True,admit=admit)
    return dict(status='assessed',digest=body['digest'], scored=len(diagnostic['scores']))
