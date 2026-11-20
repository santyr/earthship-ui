"""Execution measurements at the common numerical graph, never model skill."""
import copy
from datetime import datetime
import json
import subprocess
import sys
import pytest
from household.codec import canonical
from household.forecast_graph import ForecastOpportunity, NumericalCache, evaluate_forecast_products


def graph(cache, *, evaluate=lambda d: 2, guard=lambda: None, inputs=None, scenarios=None):
    return evaluate_forecast_products(selected_inputs={} if inputs is None else inputs,
        initial_state={}, configuration={}, models={
            'pv':dict(model_id='pv/v1', runtime_id='runtime/v1', dependencies=['weather'], evaluate=evaluate),
            'storage':dict(model_id='storage/v1', dependencies=['pv'], evaluate=lambda d: d['pv'] + 1)},
        scenarios=scenarios or [dict(scenario_id='baseline',inputs={})],cache=cache,guard=guard)


def test_observed_and_plain_cache_have_identical_results_keys_and_guard_order():
    calls=[]
    def run(cache):
        calls.clear()
        value=graph(cache,inputs={'weather':1},guard=lambda:calls.append('guard'),
            evaluate=lambda d:(calls.append(('pv',d)) or 2))
        return canonical(value),dict(cache),copy.deepcopy(calls)
    observed=NumericalCache()
    assert run(observed)==run({})
    counts=observed.observations()['counts']
    assert counts['graph_calls']==counts['graph_completed']==1
    assert counts['inference_attempts']==counts['inference_completed']==2
    assert counts['cache_hits']==counts['graph_aborted']==0
    assert counts['elapsed_ns']>0


def test_reuse_and_changed_consumed_inputs_count_actual_calls_only():
    cache=NumericalCache();calls=[]
    run=lambda **kw:graph(cache,evaluate=lambda d:(calls.append(d) or 2),**kw)
    a=run(inputs={'weather':1,'unused':2})
    assert run(inputs={'weather':1,'unused':3})==a
    # A changed PV input recomputes PV; identical PV output reuses storage.
    run(inputs={'weather':2})
    c=cache.observations()['counts']
    assert len(calls)==2
    assert c['inference_attempts']==c['inference_completed']==3
    assert c['cache_hits']==3 and c['node_visits']==6
    assert len(cache.observations()['nodes'])==3


def test_multiple_scenarios_reuse_exact_key_and_independent_replay_starts_empty():
    a=NumericalCache();b=NumericalCache()
    args=dict(inputs={'weather':1},scenarios=[dict(scenario_id='baseline',inputs={}),dict(scenario_id='other',inputs={})])
    assert graph(a,**args)==graph(b,**args)
    for cache in (a,b):
        c=cache.observations()['counts']
        assert c['inference_attempts']==2 and c['cache_hits']==2
    graph(a,inputs={'weather':1})
    assert b.observations()['counts']['cache_hits']==2


def test_missing_dependencies_and_model_failures_stay_separate():
    cache=NumericalCache()
    result=graph(cache)
    assert all(x['status']=='unavailable' for x in result['baseline'].values())
    c=cache.observations()['counts']
    assert c['missing_dependencies']==2 and c['inference_attempts']==0
    def failed(d):raise ValueError('unavailable model')
    graph(cache,inputs={'weather':1},evaluate=failed)
    c=cache.observations()['counts']
    assert c['inference_attempts']==c['inference_failed']==1
    assert c['missing_dependencies']==3 and c['graph_completed']==2
    assert c['graph_aborted']==c['inference_completed']==0


@pytest.mark.parametrize('error',[RuntimeError('failed'),MemoryError('admission'),KeyboardInterrupt()])
def test_uncaught_evaluation_failure_is_observed_and_propagates_unchanged(error):
    cache=NumericalCache()
    def failed(d):raise error
    with pytest.raises(type(error)) as caught:graph(cache,inputs={'weather':1},evaluate=failed)
    assert caught.value is error and not cache
    c=cache.observations()['counts']
    assert c['inference_attempts']==c['inference_aborted']==c['graph_aborted']==1
    assert c['inference_failed']==c['graph_completed']==0


@pytest.mark.parametrize('error',[ValueError('source changed'),ArithmeticError('deadline')])
def test_post_evaluation_guard_refusal_does_not_cache_completed_inference(error):
    cache=NumericalCache();calls=[]
    def guard():
        if calls:raise error
    with pytest.raises(type(error)) as caught:
        graph(cache,inputs={'weather':1},guard=guard,evaluate=lambda d:(calls.append(1) or 2))
    assert caught.value is error and not cache
    c=cache.observations()['counts']
    assert c['inference_completed']==c['inference_attempts']==1
    assert c['guard_refusals']==c['graph_aborted']==1
    assert c['inference_failed']==c['inference_aborted']==0


