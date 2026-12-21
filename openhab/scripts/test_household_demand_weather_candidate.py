"""Offline comparisons on verified, as-issued demand observations."""
from datetime import timedelta

import pytest

from household.state_fields import clock


def test_weather_candidate_fits_only_confirmed_prior_days_with_mature_labels():
    from household.demand_weather_candidate import compare_weather_candidate

    def original(day, hour, cloud, target):
        issued = clock('2026-11-10T08:00:00Z') + timedelta(days=day, hours=hour)
        start, end = issued+timedelta(hours=5), issued+timedelta(hours=6)
        return dict(confirmed_at=issued.isoformat(), forecast_cohort_id='bank', origin_id=issued.isoformat(),
            assessed_at=(end+timedelta(minutes=5)).isoformat(), rows=[dict(horizon_hours=6,
                start=start.isoformat(), end=end.isoformat(), ac_stream_epochs=['meter'],
                status='scored', actual_known_ac_kwh=target, selected_prediction_kwh=2,
                weather=dict(status='original_point', cloud_pct=cloud, daylight=True))])

    cases = [original(day, hour, cloud, value) for day in range(4)
             for hour, cloud, value in [(0, 1, 1), (1, 99, 5)]]
    # Distinct middle band only appears on the final test day.
    cases.append(original(3, 2, 50, 100))
    result = compare_weather_candidate(cases)
    group, = result['cohorts']
    fold, = group['folds']
    assert fold['weather_factors'] == {'day_low':0.5, 'day_high':2.5}
    assert group['test_count'] == 3 and group['original_baseline']['matched_count'] == 2
    assert group['original_baseline']['candidate_mae'] == 0
    assert group['weather_ablation']['baseline_mae'] == 2
    assert not group['original_baseline']['promotion_allowed']
    # Missing cloud at night still belongs in the eligible coverage denominator.
    from copy import deepcopy
    night_cases = deepcopy(cases)
    for case in night_cases:
        row = case['rows'][0]
        row['covered_seconds'] = 1800
        if row['weather']['cloud_pct'] != 99:
            row['weather']['daylight'] = False
    night_cases[-1]['rows'][0]['weather']['cloud_pct'] = None
    detail = compare_weather_candidate(night_cases, regime_errors=True)['cohorts'][0]['held_out_energy']
    night = detail['night']
    assert (night['eligible_scored_windows'], night['matched_windows']) == (2, 1)
    assert night['eligible_measured_seconds'] == 3600
    assert night['selected_on_eligible_windows']['underpredicted_kwh'] == 98
    assert night['matched_meter_coverage'] == 0.25
    assert night['scores']['selected'] == dict(mae_kwh=1, net_error_kwh=1, underpredicted_kwh=0)
    cloudy = detail['cloudy_day']
    assert cloudy['scores']['selected']['underpredicted_kwh'] == 3
    assert cloudy['scores']['weather']['mae_kwh'] == 0
    unknown = deepcopy(night_cases)
    for case in unknown:
        case['rows'][0]['weather']['daylight'] = None
    empty = compare_weather_candidate(unknown, regime_errors=True)['cohorts'][0]['held_out_energy']['night']
    assert empty['matched_meter_coverage'] is None and empty['scores']['selected']['mae_kwh'] is None
    cases[0]['assessed_at'] = cases[-1]['confirmed_at']
    assert compare_weather_candidate(cases)['cohorts'][0]['folds'] == []
    with pytest.raises(ValueError, match='unique covered target'):
        compare_weather_candidate([*cases, cases[0]])


def test_reject_late_mixed_and_unbounded_exposure():
    from household.demand_weather_candidate import compare_weather_candidate

    row = dict(horizon_hours=1, status='scored', start='2026-12-16T01:00:00Z',
               end='2026-12-16T02:00:00Z', ac_stream_epochs=['a'], covered_seconds=3601,
               weather=dict(status='original_point', daylight=True, cloud_pct=75))
    origin = dict(confirmed_at='2026-12-16T01:00:01Z', origin_id='one', forecast_cohort_id='A')
    result = compare_weather_candidate([
        dict(origin, rows=[row]),
        dict(origin, confirmed_at=row['start'], rows=[dict(row, ac_stream_epochs=['a', 'b'])]),
    ], regime_errors=True)
    assert result['excluded'] == {'confirmed_after_window_start': 1, 'mixed_or_missing_meter_epoch': 1}
    assert result['cohorts'] == [] and result['behavior'] == 'unknown'
    assert not any(result[k] for k in ('promotion_allowed', 'action_effect_qualified', 'automatic_actuation'))
    with pytest.raises(ValueError, match='bounded measured AC interval'):
        compare_weather_candidate([dict(origin, confirmed_at=row['start'], rows=[row])], regime_errors=True)
