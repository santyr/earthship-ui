import unittest
from household.forecast_graph import evaluate_forecast_products
from household.forecast_views import summarize_forecast
from household.forecast_contracts import seal_product,seal_bundle,validate_forecast_bundle
class Graph(unittest.TestCase):
    def test_post_inference_guard_failure_aborts_without_caching(self):
        for error in (ValueError('source changed'), ArithmeticError('deadline refused')):
            with self.subTest(error=type(error).__name__):
                calls=[];cache={}
                def evaluate(inputs):
                    calls.append('weather');return 2
                def guard():
                    if calls:raise error
                models={'weather':{'model_id':'w','dependencies':[],'evaluate':evaluate}}
                with self.assertRaises(type(error)) as caught:
                    evaluate_forecast_products(selected_inputs={},initial_state={},
                        scenarios=[{'scenario_id':'baseline','inputs':{}}],configuration={},
                        models=models,cache=cache,guard=guard)
                self.assertIs(caught.exception,error)
                self.assertEqual(calls,['weather']);self.assertEqual(cache,{})

    def test_failed_inference_still_checks_publication_guard(self):
        calls=[];failure=ValueError('publication expired')
        def evaluate(inputs):
            calls.append('weather');raise ValueError('weather unavailable')
        def guard():
            if calls:raise failure
        with self.assertRaises(ValueError) as caught:
            evaluate_forecast_products(selected_inputs={},initial_state={},
                scenarios=[{'scenario_id':'baseline','inputs':{}}],configuration={},
                models={'weather':{'model_id':'w','dependencies':[],'evaluate':evaluate}},cache={},guard=guard)
        self.assertIs(caught.exception,failure)

    def test_model_failure_only_withholds_its_descendants(self):
        calls=[]
        def unavailable(inputs):raise ValueError('thermal input unavailable')
        models={'thermal':{'model_id':'t','dependencies':[],'evaluate':unavailable},
            'thermal_advice':{'model_id':'a','dependencies':['thermal'],'evaluate':lambda d:calls.append('advice')},
            'weather':{'model_id':'w','dependencies':[],'evaluate':lambda d:42}}
        result=evaluate_forecast_products(selected_inputs={},initial_state={},
            scenarios=[{'scenario_id':'baseline','inputs':{}}],configuration={},models=models,cache={},guard=lambda:None)['baseline']
        self.assertEqual(result['thermal']['reason'],'model_evaluation_failed')
        self.assertEqual(result['thermal_advice']['reason'],'required_dependency_unavailable')
        self.assertEqual(result['weather']['value'],42);self.assertEqual(calls,[])

    def test_each_numeric_key_once_and_independent_replay_separate(self):
        calls=[];cache={}
        models={'pv':{'model_id':'pv1','dependencies':['weather'],'evaluate':lambda d:(calls.append(d) or 2)}}
        args=dict(selected_inputs={'weather':1,'unrelated':2},initial_state={},scenarios=[{'scenario_id':'baseline','inputs':{}}],configuration={},models=models,cache=cache,guard=lambda:None)
        a=evaluate_forecast_products(**args);args['selected_inputs']['unrelated']=3;b=evaluate_forecast_products(**args)
        self.assertEqual(a,b);self.assertEqual(len(calls),1)
        evaluate_forecast_products(**{**args,'cache':{}});self.assertEqual(len(calls),2)
    def test_missing_thermal_does_not_erase_pv(self):
        models={'pv':{'model_id':'pv1','dependencies':['weather'],'evaluate':lambda d:2},'thermal':{'model_id':'t1','dependencies':['missing'],'evaluate':lambda d:3}}
        v=evaluate_forecast_products(selected_inputs={'weather':1},initial_state={},scenarios=[{'scenario_id':'baseline','inputs':{}}],configuration={},models=models,cache={},guard=lambda:None)
        self.assertEqual(v['baseline']['pv']['value'],2);self.assertEqual(v['baseline']['thermal']['status'],'unavailable')
    def test_interval_sum_and_partial_interval(self):
        p={'unit':'kWh','temporal_kind':'interval_total','intervals':[{'start':'2026-10-31T10:00:00Z','end':'2026-10-31T11:00:00Z','value':2},{'start':'2026-10-31T11:00:00Z','end':'2026-10-31T12:00:00Z','value':3}]}
        self.assertEqual(summarize_forecast([p],scenario_id='baseline',start='2026-10-31T10:00:00Z',end='2026-10-31T12:00:00Z',timezone='America/Denver')['total'],5)
        with self.assertRaises(ValueError):summarize_forecast([p],scenario_id='baseline',start='2026-10-31T10:30:00Z',end='2026-10-31T12:00:00Z',timezone='America/Denver')
    def test_remaining_local_day_clips_native_constant_power_and_dst_is_elapsed(self):
        from household.forecast_views import remaining_local_day_intervals
        rows=[{'start':'2026-11-01T05:59:00Z','end':'2026-11-01T06:01:00Z','value':2}]
        result=remaining_local_day_intervals(rows,origin=rows[0]['start'],timezone='America/Denver',distribution='uniform_within_native_step')
        self.assertEqual(result[0]['value'],1)
        # Nov 1's America/Denver midnight-to-midnight lasts 25 elapsed hours.
        rows=[{'start':'2026-11-01T06:00:00Z','end':'2026-11-02T06:00:00Z','value':24}]
        self.assertIsNone(remaining_local_day_intervals(rows,origin=rows[0]['start'],timezone='America/Denver',distribution='uniform_within_native_step'))
    def test_failed_output_cannot_silently_reuse_a_selected_input_with_same_name(self):
        with self.assertRaises(ValueError):evaluate_forecast_products(selected_inputs={'pv':123},initial_state={},scenarios=[{'scenario_id':'baseline','inputs':{}}],configuration={},models={'pv':{'model_id':'p','dependencies':['missing'],'evaluate':lambda d:0}},cache={},guard=lambda:None)


