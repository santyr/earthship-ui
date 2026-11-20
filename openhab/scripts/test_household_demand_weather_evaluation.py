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
    enriched = read_demand_weather_targets(outcomes,energy_case.c.store,row,energy_context=True,**kw)
    assert enriched['original_load']['inverter_ac_w'] == source['origin']['by_horizon']['1']['current_load_w']
    assert enriched['original_load']['evidence']['observed_at']
    for target in enriched['rows']:
        context = target['as_issued_energy']
        if context['pv_status'] == 'available':
            assert context['pv_product_id'] and context['array_dc_potential_kwh'] >= 0
        else:
            assert context['array_dc_potential_kwh'] is None
    assert enriched['rows'][0]['actual_known_ac_kwh'] == first['actual_known_ac_kwh']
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
    cases[0]['assessed_at'] = cases[-1]['confirmed_at']
    assert compare_weather_candidate(cases)['cohorts'][0]['folds'] == []
    with pytest.raises(ValueError, match='unique covered target'):
        compare_weather_candidate([*cases, cases[0]])


def test_original_inverter_feature_refuses_mismatched_reading_and_expiry(monkeypatch):
    from household.demand_weather_evaluation import _issued_load_context
    from household import forecast_originals
    at = clock('2026-11-15T12:00:00Z')
    ref = dict(source_identity='Inverter_AC_Evidence_JSON:inverter.ac_output_w', quality='qualified', source_epoch='m1', digest='receipt', observed_at=at.isoformat(),
               available_at=at.isoformat(), valid_until=(at+timedelta(minutes=2)).isoformat())
    reading = dict(value=400, unit='W', evidence=ref)
    initial = dict(current_load_w=400, current_load_reason=None)
    original = dict(preparation_id='p', energy={'storage_initial_conditions':initial},
                    energy_snapshot={'domains':{'energy':{'estimated_load_w':reading}}})
    source = dict(preparation_id='p', origin={'by_horizon':{'1':{'current_load_w':400}}})
    monkeypatch.setattr(forecast_originals,'read_original',lambda *args:original)
    def check():
        return _issued_load_context(None, {'origin':at.isoformat()}, source)
    assert check()['inverter_ac_w'] == 400
    reading['value'] = 0
    with pytest.raises(ValueError,match='issue clocks'):
        check()
    reading['value'] = 400
    ref['valid_until'] = at.isoformat()
    with pytest.raises(ValueError,match='issue clocks'):
        check()
    initial['current_load_reason'] = 'source_skew'
    with pytest.raises(ValueError,match='outcome origin'):
        check()
    source['origin']['by_horizon']['1']['current_load_w'] = None
    assert check()['inverter_ac_w'] is None and check()['reason'] == 'source_skew'
