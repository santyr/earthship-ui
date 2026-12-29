"""Shared publications have separate identities and must never inflate legacy support."""
import pytest
from test_production_reporting import record, POLICY
from weather_learning.contracts import identity, instant
from weather_learning.production_reporting import summarize_production_scores
from household.weather_score_targets import POLICY_ID


def shared(day=1, **changes):
    row = record(day, 4)
    row.pop('score_sha256')
    row.pop('bundle_sha256')
    row.pop('fallback_reason')
    row.update(schema='earthship-confirmed-shared-weather-score/v1',
               emission_id=row.pop('emission_sha256'), state_id='1'*64, weather_id='2'*64,
               evidence_id='3'*64, score_policy_id=POLICY_ID, publication_target='household_shared_state',
               assessed_at=row['observation']['available_at'])
    row['issue_sha256'] = identity(dict(day=day))
    row.update(changes)
    return dict(row, score_sha256=identity(row))


def report(rows):
    from weather_learning.production_reporting import summarize_shared_weather_scores
    return summarize_shared_weather_scores(iter(rows), policy=POLICY, score_policy_id=POLICY_ID)


def test_shared_population_uses_existing_metrics_and_independent_identity():
    rows = [shared(), shared(2)]
    current = report(rows)
    original = summarize_production_scores([record(1, 4), record(2, 4)], policy=POLICY)
    assert current['cohorts'] == original['cohorts']
    assert current['population'] == 'confirmed_household_shared_weather_hourly_outputs'
    assert current['score_policy_id'] == POLICY_ID
    assert current['summary_sha256'] != original['summary_sha256']
    assert current['promotion_allowed'] is False
    with pytest.raises(ValueError):
        summarize_production_scores(rows, policy=POLICY)


def test_shared_reader_refuses_cross_population_or_repeated_targets():
    a = shared()
    for records in ([record(1, 4)], [a, a], [a, shared(state_id='e'*64, emission_id='f'*64)],
                    [shared(publication_target='other')], [shared(score_policy_id='e'*64)],
                    [dict(a, weather_id='e'*64)], [shared(state_id='missing')],
                    [shared(assessed_at=instant(a['forecast']['target_end']).isoformat())],
                    [shared(measurement_cohort_compatible=False)], [shared(model_sha256=None)]):
        with pytest.raises(ValueError):
            report(records)


def test_fallback_retains_raw_error_without_matched_support():
    fallback = shared(2, model_sha256=None, production_prediction_sha256=None, local=None)
    result = report([shared(), fallback])
    assert sum(c['fallback_rows'] for c in result['cohorts']) == 1
    assert sum(c['matched']['support']['pairs'] for c in result['cohorts']) == 1
