"""Matched diagnostic against the receiver cohort, outside the numeric label queue."""
from datetime import timedelta
from itertools import islice
from weather_learning.contracts import canonical, identity, instant
from weather_learning.station_wind_projection import replay
from weather_learning.probabilistic import ForecastInput
from weather_learning.production_scoring import _local_score
from weather_learning.probabilistic_evaluation import _raw_score
from .shared_weather_emissions import read_shared_weather_emission
from .weather_score_targets import POLICY_ID

MAX_TARGETS = 48


def registered_wind(db, target):
    """Query the existing index. Refuse overflow rather than sampling it."""
    rows = db.execute("""
        SELECT id,emission,row FROM shared_weather_targets INDEXED BY shared_weather_target_time
        WHERE target=? AND kind='wind' ORDER BY id LIMIT ?
        """, (target, MAX_TARGETS+1)).fetchall()
    if len(rows) > MAX_TARGETS:
        raise ValueError('wind target inventory exceeds budget')
    return rows


def _resolve(store, ref, observation):
    key, pin, row_id = ref
    receipt, _, original = read_shared_weather_emission(store, pin)
    if (receipt['schema'] != 'earthship-confirmed-shared-weather-emission/v2'
            or key != identity(dict(issue=receipt['production_issue_id'], row=row_id, policy=POLICY_ID))
            or row_id not in {r['row_sha256'] for r in receipt['score_rows'] if r['kind']=='wind'}
            or instant(receipt['confirmed_at']) > instant(observation['target_start'])):
        raise ValueError('predeclared wind prediction required')
    row, = [r for r in original['production']['rows'] if identity(r)==row_id]
    args = dict(row['forecast'])
    source = args.pop('input_sha256')
    frame = ForecastInput(**args)
    if (frame.input_sha256 != source or frame.kind != 'wind'
            or frame.target_start != observation['target_start']
            or frame.target_end != observation['target_end']
            or instant(frame.actual_source_available_at) > instant(receipt['confirmed_at'])):
        raise ValueError('receiver forecast source or target differs')
    p = row['prediction']
    if (p is None or p['source_input_sha256'] != source
            or p['source_forecast_sha256'] != frame.forecast_sha256
            or (p['target_start'],p['target_end']) != (frame.target_start,frame.target_end)):
        raise ValueError('original wind prediction differs')
    value = observation['mean_m_s']
    return dict(target_id=key, emission_id=pin, row_sha256=row_id,
                bundle_sha256=p['bundle_sha256'], model_sha256=p['model_sha256'],
                input_sha256=source, forecast_sha256=frame.forecast_sha256,
                origin=frame.origin, confirmed_at=receipt['confirmed_at'],
                raw_absolute_error=_raw_score(frame,value)['absolute_error'],
                local_absolute_error=_local_score(p,value)['absolute_error'])


def evaluate(store, references, projection, *, assessed_at, guard):
    """Reuse a single acquired hour for all matching predeclared predictions."""
    guard()
    obs = replay(projection)
    end = instant(obs['target_end'])
    if (instant(assessed_at) < max(end + timedelta(minutes=2), instant(obs['acquired_at']))
            or obs['measurement_health_qualified'] is not False):
        raise ValueError('receiver outcome not mature at assessment')
    refs = list(islice(references, MAX_TARGETS+1))
    if not 0 < len(refs) <= MAX_TARGETS or len({r[0] for r in refs}) != len(refs):
        raise ValueError('bounded distinct wind targets required')
    scores = []
    if obs['withheld_reason'] is None:
        for ref in sorted(refs):
            guard()
            scores.append(_resolve(store, ref, obs))
    guard()
    result = dict(schema='earthship-receiver-wind-diagnostic/v1', assessed_at=assessed_at,
                  observation=obs, registered=len(refs), scores=scores,
                  measurement_cohort_compatible=False, training_eligible=False,
                  probability_claim=False, automatic_actuation=False)
    if len(canonical(result)) > 128*1024:
        raise ValueError('receiver diagnostic exceeds budget')
    return dict(result, diagnostic_sha256=identity(result))
