import unittest,copy
from household.scenarios import evaluate_household_scenarios
class Scenarios(unittest.TestCase):
    def test_unknown_joint_effect_never_calls_numeric_adapter_or_mutates_spec(self):
        calls=[];specs=[{'scenario_id':'baseline','input_snapshot_id':'a'*64,'inputs':{}},
          {'scenario_id':'shade','input_snapshot_id':'a'*64,'inputs':{'action_schedule':[{'entity_id':'front','domain':'shade','start':'2026-10-31T12:00:00Z','end':'2026-10-31T18:00:00Z','effect_qualified':False}]}}]
        before=copy.deepcopy(specs)
        v=evaluate_household_scenarios(snapshot={'snapshot_id':'a'*64},selected_inputs={},scenario_specs=specs,models={'thermal':{'model_id':'t','dependencies':['action_schedule'],'evaluate':lambda d:calls.append(d)}},policy={},cache={},guard=lambda:None)
        self.assertEqual(calls,[{'action_schedule':[]}]);self.assertIsNone(v['shade']['joint_effect']['value']);self.assertEqual(specs,before)
    def test_baseline_and_eight_scenario_bound(self):
        with self.assertRaises(ValueError):evaluate_household_scenarios(snapshot={'snapshot_id':'a'*64},selected_inputs={},scenario_specs=[],models={},policy={},cache={},guard=lambda:None)
    def test_unknown_coupling_keeps_baseline_but_withholds_alternative(self):
        for domain,models in [('fan',{'thermal':{'model_id':'t','dependencies':['action_schedule'],'evaluate':lambda d:72}}),
                              ('shade',{'thermal':{'model_id':'t','dependencies':[],'evaluate':lambda d:72}})]:
            specs=[{'scenario_id':'baseline','input_snapshot_id':'a'*64,'inputs':{}},
                   {'scenario_id':'change','input_snapshot_id':'a'*64,'inputs':{'action_schedule':[{'entity_id':'device','domain':domain,'start':'2026-10-31T12:00:00Z','end':'2026-10-31T13:00:00Z','effect_qualified':True}]}}]
            result=evaluate_household_scenarios(snapshot={'snapshot_id':'a'*64},selected_inputs={},scenario_specs=specs,models=models,policy={},cache={},guard=lambda:None)
            self.assertEqual(result['baseline']['thermal']['status'],'available')
            self.assertIsNone(result['change']['joint_effect']['value'])

    def test_fan_schedule_updates_demand_and_thermal_and_reuses_array_pv(self):
        calls=[]
        def model(name,deps,fn):
            def evaluate(value):calls.append(name);return fn(value)
            return {'model_id':name,'dependencies':deps,'evaluate':evaluate}
        models={'pv':model('pv',['weather'],lambda d:5),
                'controls':model('controls',['action_schedule'],lambda d:bool(d['action_schedule'])),
                'demand':model('demand',['action_schedule','charge_context'],lambda d:4 if d['action_schedule'] else 10),
                'thermal':model('thermal',['controls','charge_context'],lambda d:74 if d['controls'] else 72)}
        charge={'phase':'absorption','completion':'unknown'}
        specs=[{'scenario_id':'baseline','input_snapshot_id':'a'*64,'inputs':{}},
               {'scenario_id':'fan_off','input_snapshot_id':'a'*64,'inputs':{'action_schedule':[{'entity_id':'fan1','domain':'fan','start':'2026-10-31T12:00:00Z','end':'2026-10-31T13:00:00Z','effect_qualified':True}]}}]
        result=evaluate_household_scenarios(snapshot={'snapshot_id':'a'*64},selected_inputs={'weather':{},'charge_context':charge},scenario_specs=specs,models=models,policy={},cache={},guard=lambda:None)
        self.assertEqual(result['fan_off']['demand']['value'],4);self.assertEqual(result['fan_off']['thermal']['value'],74)
        self.assertEqual(result['baseline']['demand']['value'],10);self.assertEqual(calls.count('pv'),1)
        self.assertEqual(charge,{'phase':'absorption','completion':'unknown'})

    def test_conflicting_schedule_and_duplicate_baseline_are_refused(self):
        baseline={'scenario_id':'baseline','input_snapshot_id':'a'*64,'inputs':{}}
        action={'entity_id':'fan1','domain':'fan','start':'2026-10-31T12:00:00Z','end':'2026-10-31T13:00:00Z','effect_qualified':True}
        for specs in ([baseline,copy.deepcopy(baseline)],[baseline,{'scenario_id':'conflict','input_snapshot_id':'a'*64,'inputs':{'action_schedule':[action,copy.deepcopy(action)]}}]):
            with self.assertRaises(ValueError):evaluate_household_scenarios(snapshot={'snapshot_id':'a'*64},selected_inputs={},scenario_specs=specs,models={},policy={},cache={},guard=lambda:None)

    def test_indoor_shade_cannot_change_array_pv_without_qualified_link(self):
        specs=[{'scenario_id':'baseline','input_snapshot_id':'a'*64,'inputs':{}},
               {'scenario_id':'shade','input_snapshot_id':'a'*64,'inputs':{'action_schedule':[{'entity_id':'front','domain':'shade','start':'2026-10-31T12:00:00Z','end':'2026-10-31T13:00:00Z','effect_qualified':True}]}}]
        models={name:{'model_id':name,'dependencies':['action_schedule'],'evaluate':lambda d:1} for name in ('thermal','array_pv')}
        r=evaluate_household_scenarios(snapshot={'snapshot_id':'a'*64},selected_inputs={},scenario_specs=specs,models=models,policy={},cache={},guard=lambda:None)
        self.assertIsNone(r['shade']['joint_effect']['value'])

    def test_unknown_fan_effect_preserves_only_independent_baseline_products(self):
        calls = []
        def model(name, dependencies):
            def evaluate(inputs):
                calls.append(name)
                return {'series': [1]}
            return {'model_id': name, 'dependencies': dependencies, 'evaluate': evaluate}

        models = {
            'weather': model('weather', ['station']),
            'geometry': model('geometry', ['sky']),
            'thermal': model('thermal', ['action_schedule']),
            'demand': model('demand', []),
            'array_pv': model('array_pv', ['geometry']),
            'pv': model('pv', ['demand']),
        }
        fan = {'entity_id': 'fan1', 'domain': 'fan', 'start': '2026-10-31T12:00:00Z',
               'end': '2026-10-31T13:00:00Z', 'effect_qualified': False}
        specs = [
            {'scenario_id': 'baseline', 'input_snapshot_id': 'a'*64, 'inputs': {'sky': True}},
            {'scenario_id': 'fan_off', 'input_snapshot_id': 'a'*64,
             'inputs': {'sky': 1, 'action_schedule': [fan]}},
        ]
        result = evaluate_household_scenarios(snapshot={'snapshot_id': 'a'*64},
            selected_inputs={'station': 'original'}, scenario_specs=specs, models=models,
            policy={}, cache={}, guard=lambda: None)
        partial = result['fan_off']
        self.assertEqual(set(partial), {'weather', 'joint_effect'})
        self.assertEqual(partial['weather'], result['baseline']['weather'])
        self.assertIsNone(partial['joint_effect']['value'])
        self.assertCountEqual(calls, models.keys())
        partial['weather']['value']['series'].append(2)
        self.assertEqual(result['baseline']['weather']['value']['series'], [1])
