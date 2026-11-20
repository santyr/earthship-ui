from datetime import timedelta
from types import SimpleNamespace

from household.state_fields import clock
from household.storage_night_evaluation import _compare_grid


def grid(start, values):
    origin=start-timedelta(hours=1)
    return dict(origin=origin.isoformat(), initial_value=91,
                intervals=[dict(end=(start+timedelta(hours=i)).isoformat(),value=v)
                           for i,v in enumerate(values)])


def segment(a,b,v):
    return SimpleNamespace(start=a,end=b,soc=v)


def test_same_clock_minima_leave_unobserved_forecast_point_out_of_matched_error():
    a=clock('2026-11-01T06:00:00Z')
    b,c,z=[a+timedelta(hours=i) for i in (1,2,3)]
    p=grid(a,[88,70,90,50])
    observations=[segment(a,b,86),segment(c,z,92)]
    r=_compare_grid(p,observations,a,z)
    assert r['forecast_point_count']==3 and r['matched_point_count']==2
    assert r['forecast_min_pct']==70 and r['matched_forecast_min_pct']==88
    assert r['matched_meter_min_pct']==86 and r['matched_min_error_pp']==2
    assert r['final_matched_meter_pct']==92


def test_missing_meter_points_and_short_forecasts_remain_separate():
    a=clock('2026-11-15T03:00:00Z')
    z=a+timedelta(hours=3)
    assert _compare_grid(grid(a,[90,89]),[],a,z)=={'status':'incomplete_forecast_window'}
    r=_compare_grid(grid(a,[90,89,91,92]),[],a,z)
    assert r['status']=='no_matching_forecast_points' and 'matched_min_error_pp' not in r


def test_initial_point_at_window_start_and_earliest_tied_minimum():
    a=clock('2026-11-15T03:00:00Z')
    z=a+timedelta(hours=2)
    p=grid(a+timedelta(hours=1),[91,80])
    r=_compare_grid(p,[segment(a,z,91)],a,z)
    assert r['forecast_point_count']==2 and r['forecast_min_at']==a.isoformat()
    assert r['matched_min_error_pp']==0
