from datetime import date,datetime,time,timedelta,timezone
from zoneinfo import ZoneInfo

import pytest
from earthship_energy.power_intervals import PowerInterval
from household.demand_day_evaluation import _compare_intervals


def windows(day):
    zone=ZoneInfo('America/Denver')
    start,end=[datetime.combine(d,time.min,tzinfo=zone).astimezone(timezone.utc)
               for d in (day,day+timedelta(days=1))]
    origin=start-timedelta(minutes=30)
    count=(end-start)//timedelta(hours=1)+1
    profile=dict(origin=origin.isoformat(),trajectory=[
        dict(at=(origin+timedelta(hours=i+1)).isoformat(),mean_ac_w=4000 if i==0 else 1000)
        for i in range(count)])
    return start,end,profile


@pytest.mark.parametrize('day,hours',[(date(2026,3,8),23),(date(2026,11,1),25),(date(2026,11,14),24)])
def test_full_local_day_uses_elapsed_time_and_original_rate_boundaries(day,hours):
    a,z,p=windows(day)
    measured=[PowerInterval(a,z,1000)]
    row=_compare_intervals(p,measured,a,z)
    assert row['status']=='complete' and row['actual_known_kwh']==hours
    assert row['predicted_full_day_kwh']==hours+1.5 and row['full_day_error_kwh']==1.5
    assert row['coverage']==1


def test_measurement_gap_in_high_rate_interval_is_not_imputed():
    a,z,p=windows(date(2026,11,14))
    row=_compare_intervals(p,[PowerInterval(a+timedelta(minutes=30),z,1000)],a,z)
    assert row['status']=='partial_meter_day' and row['missing_meter_seconds']==1800
    assert row['actual_known_kwh']==row['predicted_on_known_kwh']==23.5
    assert row['error_on_known_kwh']==0 and row['full_day_error_kwh'] is None
    absent=_compare_intervals(p,[],a,z)
    assert absent['status']=='missing_meter_day' and absent['actual_known_kwh'] is None


def test_short_forecast_and_noncontiguous_original_hours_are_distinct():
    a,z,p=windows(date(2026,11,14))
    assert _compare_intervals({**p,'trajectory':p['trajectory'][:-1]},[],a,z)['status']=='incomplete_forecast_day'
    p['trajectory'][1]['at']=p['trajectory'][0]['at']
    with pytest.raises(ValueError,match='contiguous'):
        _compare_intervals(p,[],a,z)