def test_failed_model_followed_by_guard_refusal_records_both():
    cache=NumericalCache();calls=[];refusal=RuntimeError('guard')
    def failed(d):calls.append(1);raise ValueError('model')
    def guard():
        if calls:raise refusal
    with pytest.raises(RuntimeError) as caught:graph(cache,inputs={'weather':1},guard=guard,evaluate=failed)
    assert caught.value is refusal
    c=cache.observations()['counts']
    assert c['inference_failed']==c['guard_refusals']==c['graph_aborted']==1


def test_report_is_detached_and_does_not_invoke_guard_clock_or_models():
    now=datetime.fromisoformat('2026-11-04T12:00:00+00:00');owner=ForecastOpportunity(clock=lambda:now,guard=lambda:None)
    owner.bind(now);graph(owner.numerical_cache,inputs={'weather':1},guard=owner.verify)
    def forbidden():pytest.fail('observation invoked operational function')
    owner.clock=owner.guard=forbidden
    whole=owner.observations()
    assert whole['origin']=='2026-11-04T12:00:00+00:00'
    assert whole['verification_status']=='not_currently_rechecked'
    report=whole['numerical'];report['nodes'][0]['inference_attempts']=1000
    report['counts']['graph_calls']=1000
    current=owner.numerical_cache.observations()
    assert current['counts']['graph_calls']==1
    assert all(n['inference_attempts']==1 for n in current['nodes'])
    assert current['api_fetch_count'] is current['source_query_count'] is None
    assert current['automatic_actuation'] is False


def test_clear_preserves_measurements_and_new_opportunity_resets_them():
    cache=NumericalCache();graph(cache,inputs={'weather':1});cache.clear()
    assert cache.observations()['cache_entries']==0
    assert cache.observations()['counts']['inference_completed']==2
    owner=ForecastOpportunity(clock=lambda:datetime.fromisoformat('2026-11-04T12:00:00+00:00'),guard=lambda:None)
    assert all(v==0 for v in owner.numerical_cache.observations()['counts'].values())
    # A fresh interpreter cannot reconstruct counts from retained numerical data.
    result=subprocess.run([sys.executable,'-c','import json;from household.forecast_graph import NumericalCache;print(json.dumps(NumericalCache().observations()))'],capture_output=True,text=True,check=True)
    assert all(v==0 for v in json.loads(result.stdout)['counts'].values())


def test_node_metadata_is_bounded_even_if_cache_is_cleared_repeatedly():
    cache=NumericalCache()
    for i in range(1030):
        graph(cache,inputs={'weather':i});cache.clear()
    r=cache.observations()
    assert len(r['nodes'])==1024 and r['node_events_without_detail']>0
    assert r['counts']['inference_completed']==2060
    assert len(canonical(r))<512*1024


def test_saturated_counter_is_explicit_and_does_not_change_numerical_result():
    cache=NumericalCache();cache._counts['graph_calls']=cache._LIMIT
    assert graph(cache,inputs={'weather':1})==graph({},inputs={'weather':1})
    r=cache.observations()
    assert r['counts']['graph_calls']==cache._LIMIT and r['counters_saturated']


def test_invalid_graph_is_aborted_without_a_model_attempt():
    cache=NumericalCache()
    with pytest.raises(ValueError):graph(cache,scenarios=[dict(scenario_id='same',inputs={})]*2)
    c=cache.observations()['counts']
    assert c['graph_aborted']==1 and c['missing_dependencies']==2
    assert c['inference_attempts']==0


def test_nested_graph_shares_one_encoded_byte_budget(monkeypatch):
    from household import forecast_graph as module
    cache = NumericalCache()
    one = len(canonical({'value': 2}))
    monkeypatch.setattr(module, 'MAX_NUMERICAL_CACHE_BYTES', 2 * one)
    def nested(_):
        graph(cache, inputs={'weather': 2}, evaluate=lambda inputs: 2)
        return 2
    with pytest.raises(ValueError, match='cache byte budget'):
        graph(cache, inputs={'weather': 1}, evaluate=nested)
    assert sum(map(len, cache.values())) == 2 * one
    assert len(cache) == 2
    # Both completed inner evaluations remain reusable at the exact limit.
    graph(cache, inputs={'weather': 2}, evaluate=lambda _: pytest.fail('unexpected inference'))


def test_oversized_graph_result_never_enters_cache(monkeypatch):
    from household import forecast_graph as module
    monkeypatch.setattr(module, 'MAX_NUMERICAL_CACHE_BYTES', 70)
    for cache in ({}, NumericalCache()):
        with pytest.raises(ValueError, match='cache byte budget'):
            graph(cache, inputs={'weather': 1}, evaluate=lambda _: 'x'*70)
        assert not cache

def test_nested_byte_refusal_aborts_outer_graph(monkeypatch):
    from household import forecast_graph as module
    monkeypatch.setattr(module, 'MAX_NUMERICAL_CACHE_BYTES', 4)
    cache = NumericalCache()
    def nested(_):
        return graph(cache, inputs={'weather': 2})
    with pytest.raises(module.NumericalCacheExhausted):
        graph(cache, inputs={'weather': 1}, evaluate=nested)
    assert cache.observations()['counts']['graph_aborted'] == 2
    assert not cache
