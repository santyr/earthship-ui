import json
from datetime import timedelta
import pytest

from household.demand_weather_evaluation import _target_weather, read_demand_weather_targets, summarize_weather_targets
from household.shared_energy_schedule import run
from household.state_fields import clock
from test_household_shared_energy_schedule import setup
from test_household_forecast_preparation import energy_case, supported_inputs, owner_files, consumer, retained_weather, serving, selected, intake


def test_point_boundaries_and_expiry_preserve_original_weather_clock():
    start=clock('2026-11-01T07:00:00Z')
    end=start+timedelta(hours=1)
    def point(at,cloud,day):
        return dict(at=at.isoformat(),cloudPct=cloud,isDay=day,forecastProfile='nearTerm')
    points=[point(start,99,False),point(end,1,None)]
    weather=dict(weather_id='w',available_at=start.isoformat(),valid_until=(start+timedelta(minutes=10)).isoformat(),
        detail={'days':[{'hours':points}]})
    state={'forecast':{'weather':weather,'component_status':{'weather_detail':{'available':True}}}}
    selected=_target_weather(state,start,start,end)
    assert selected['at']==end.isoformat() and selected['cloud_pct']==1 and selected['daylight'] is None
    assert _target_weather(state,start+timedelta(minutes=10),start,end)['status']=='unavailable_at_confirmation'
    assert _target_weather(state,start,end,end+timedelta(hours=1))['status']=='outside_original_weather_coverage'
    points.append(point(end,0,False))
    with pytest.raises(ValueError,match='unique original'):_target_weather(state,start,start,end)


def test_read_confirmed_original_retains_partial_support_and_refuses_wrong_root(energy_case,monkeypatch,tmp_path):
    state,source,obs,_,outcomes,calls,_,args=setup(energy_case,monkeypatch,tmp_path)
    run(**args)
    index=json.loads((outcomes/'shared-index.json').read_bytes())
    row,=index['origins'].values()
    kw=dict(cutoff=obs['assessed_at'].isoformat(),guard=lambda:None)
    report=read_demand_weather_targets(outcomes,energy_case.c.store,row,**kw)
    first,*later=report['rows']
    assert report['bundle_id']==source['bundle_id'] and report['confirmation_id']==source['publication_confirmation_id']
    assert first['actual_known_ac_kwh']==pytest.approx(1)
    assert [r['horizon_hours'] for r in later]==[6,12,24]
    assert all(r['error_kwh'] is None and r['status']=='not_mature' for r in later)
    assert len(calls)==2 and report['behavior']=='unknown'
    groups=summarize_weather_targets([report])
    assert sum(r['scored_count'] for r in groups)==1
    assert all(r['bias_kwh'] is None for r in groups if not r['scored_count'])
    assert groups[0]['bias_kwh']==first['error_kwh']
    with pytest.raises(ValueError,match='origin'):
        read_demand_weather_targets(outcomes,energy_case.c.store,{**row,'state_id':'a'*64},**kw)


def test_error_metrics_keep_meter_epochs_cohorts_and_late_confirmations_separate():
    def origin(cohort, epochs, before_window, error):
        return dict(forecast_cohort_id=cohort, rows=[dict(
            horizon_hours=6, confirmed_by_window_start=before_window, ac_stream_epochs=epochs,
            weather=dict(daylight=False, cloud_pct=75), error_kwh=error, status='scored')])

    records = [
        origin('a', ['m1'], True, -1), origin('a', ['m1'], True, 3),
        origin('a', ['m2'], True, 2), origin('b', ['m1'], True, -4),
        origin('a', ['m1'], False, 8),
    ]
    groups = summarize_weather_targets(records)
    assert len(groups) == 4
    paired, = [g for g in groups if g['scored_count'] == 2]
    assert paired['bias_kwh'] == 1 and paired['mae_kwh'] == 2
    assert paired['daylight'] == 'night' and paired['forecast_cloud'] == 'at_least_75_pct'
    assert paired['confirmed_by_window_start'] and paired['error_coverage'] == 1