def test_unavailable_model_is_evaluated_once_per_key_and_opportunity():
    from household.forecast_graph import NumericalCache
    attempts = []
    def evaluate(inputs):
        attempts.append(inputs['irradiance'])
        if len(attempts) == 1:
            raise ArithmeticError('fixture failure')
        return 0 if inputs['irradiance'] == 0 else 8
    args = dict(selected_inputs={}, initial_state={}, configuration={}, guard=lambda: None,
                models={
                    'pv': dict(model_id='pv', runtime_id='v1', dependencies=['irradiance'], evaluate=evaluate),
                    'storage': dict(model_id='store', dependencies=['pv'], evaluate=lambda d: d['pv'] + 1),
                    'air': dict(model_id='thermal', dependencies=[], evaluate=lambda d: 70)},
                scenarios=[dict(scenario_id=name, inputs=dict(irradiance=power))
                           for name, power in [('a', 100), ('b', 100), ('c', 0)]])
    cache = NumericalCache()
    values = evaluate_forecast_products(**args, cache=cache)
    assert attempts == [100, 0]
    assert values['a'] == values['b']
    assert values['b']['pv']['reason'] == 'model_evaluation_failed'
    assert values['b']['storage']['reason'] == 'required_dependency_unavailable'
    assert values['b']['air']['value'] == 70
    assert values['c']['storage']['value'] == 1
    assert evaluate_forecast_products(**args, cache=cache) == values
    assert attempts == [100, 0]
    failed, = [n for n in cache.observations()['nodes'] if n['inference_failed']]
    assert failed['inference_attempts'] == 1 and failed['cache_hits'] == 3
    assert evaluate_forecast_products(**args, cache=NumericalCache())['a']['pv']['value'] == 8
    assert attempts == [100, 0, 100, 0]


def test_failure_reuse_checks_guards_and_storage_capacity(monkeypatch):
    import pytest
    from household import forecast_graph as graph
    attempts = []
    def fail(inputs):
        attempts.append(True)
        raise ValueError('fixture private error')
    def refuse():
        raise TimeoutError('expired')
    cache = graph.NumericalCache()
    args = dict(selected_inputs={}, initial_state={}, configuration={}, cache=cache,
                models={'pv': dict(model_id='pv', dependencies=[], evaluate=fail)},
                scenarios=[dict(scenario_id='a', inputs={})])
    with pytest.raises(TimeoutError):
        evaluate_forecast_products(**args, guard=lambda: refuse() if attempts else None)
    assert not cache
    with monkeypatch.context() as patch:
        patch.setattr(graph, 'MAX_NUMERICAL_CACHE_BYTES', 1)
        with pytest.raises(graph.NumericalCacheExhausted):
            evaluate_forecast_products(**args, guard=lambda: None)
    assert not cache
    evaluate_forecast_products(**args, guard=lambda: None)
    assert all(b'private' not in v for v in cache.values())
    with pytest.raises(TimeoutError):
        evaluate_forecast_products(**args, guard=refuse)
    assert len(attempts) == 3
