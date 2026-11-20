"""Publication deliveries are not independent forecast issues for hysteresis."""
from copy import deepcopy
from household.advisories import coordinate_advice


def arguments():
    origin='2026-10-31T12:00:00Z'
    storage=dict(target='reported_soc',origin=origin,initial_value=80,
                 intervals=[dict(end='2026-11-01T12:00:00Z',value=80)],
                 valid_until='2026-10-31T12:30:00Z')
    return dict(snapshot={'fields':{},'operating_context':{}},
        forecast_bundle=dict(bundle_id='a'*64,input_snapshot_id='b'*64,scenario_id='baseline',
            origin=origin,valid_until='2026-10-31T12:30:00Z',products=[storage]),
        candidate_scenarios=[],capability_registry={},
        policy=dict(approved=True,energy={'reserve_soc_pct':20}),
        previous_report={'outlook':dict(status='cutoff_risk',improvement_started_at=None,improvement_issues=[])},
        now=origin)


def test_equivalent_issue_clock_does_not_count_as_another_healthy_issue():
    args=arguments();first=coordinate_advice(**args)
    assert first['outlook']['status']=='cutoff_risk'
    repeated=deepcopy(args)
    repeated['previous_report']=first;repeated['now']='2026-10-31T12:10:00Z'
    repeated['forecast_bundle']['bundle_id']='c'*64
    repeated['forecast_bundle']['origin']='2026-10-31T07:00:00-05:00'
    repeated['forecast_bundle']['products'][0]['origin']=repeated['forecast_bundle']['origin']
    result=coordinate_advice(**repeated)
    assert result['outlook']['status']=='cutoff_risk'
    assert result['outlook']['improvement_issues']==first['outlook']['improvement_issues']


def test_later_original_issue_can_clear_after_ten_minutes():
    args=arguments();first=coordinate_advice(**args)
    later=deepcopy(args);later['previous_report']=first;later['now']='2026-10-31T12:10:00Z'
    later['forecast_bundle'].update(bundle_id='c'*64,input_snapshot_id='d'*64,origin='2026-10-31T12:05:00Z')
    later['forecast_bundle']['products'][0]['origin']=later['forecast_bundle']['origin']
    result=coordinate_advice(**later)
    assert result['outlook']['status']=='on_track'
    assert len(result['outlook']['improvement_issues'])==2


def test_identical_issue_delivery_and_real_risk_reset():
    args=arguments();first=coordinate_advice(**args)
    repeat=deepcopy(args);repeat['previous_report']=first;repeat['now']='2026-10-31T12:10:00Z'
    repeat['forecast_bundle']['bundle_id']='e'*64
    result=coordinate_advice(**repeat)
    assert result['outlook']['status']=='cutoff_risk'
    assert len(result['outlook']['improvement_issues'])==1
    risk=deepcopy(repeat);risk['forecast_bundle']['products'][0]['intervals'][0]['value']=9
    reset=coordinate_advice(**risk)
    assert reset['outlook']['status']=='cutoff_risk'
    assert reset['outlook']['improvement_started_at'] is None
    assert reset['outlook']['improvement_issues']==[]


def test_old_opaque_history_cannot_accelerate_new_issue_rule():
    args=arguments();old=dict(status='cutoff_risk',improvement_started_at='2026-10-31T11:50:00Z',improvement_issues=['a'*64,'b'*64])
    args['previous_report']={'outlook':deepcopy(old)}
    result=coordinate_advice(**args)
    assert result['outlook']['status']=='cutoff_risk'
    assert result['outlook']['improvement_started_at']==args['now']
    assert len(result['outlook']['improvement_issues'])==1
    assert result['outlook']['improvement_issues'][0].startswith('forecast_issue_utc_v1:')
    assert args['previous_report']['outlook']==old


def test_completed_recovery_cannot_clear_a_second_risk_level():
    args = arguments()
    args['forecast_bundle']['products'][0]['intervals'][0]['value'] = 18
    def issue(at):
        args['now'] = '2026-10-31T12:' + at + ':00Z'
        args['forecast_bundle']['origin'] = args['now']
        args['forecast_bundle']['products'][0]['origin'] = args['now']
        result = coordinate_advice(**args)
        args['previous_report'] = result
        return result['outlook']

    assert issue('00')['status'] == 'cutoff_risk'
    recovered = issue('10')
    assert recovered['status'] == 'conserve'
    assert len(recovered['improvement_issues']) == 2
    args['forecast_bundle']['products'][0]['intervals'][0]['value'] = 80
    pending = issue('11')
    assert pending['status'] == 'conserve'
    assert len(pending['improvement_issues']) == 1
    assert pending['improvement_started_at'] == args['now']
    assert issue('20')['status'] == 'conserve'
    assert issue('21')['status'] == 'on_track'
