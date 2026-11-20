import unittest,copy
from household.scenarios import evaluate_household_scenarios
class Scenarios(unittest.TestCase):
    def test_unknown_joint_effect_never_calls_numeric_adapter_or_mutates_spec(self):
        calls=[];specs=[{'scenario_id':'baseline','input_snapshot_id':'a'*64,'inputs':{}},
          {'scenario_id':'shade','input_snapshot_id':'a'*64,'inputs':{'action_schedule':[{'entity_id':'front','domain':'shade','start':'2026-10-31T12:00:00Z','end':'2026-10-31T18:00:00Z','effect_qualified':False}]}}]
        before=copy.deepcopy(specs)
        v=evaluate_household_scenarios(snapshot={'snapshot_id':'a'*64},selected_inputs={},scenario_specs=specs,models={'thermal':{'model_id':'t','dependencies':['action_schedule'],'evaluate':lambda d:calls.append(d)}},policy={},cache={},guard=lambda:None)
        self.assertEqual(calls,[{'action_schedule':[]}]);self.assertIsNone(v['shade']['joint_effect']['value']);self.assertEqual(specs,before)
    def test_eight_scenario_bound(self):
        with self.assertRaises(ValueError):evaluate_household_scenarios(snapshot={'snapshot_id':'a'*64},selected_inputs={},scenario_specs=[],models={},policy={},cache={},guard=lambda:None)
        specs = [{'scenario_id': name, 'input_snapshot_id': 'a'*64, 'inputs': {}}
                 for name in ['baseline', *(f'case{i}' for i in range(8))]]
        def run(rows):
            return evaluate_household_scenarios(snapshot={'snapshot_id': 'a'*64},
                selected_inputs={}, scenario_specs=rows, models={}, policy={}, cache={}, guard=lambda: None)
        self.assertEqual(len(run(specs[:8])), 8)
        with self.assertRaises(ValueError):
            run(specs)
        with self.assertRaises(ValueError):
            run(specs[1:])

    def test_baseline_always_present(self):
        common = {'input_snapshot_id':'a'*64, 'inputs':{}}
        alternative = dict(common, scenario_id='conserve')
        baseline = dict(common, scenario_id='baseline')
        def run(specs):
            return evaluate_household_scenarios(snapshot={'snapshot_id':'a'*64}, selected_inputs={},
                scenario_specs=specs, models={}, policy={}, cache={}, guard=lambda:None)
        self.assertEqual(set(run([alternative, baseline])), {'baseline','conserve'})
        with self.assertRaisesRegex(ValueError,'baseline'):
            run([alternative])

    def test_unknown_coupling_blocks_numeric_benefit(self):
        for domain,models in [('fan',{'thermal':{'model_id':'t','dependencies':['action_schedule'],'evaluate':lambda d:72}}),
                              ('shade',{'thermal':{'model_id':'t','dependencies':[],'evaluate':lambda d:72}})]:
            specs=[{'scenario_id':'baseline','input_snapshot_id':'a'*64,'inputs':{}},
                   {'scenario_id':'change','input_snapshot_id':'a'*64,'inputs':{'action_schedule':[{'entity_id':'device','domain':domain,'start':'2026-10-31T12:00:00Z','end':'2026-10-31T13:00:00Z','effect_qualified':True}]}}]
            result=evaluate_household_scenarios(snapshot={'snapshot_id':'a'*64},selected_inputs={},scenario_specs=specs,models=models,policy={},cache={},guard=lambda:None)
            self.assertEqual(result['baseline']['thermal']['status'],'available')
            self.assertIsNone(result['change']['joint_effect']['value'])

    def test_fan_off_updates_demand_and_thermal(self):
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
        self.assertEqual(result['baseline']['thermal']['value'],72)
        self.assertEqual(result['fan_off']['pv'],result['baseline']['pv'])
        self.assertEqual(charge,{'phase':'absorption','completion':'unknown'})

    def test_conflicting_schedule_and_duplicate_baseline_are_refused(self):
        baseline={'scenario_id':'baseline','input_snapshot_id':'a'*64,'inputs':{}}
        action={'entity_id':'fan1','domain':'fan','start':'2026-10-31T12:00:00Z','end':'2026-10-31T13:00:00Z','effect_qualified':True}
        for specs in ([baseline,copy.deepcopy(baseline)],[baseline,{'scenario_id':'conflict','input_snapshot_id':'a'*64,'inputs':{'action_schedule':[action,copy.deepcopy(action)]}}]):
            with self.assertRaises(ValueError):evaluate_household_scenarios(snapshot={'snapshot_id':'a'*64},selected_inputs={},scenario_specs=specs,models={},policy={},cache={},guard=lambda:None)

    def test_indoor_shade_cannot_change_array_pv_without_qualified_link(self):
        specs=[{'scenario_id':'baseline','input_snapshot_id':'a'*64,'inputs':{}},
               {'scenario_id':'shade','input_snapshot_id':'a'*64,'inputs':{'action_schedule':[{'entity_id':'front','domain':'shade','start':'2026-10-31T12:00:00Z','end':'2026-10-31T13:00:00Z','effect_qualified':True}]}}]
        for pv_node in ('pv', 'array_pv', 'potential_pv'):
            with self.subTest(pv_node=pv_node):
                models = {
                    'thermal': {'model_id': 'thermal', 'dependencies': ['action_schedule'],
                                'evaluate': lambda d: len(d['action_schedule'])},
                    pv_node: {'model_id': pv_node, 'dependencies': ['thermal'],
                              'evaluate': lambda d: d['thermal']},
                }
                def run(policy):
                    return evaluate_household_scenarios(snapshot={'snapshot_id':'a'*64},
                        selected_inputs={}, scenario_specs=specs, models=models,
                        policy=policy, cache={}, guard=lambda:None)
                refused = run({})['shade']
                self.assertIsNone(refused['joint_effect']['value'])
                self.assertNotIn(pv_node, refused)
                qualified = run({'shade_array_link_qualified': True})
                self.assertEqual(qualified['baseline'][pv_node]['value'], 0)
                self.assertEqual(qualified['shade'][pv_node]['value'], 1)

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

    def test_missing_runtime_fan_dependency_withholds_joint_benefit(self):
        snapshot = {'snapshot_id': 'a' * 64}
        fan = {'domain': 'fan', 'entity_id': 'fan1', 'value': 'OFF',
               'start': '2026-10-31T12:00:00Z', 'end': '2026-10-31T13:00:00Z',
               'effect_qualified': True}
        specs = [{'scenario_id': name, 'input_snapshot_id': snapshot['snapshot_id'],
                  'inputs': {'action_schedule': schedule}}
                 for name, schedule in [('baseline', []), ('fan_off', [fan])]]
        models = {
            'weather': {'model_id': 'weather', 'dependencies': [], 'evaluate': lambda d: 70},
            'thermal': {'model_id': 'thermal', 'dependencies': ['action_schedule'],
                        'evaluate': lambda d: 71 if d['action_schedule'] else 70},
            'demand': {'model_id': 'demand', 'dependencies': ['action_schedule', 'fan_watts'],
                       'evaluate': lambda d: d['fan_watts']},
        }
        result = evaluate_household_scenarios(snapshot=snapshot, selected_inputs={},
            scenario_specs=specs, models=models, policy={}, cache={}, guard=lambda: None)
        alternative = result['fan_off']
        self.assertEqual(alternative['weather'], result['baseline']['weather'])
        self.assertEqual(alternative['demand']['reason'], 'required_dependency_unavailable')
        self.assertEqual(alternative['thermal']['value'], 71)
        self.assertEqual(alternative['joint_effect'], {
            'status': 'unavailable', 'reason': 'required_scenario_product_unavailable', 'value': None})
        self.assertNotIn('joint_effect', result['baseline'])

        # Even a successful alternative needs an available baseline for a comparison.
        def demand(inputs):
            if not inputs['action_schedule']:
                raise ValueError('baseline fan power unavailable')
            return 0

        models['demand'] = {'model_id': 'conditional-demand', 'dependencies': ['action_schedule'],
                            'evaluate': demand}
        models['joint_effect'] = {'model_id': 'joint', 'dependencies': ['demand', 'thermal'],
                                  'evaluate': lambda d: 12}
        models['tradeoff'] = {'model_id': 'tradeoff', 'dependencies': ['joint_effect'],
                              'evaluate': lambda d: d['joint_effect']}
        result = evaluate_household_scenarios(snapshot=snapshot, selected_inputs={},
            scenario_specs=specs, models=models, policy={}, cache={}, guard=lambda: None)
        self.assertEqual(result['baseline']['demand']['reason'], 'model_evaluation_failed')
        self.assertEqual(result['fan_off']['demand']['value'], 0)
        self.assertIsNone(result['fan_off']['joint_effect']['value'])
        self.assertIsNone(result['fan_off']['tradeoff']['value'])

    def test_fan_energy_thermal_schedule_same(self):
        schedule = [{'domain':'fan','entity_id':'fan1','value':'OFF','effect_qualified':True,
                     'start':'2026-11-01T01:00:00-06:00','end':'2026-11-01T01:00:00-07:00'}]
        specs = [dict(scenario_id=name, input_snapshot_id='a'*64, inputs={'action_schedule': actions})
                 for name,actions in [('baseline',[]),('fall_back_hour',schedule)]]
        models = {name:dict(model_id=name, dependencies=['action_schedule'],
                            evaluate=lambda inputs:inputs['action_schedule'])
                  for name in ['demand','thermal']}
        results=evaluate_household_scenarios(snapshot={'snapshot_id':'a'*64},selected_inputs={},
            scenario_specs=specs,models=models,policy={},cache={},guard=lambda:None)
        for name in models:
            self.assertEqual(results['fall_back_hour'][name]['value'], schedule)
            self.assertEqual(results['baseline'][name]['value'], [])

    def test_already_off_fan_preserves_interval_load_and_thermal_products(self):
        # Synthetic baseline intervals exercise schedule composition and cache identity.
        # A current switch reading alone cannot provide this forecast baseline.
        hours = [f'2026-10-31T{hour}:00:00Z' for hour in (12, 13, 14, 15)]
        original = list(zip(hours[:3], ['OFF', 'ON', 'ON']))
        def fan_states(inputs):
            schedule = inputs['action_schedule']
            return [next((a['value'] for a in schedule if a['entity_id'] == 'fan1'
                          and a['start'] <= at < a['end']), state)
                    for at, state in inputs['original_fan_states']]
        models = {
            'fan_states': {'model_id': 'test-fan', 'dependencies': ['action_schedule', 'original_fan_states'],
                           'evaluate': fan_states},
            'demand': {'model_id': 'test-load', 'dependencies': ['fan_states'],
                       'evaluate': lambda d: [100 + 20 * (s == 'ON') for s in d['fan_states']]},
            'thermal': {'model_id': 'test-thermal', 'dependencies': ['fan_states'],
                        'evaluate': lambda d: [71 - (s == 'ON') for s in d['fan_states']]},
        }
        def spec(name, end=None):
            action = {'entity_id': 'fan1', 'domain': 'fan', 'value': 'OFF', 'effect_qualified': True,
                      'start': hours[0], 'end': end}
            return {'input_snapshot_id': 'a'*64, 'scenario_id': name,
                    'inputs': {'action_schedule': [action] if end else []}}
        results = evaluate_household_scenarios(snapshot={'snapshot_id': 'a'*64},
            selected_inputs={'original_fan_states': original},
            scenario_specs=[spec('baseline'), spec('already_off', hours[1]), spec('overlap', hours[2])],
            policy={}, models=models, cache={}, guard=lambda: None)
        for name in ('demand', 'thermal'):
            self.assertEqual(results['already_off'][name], results['baseline'][name])
        self.assertEqual(results['baseline']['demand']['value'], [100, 120, 120])
        self.assertEqual(results['overlap']['demand']['value'], [100, 100, 120])
        self.assertEqual(results['baseline']['thermal']['value'], [71, 70, 70])
        self.assertEqual(results['overlap']['thermal']['value'], [71, 71, 70])

    def test_no_action_feedback_recursion(self):
        def evaluate(_):
            self.fail('a forecast that feeds its controller cannot be evaluated')

        models = {
            'controls': {'model_id': 'test-controller', 'dependencies': ['thermal', 'action_schedule'],
                         'evaluate': evaluate},
            'thermal': {'model_id': 'test-temperature', 'dependencies': ['controls'],
                        'evaluate': evaluate},
        }
        specs = [{'scenario_id': 'baseline', 'input_snapshot_id': 'a'*64, 'inputs': {}}]
        cache = {}
        with self.assertRaisesRegex(ValueError, 'cyclic numerical graph'):
            evaluate_household_scenarios(snapshot={'snapshot_id': 'a'*64},
                selected_inputs={}, scenario_specs=specs, models=models, policy={}, cache=cache,
                guard=lambda: None)
        self.assertEqual(cache, {})

    def test_joint_effects_not_summed(self):
        # Synthetic responses deliberately include a fan/shade interaction.
        def action(entity, domain, value):
            return {'entity_id': entity, 'domain': domain, 'value': value,
                    'start': '2026-10-31T12:00:00Z', 'end': '2026-10-31T13:00:00Z',
                    'effect_qualified': True}
        fan = action('fan1', 'fan', 'ON')
        shade = action('front', 'shade', 'CLOSED')
        schedules = {'baseline': [], 'fan': [fan], 'shade': [shade], 'combined': [fan, shade]}
        specs = [{'scenario_id': name, 'input_snapshot_id': 'a'*64, 'inputs': {'action_schedule': rows}}
                 for name, rows in schedules.items()]
        def thermal(inputs):
            actions = {a['domain']: a['value'] for a in inputs['action_schedule']}
            fan_on = actions.get('fan') == 'ON'
            shade_closed = actions.get('shade') == 'CLOSED'
            return 80 - 3*shade_closed - (1 if shade_closed else 4)*fan_on
        def demand(inputs):
            return 50 + 20*any(a['domain'] == 'fan' and a['value'] == 'ON'
                               for a in inputs['action_schedule'])
        models = {name: {'model_id': name, 'dependencies': ['action_schedule'], 'evaluate': fn}
                  for name, fn in [('thermal', thermal), ('demand', demand)]}
        results = evaluate_household_scenarios(snapshot={'snapshot_id': 'a'*64}, selected_inputs={},
            scenario_specs=specs, policy={}, models=models, cache={}, guard=lambda: None)
        self.assertEqual({name: (row['thermal']['value'], row['demand']['value'])
                          for name, row in results.items()},
                         {'baseline': (80, 50), 'fan': (76, 70), 'shade': (77, 50),
                          'combined': (76, 70)})
