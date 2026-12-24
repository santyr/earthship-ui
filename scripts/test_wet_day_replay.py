from datetime import datetime, timedelta, timezone
import pytest
from wet_day_replay import episodes

T = datetime(2026, 10, 1, tzinfo=timezone.utc)


def day(i, amount):
    t = T + timedelta(days=i)
    measurements = {}
    for key in ['pv.output_power_w', 'inverter.ac_output_w']:
        measurements[key] = dict(covered_seconds=299, positive_kwh=.01)
    bins = [dict(start=(t+timedelta(minutes=5*j)).isoformat(),
                 end=(t+timedelta(minutes=5*j+5)).isoformat(), fields=measurements,
                 source_sha256='d'*64, soc=[80, 77, 78], soc_covered_seconds=299)
            for j in range(288)]
    rain = None if amount is None else dict(rain_mm=amount, source_sha256='a'*64,
                                            qualification=dict(uncertainty_in=0))
    return dict(day=str(t.date()), bins=bins, rain=rain, predictions={})


def test_missing_rain_censors_both_sides_and_does_not_join():
    out = episodes([day(0, 0), day(1, 1), day(2, 2), day(3, None), day(4, 1)])
    first, second = out
    assert first['rain_mm'] == 3 and first['days'] == 2
    assert first['left_censored'] is False and first['right_censored']
    assert second['left_censored'] and second['right_censored']
    assert first['soc_min_sample'] == 77 and first['soc_end'] == 78
    assert first['pv_kwh'] == pytest.approx(5.76)
    assert first['pv_missing_s'] == 576
    assert first['daily_forecasts'][0]['recorded'] is None


def test_missing_endpoint_never_replaced_by_interior_sample():
    row = day(0, 2)
    row['bins'][-1]['soc'] = None
    result, = episodes([row])
    assert result['soc_end'] is None and result['soc_missing_bins'] == 1


def test_late_recorded_issue_refused():
    row = day(0, 1)
    row['predictions']['recorded'] = dict(mm=1, pin='b'*64, init=T.isoformat(),
        ingested=(T+timedelta(hours=2)).isoformat(), ready=T.isoformat())
    with pytest.raises(ValueError):
        episodes([row])


def test_require_contiguous_days_and_bins():
    with pytest.raises(ValueError):
        episodes([day(0, 1), day(2, 2)])
    row = day(0, 1)
    row['bins'][1] = row['bins'][0]
    with pytest.raises(ValueError):
        episodes([row])


def test_bounded_wet_run_and_late_backfill_separate():
    wet = day(1, .25)
    start = T+timedelta(days=1)
    wet['predictions']['backfill'] = dict(mm=.8, pin='a'*64, init=(start-timedelta(hours=10)).isoformat(),
        ready=(start-timedelta(hours=1)).isoformat(), ingested=(start+timedelta(days=5)).isoformat())
    wet['predictions']['recorded'] = dict(mm=.5, pin='b'*64, init=(start-timedelta(hours=8)).isoformat(),
        ready=start.isoformat(), ingested=start.isoformat())
    result, = episodes([day(0, 0), wet, day(2, 0)])
    assert not result['left_censored'] and not result['right_censored']
    assert result['daily_forecasts'][0]['backfill']['mm'] == .8
    assert result['daily_forecasts'][0]['recorded']['mm'] == .5
    assert not result['prospective_score'] and not result['automatic_actuation']


def test_uncertainty_is_not_a_dry_boundary():
    prev = day(0, 0)
    prev['rain']['qualification']['uncertainty_in'] = .1
    result, = episodes([prev, day(1, .1)])
    assert result['left_censored']


def test_no_pv_coverage_is_unavailable():
    wet = day(0, 1)
    for b in wet['bins']:
        b['fields']['pv.output_power_w'] = dict(covered_seconds=0, positive_kwh=0)
    result, = episodes([wet])
    assert result['pv_kwh'] is None
    assert result['pv_missing_s'] == 86400
