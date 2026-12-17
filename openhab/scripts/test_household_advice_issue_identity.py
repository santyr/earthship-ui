"""Publication deliveries are not independent forecast issues for hysteresis."""
from copy import deepcopy
from household.advisories import coordinate_advice


def arguments():
    origin='2026-10-31T12:00:00Z'
    storage=dict(target='reported_soc',origin=origin,initial_value=80,
                 entity_id='battery_bank',physical_scope='nominal_storage',unit='percent',
                 temporal_kind='point',quality='conditional',available_at=origin,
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

def test_each_reduction_needs_its_own_two_issues_and_ten_minutes():
    args = arguments()
    def issue(minute, low):
        now = f'2026-10-31T12:{minute:02d}:00Z'
        bundle = args['forecast_bundle']
        bundle['origin'] = args['now'] = now
        product = bundle['products'][0]
        product.update(origin=now, initial_value=low)
        report = coordinate_advice(**args)
        args['previous_report'] = report
        return report['outlook']

    assert issue(0, 15)['status'] == 'cutoff_risk'
    released = issue(10, 15)
    assert released['status'] == 'conserve'
    assert len(released['improvement_issues']) == 2
    fresh = issue(11, 80)
    assert fresh['status'] == 'conserve'
    assert fresh['reason'] == 'deescalation_pending'
    assert fresh['improvement_started_at'] == args['now']
    assert len(fresh['improvement_issues']) == 1
    assert issue(20, 80)['status'] == 'conserve'
    assert issue(21, 80)['status'] == 'on_track'
    assert issue(22, 9)['status'] == 'cutoff_risk'


def test_no_improvement_credit_for_an_expired_forecast():
    args = arguments()
    args['previous_report'] = coordinate_advice(**args)
    args['now'] = '2026-10-31T12:30:00Z'
    expired = coordinate_advice(**args)
    assert expired['outlook']['status'] == 'unavailable'
    assert expired['outlook']['last_valid_status'] == 'cutoff_risk'
    args = arguments()
    args['previous_report'] = expired
    args['now'] = args['forecast_bundle']['origin'] = '2026-10-31T12:31:00Z'
    args['forecast_bundle']['valid_until'] = '2026-10-31T12:46:00Z'
    product = args['forecast_bundle']['products'][0]
    product.update(origin=args['now'], valid_until=args['forecast_bundle']['valid_until'])
    recovered = coordinate_advice(**args)['outlook']
    assert recovered['status'] == 'cutoff_risk'
    assert recovered['improvement_started_at'] == args['now']
    assert len(recovered['improvement_issues']) == 1


def test_silent_gap_cannot_count_as_improvement_at_the_previous_deadline():
    args = arguments()
    first = coordinate_advice(**args)
    args['previous_report'] = first
    args['now'] = args['forecast_bundle']['origin'] = first['valid_until']
    args['forecast_bundle']['valid_until'] = '2026-10-31T12:45:00Z'
    args['forecast_bundle']['products'][0].update(origin=args['now'],
        valid_until=args['forecast_bundle']['valid_until'])
    assert coordinate_advice(**args, _replay_v1=True)['outlook']['status'] == 'on_track'
    result = coordinate_advice(**args)['outlook']
    assert result['status'] == 'cutoff_risk'
    assert result['improvement_started_at'] == args['now']
    assert len(result['improvement_issues']) == 1
