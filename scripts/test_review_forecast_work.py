from datetime import datetime, timezone

import pytest

from household.codec import identity
from household.forecast_graph import ForecastOpportunity, evaluate_forecast_products
from household.state_monitoring import attach_worker_execution
from review_forecast_work import review_issue


def fixture(clear=False, fail=False):
    now = datetime(2026, 12, 25, tzinfo=timezone.utc)
    owner = ForecastOpportunity(clock=lambda: now, guard=lambda: None)
    owner.bind(now)
    def calculate(x):
        if fail:
            raise ValueError('unsupported')
        return x['sun']
    model = dict(model_id='array', dependencies=['sun'], evaluate=calculate)
    for i in range(2):
        if clear:
            owner.numerical_cache.clear()
        evaluate_forecast_products(selected_inputs={'sun': 20}, initial_state={},
                                   scenarios=[dict(scenario_id='base', inputs={})],
                                   configuration={}, models=dict(pv=model),
                                   cache=owner.numerical_cache, guard=owner.verify)
    return attach_worker_execution(dict(state_id='a'*64, forecast_bundle_id='b'*64,
                                        origin=now.isoformat()), owner)


def test_two_graph_calls_use_one_result():
    r = review_issue(fixture())
    assert r['keys'] == r['attempts'] == r['hits'] == 1
    assert r['repeat_attempts'] == r['failed'] == 0


def test_clearing_results_exposes_duplicate_work():
    r = review_issue(fixture(clear=True))
    assert r['attempts'] == 2 and r['repeat_attempts'] == 1 and r['hits'] == 0


def test_failed_model_is_not_a_success():
    r = review_issue(fixture(fail=True))
    assert r['failed'] == r['hits'] == 1 and r['completed'] == 0


@pytest.mark.parametrize('fault', ['origin', 'state_id', 'forecast_bundle_id', 'truncated', 'node',
                                   'dropped', 'saturated', 'duplicate', 'bool', 'digest', 'aborted'])
def test_invalid_evidence(fault):
    row = fixture()
    h = row['shared_execution_health']
    num = h['opportunity']['numerical']
    if fault == 'origin':
        row['origin'] = '2026-12-26T00:00:00Z'
    elif fault in ('state_id', 'forecast_bundle_id'):
        row[fault] = 'c'*64
    elif fault == 'truncated':
        num['node_details_truncated'] = True
    elif fault == 'node':
        num['nodes'][0]['inference_attempts'] = 2
    elif fault == 'dropped':
        num['node_events_without_detail'] = 1
    elif fault == 'saturated':
        num['counters_saturated'] = True
    elif fault == 'duplicate':
        num['nodes'] *= 2
    elif fault == 'bool':
        num['counts']['cache_hits'] = True
    elif fault == 'aborted':
        num['counts']['graph_aborted'] = 1
    if fault != 'digest':
        h.pop('report_id')
        h['report_id'] = identity(h)
    else:
        h['report_id'] = 'd'*64
    with pytest.raises(ValueError):
        review_issue(row)
