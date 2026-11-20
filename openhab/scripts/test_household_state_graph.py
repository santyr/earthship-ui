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

    def test_failed_thermal_keeps_weather_pv(self):
        calls=[]
        def unavailable(inputs):raise ValueError('thermal input unavailable')
        models={'thermal':{'model_id':'t','dependencies':[],'evaluate':unavailable},
            'thermal_advice':{'model_id':'a','dependencies':['thermal'],'evaluate':lambda d:calls.append('advice')},
            'weather':{'model_id':'w','dependencies':[],'evaluate':lambda d:42},
            'pv':{'model_id':'p','dependencies':['weather'],'evaluate':lambda d:d['weather'] / 2}}
        result=evaluate_forecast_products(selected_inputs={},initial_state={},
            scenarios=[{'scenario_id':'baseline','inputs':{}}],configuration={},models=models,cache={},guard=lambda:None)['baseline']
        self.assertEqual(result['thermal']['reason'],'model_evaluation_failed')
        self.assertEqual(result['thermal_advice']['reason'],'required_dependency_unavailable')
        self.assertEqual(result['weather']['value'],42);self.assertEqual(result['pv']['value'],21);self.assertEqual(calls,[])

    def test_each_numeric_key_once(self):
        calls=[];cache={}
        models={'pv':{'model_id':'pv1','dependencies':['weather'],'evaluate':lambda d:(calls.append(d) or 2)}}
        args=dict(selected_inputs={'weather':1,'unrelated':2},initial_state={},scenarios=[{'scenario_id':'baseline','inputs':{}}],configuration={},models=models,cache=cache,guard=lambda:None)
        a=evaluate_forecast_products(**args);args['selected_inputs']['unrelated']=3;b=evaluate_forecast_products(**args)
        self.assertEqual(a,b);self.assertEqual(len(calls),1)
        evaluate_forecast_products(**{**args,'cache':{}});self.assertEqual(len(calls),2)
    def test_verification_replay_separate(self):
        from household.forecast_graph import NumericalCache
        serving, audit = NumericalCache(), NumericalCache()
        def run(cache):
            return evaluate_forecast_products(selected_inputs={'weather':3}, initial_state={},
                scenarios=[dict(scenario_id='baseline',inputs={})], configuration={},
                models={'pv':dict(model_id='array1',runtime_id='r1',dependencies=['weather'],
                                  evaluate=lambda data: data['weather'] * 2)}, cache=cache, guard=lambda:None)
        expected=run(serving)
        self.assertEqual(run(serving), expected)
        self.assertEqual(run(audit), expected)
        self.assertEqual(serving.observations()['counts']['inference_attempts'], 1)
        self.assertEqual(serving.observations()['counts']['cache_hits'], 1)
        self.assertEqual(audit.observations()['counts']['inference_attempts'], 1)
        self.assertEqual(audit.observations()['counts']['cache_hits'], 0)

    def test_behavior_change_invalidates_dependents(self):
        from collections import Counter
        calls=Counter()
        def model(name, dependencies, calculate):
            def evaluate(data):
                calls[name] += 1
                return calculate(data)
            return dict(model_id=name, dependencies=dependencies, evaluate=evaluate)
        models={'pv':model('pv',['weather'],lambda d:d['weather']),
                'load':model('load',['night_load'],lambda d:d['night_load']),
                'balance':model('balance',['pv','load'],lambda d:d['pv']-d['load'])}
        scenarios=[dict(scenario_id=s,inputs={'night_load':k}) for s,k in [('baseline',2),('conserve',1)]]
        result=evaluate_forecast_products(selected_inputs={'weather':4},initial_state={},scenarios=scenarios,
            configuration={},models=models,cache={},guard=lambda:None)
        self.assertEqual(calls, {'pv':1,'load':2,'balance':2})
        self.assertEqual(result['baseline']['pv'],result['conserve']['pv'])
        self.assertEqual([result[s]['balance']['value'] for s in ('baseline','conserve')],[2,3])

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
