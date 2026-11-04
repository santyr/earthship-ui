"""Bounded observations preserve publication truth and original computation."""
from datetime import datetime, timezone
import copy
import json
import os
import pytest
from household.codec import canonical, identity
from household.forecast_graph import ForecastOpportunity, evaluate_forecast_products
from household.state_monitoring import attach_worker_execution, EXECUTION_REPORT_MAX_BYTES


def owner():
    return ForecastOpportunity(clock=lambda:datetime(2026,11,4,12,tzinfo=timezone.utc),guard=lambda:None)


def compute(common, *, value=1, label='fixture/v1'):
    return evaluate_forecast_products(selected_inputs={'forcing':value},initial_state={},
        scenarios=[dict(scenario_id='baseline',inputs={})],configuration={},
        models={'pv':dict(model_id=label,runtime_id=label,dependencies=['forcing'],evaluate=lambda d:d['forcing']*2)},
        cache=common.numerical_cache,guard=common.verify)


def valid_report(result):
    report=result['shared_execution_health']
    assert report['status']=='observed'
    assert report['report_id']==identity({k:v for k,v in report.items() if k!='report_id'})
    assert len(canonical(report))<=EXECUTION_REPORT_MAX_BYTES
    assert report['automatic_actuation'] is False
    return report


@pytest.mark.parametrize('status,delivered',[
    ('component_household_prepared',False),('component_household_published',True),
    ('PUBLISHED',True),('PUBLICATION_UNCERTAIN',None),('independent_forecast_already_published',False)])
def test_observation_preserves_exact_publication_result_and_lineage(status,delivered):
    common=owner();compute(common);compute(common)
    result=dict(status=status,production_states_written=delivered,state_id='a'*64,
        forecast_bundle_id='b'*64,receipt_sha256='c'*64,automatic_actuation=False)
    before=copy.deepcopy(result);attached=attach_worker_execution(result,common)
    assert result==before
    assert {k:v for k,v in attached.items() if k!='shared_execution_health'}==before
    r=valid_report(attached)
    assert r['references']=={k:before[k] for k in ('state_id','forecast_bundle_id','receipt_sha256')}
    counts=r['opportunity']['numerical']['counts']
    assert counts['inference_attempts']==counts['inference_completed']==counts['cache_hits']==1


def test_empty_new_scope_reports_measured_zero_without_old_inference_history():
    r=valid_report(attach_worker_execution({'status':'awaiting_completed_common_capture'},owner()))
    assert r['references']=={} and r['opportunity']['origin'] is None
    assert r['opportunity']['numerical']['counts']['graph_calls']==0
    assert r['opportunity']['persistence']=='process_local_resets_on_new_opportunity'


@pytest.mark.parametrize('maximum_nodes',[True,-1,1025,1.5,'32'])
def test_invalid_node_detail_bound_is_refused(maximum_nodes):
    with pytest.raises(ValueError):owner().observations(maximum_nodes=maximum_nodes)


def test_count_and_byte_truncation_keep_aggregate_measurements_and_identity():
    common=owner()
    for i in range(40):compute(common,value=i,label='\U0001f600'*256)
    r=valid_report(attach_worker_execution({'status':'prepared'},common))
    numerical=r['opportunity']['numerical']
    assert numerical['counts']['inference_completed']==40
    assert numerical['node_records_retained']==40
    assert 0<numerical['node_records_included']<32
    assert numerical['node_records_included']==len(numerical['nodes'])
    assert numerical['node_details_truncated'] and numerical['node_events_without_detail']==0
    # Persisted truncation cannot delete the original in-memory observations.
    assert len(common.observations()['numerical']['nodes'])==40


def test_observation_is_detached_and_never_calls_guard_clock_or_model():
    common=owner();compute(common)
    def forbidden():pytest.fail('operational work during observation')
    common.guard=common.clock=forbidden
    r=valid_report(attach_worker_execution({'state_id':'a'*64},common))
    r['opportunity']['numerical']['counts']['inference_completed']=999
    r['opportunity']['numerical']['nodes'].clear()
    original=common.observations()['numerical']
    assert original['counts']['inference_completed']==1 and len(original['nodes'])==1


def test_recorded_guard_refusal_stays_refused_without_rechecking_or_renewal():
    common=owner();refusal=TimeoutError('private diagnostic text')
    def refuse():raise refusal
    common.guard=refuse
    with pytest.raises(TimeoutError):common.verify()
    r=valid_report(attach_worker_execution({'production_states_written':True},common))
    assert r['opportunity']['verification_status']=='refused'
    assert r['opportunity']['verification_failure_type']=='TimeoutError'
    assert 'private diagnostic text' not in json.dumps(r)


def test_monitor_failure_cannot_change_a_confirmed_publication(monkeypatch):
    common=owner();result=dict(status='PUBLISHED',production_states_written=True)
    def fail(**kwargs):raise MemoryError('private diagnostic text')
    monkeypatch.setattr(common,'observations',fail)
    r=attach_worker_execution(result,common)
    assert r['status']=='PUBLISHED' and r['production_states_written'] is True
    assert r['shared_execution_health']==dict(schema='earthship-worker-execution-observation/v1',
        status='inspection_unavailable',reason='MemoryError',automatic_actuation=False)
    assert 'private diagnostic text' not in json.dumps(r)


@pytest.mark.parametrize('result,common',[({'state_id':'invalid'},None),({'state_id':'invalid'},'owner')])
def test_unknown_owners_cannot_fabricate_measurements(result,common):
    r=attach_worker_execution(result,common)
    assert r['shared_execution_health']['status']=='inspection_unavailable'
    assert r['state_id']=='invalid'


def test_invalid_reference_is_not_coerced_into_publication_evidence():
    r=attach_worker_execution({'state_id':['a'*64]},owner())
    assert r['shared_execution_health']['status']=='inspection_unavailable'


def test_empty_detail_selection_is_explicit_and_does_not_clear_counts():
    common=owner();compute(common)
    r=common.observations(maximum_nodes=0)['numerical']
    assert not r['nodes'] and r['node_records_included']==0 and r['node_details_truncated']
    assert r['node_records_retained']==r['counts']['inference_completed']==1
