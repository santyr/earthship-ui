"""Delivery, observation and alternative outcomes are different facts."""
from datetime import timedelta
import pytest

from household.decision_originals import review_endpoint
from household.decision_outcomes import endpoint_samples
from household.state_fields import clock
from test_decision_comparison import compare


def evidence(coverage=3600):
    hold, child = compare()
    review = dict(state_id='a'*64, confirmed_at=hold['available_at'], scenarios=[hold, child],
                  automatic_actuation=False)
    at = (clock(hold['end']) + timedelta(minutes=6)).isoformat()
    parent = dict(state_id=review['state_id'], publication_confirmed_at=review['confirmed_at'],
                  bundle_id=hold['bundle_id'], input_snapshot_id=hold['input_snapshot_id'],
                  origin_id='p', origin=dict(issued_at=hold['origin'], by_horizon={
                      '6':dict(load_mean_ac_w=hold['values']['ac'] * 1000)}))
    inputs = dict(forecast_origin=parent, assessed_at=at)
    row = dict(horizon_hours=6, target_at=hold['end'])
    air = dict(row, predictions_f=dict(model=hold['values']['air']), actual_air_f=71, automatic_actuation=False)
    elec = dict(row, window_start=hold['start'], soc=dict(status='scored', actual_soc_pct=56,
                predictions_soc_pct=dict(calibrated_pv=hold['values']['soc'])),
                load=dict(status='scored', actual_known_ac_kwh=.3, covered_seconds=coverage))
    ref = dict(state_id=review['state_id'], origin_id='p', assessed_at=at)
    return review, [
        (dict(ref, owner='shared_thermal', score_file_sha256='c'*64, horizon_hours=6),
         dict(inputs=inputs, output=air)),
        (dict(ref, owner='shared_energy', score_file_sha256='d'*64, horizon_hours=None),
         dict(inputs=inputs, output=dict(by_horizon={'6':elec}, automatic_actuation=False)))
    ], at


@pytest.mark.parametrize('coverage', [3599.9, 3600])
def test_confirmed_known_load_and_unobserved_alternative(coverage):
    review, scores, at = evidence(coverage)
    rows = endpoint_samples(review, scores)
    result = review_endpoint(review, at=at, observations=rows)
    assert result['hold']['air']['actual'] == 71 and result['hold']['soc']['actual'] == 56
    assert result['hold']['ac']['actual'] == (.3 if coverage == 3600 else None)
    assert result['alternative_outcome'] is result['delivered'] is None
    assert result['hold']['air']['status'] == 'exposure_unresolved'
    assert result['training_allowed'] is False and result['automatic_actuation'] is False
    assert set(endpoint_samples(review, scores[:1])) == {'air'}
    assert endpoint_samples(review, []) == {}


def test_no_score_splicing():
    review, scores, at = evidence()
    with pytest.raises(ValueError, match='duplicate'):
        endpoint_samples(review, [scores[0], scores[0]])
    scores[0][1]['output']['predictions_f']['model'] += 1
    with pytest.raises(ValueError, match='prediction'):
        endpoint_samples(review, scores)
    scores[1][0]['state_id'] = 'f'*64
    with pytest.raises(ValueError, match='unrelated'):
        endpoint_samples(review, scores[1:])


@pytest.mark.parametrize('horizon', [1, 6, 12, 24])
def test_only_score_original_lead_and_time(horizon):
    from household.decision_outcomes import scored_values
    decision, scores, _ = evidence()
    hold = decision['scenarios'][0]
    t = clock(hold['origin']) + timedelta(hours=horizon)
    hold.update(start=(t-timedelta(hours=1)).isoformat(), end=t.isoformat())
    ref, score = scores[0]
    clock_args = dict(confirmed_at=decision['confirmed_at'], state_id=decision['state_id'], lead=horizon)
    hold_score = score['output']
    hold_score.update(target_at=hold['end'], horizon_hours=horizon)
    ref['horizon_hours'] = horizon
    assert scored_values(hold, scores[:1], **clock_args)['air']['value'] == 71
    hold_score['target_at'] = hold['start']
    with pytest.raises(ValueError):
        scored_values(hold, scores[:1], **clock_args)
    hold['scenario_id'] = 'alternate'
    with pytest.raises(ValueError):
        scored_values(hold, [], **clock_args)
