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


class JointScheduleTests(unittest.TestCase):
    def setUp(self):
        self.base = dict(scenario_id='baseline', input_snapshot_id='a'*64, inputs={})
        self.action = dict(entity_id='fan', domain='fan', start='2026-10-31T12:00:00Z',
                           end='2026-10-31T13:00:00Z', effect_qualified=True)
        self.change = dict(self.base, scenario_id='change', inputs={'action_schedule':[self.action]})
        self.models = {name: dict(model_id=name, dependencies=['action_schedule'],
                                  evaluate=lambda d: 1 if d['action_schedule'] else 2)
                       for name in ('demand', 'thermal')}

    def run_case(self, specs=None, **inputs):
        return evaluate_household_scenarios(snapshot={'snapshot_id':'a'*64}, selected_inputs=inputs,
            scenario_specs=specs if specs is not None else [self.base,self.change],
            models=self.models, policy={}, cache={}, guard=lambda:None)

    def test_failed_or_missing_side_blocks_joint_benefit_in_both_directions(self):
        for failing_baseline in (True, False):
            for mode in ('error','null','missing'):
                def evaluate(data):
                    if bool(data['action_schedule']) == failing_baseline:
                        return 72
                    if mode == 'error':
                        raise ValueError('unknown opening')
                    return None
                self.models['thermal']['evaluate'] = evaluate
                self.models['thermal']['dependencies'] = ['action_schedule'] + (['openings'] if mode=='missing' else [])
                with self.subTest(mode=mode, baseline=failing_baseline):
                    result = self.run_case()
                    self.assertEqual(result['baseline']['demand']['value'],2)
                    self.assertEqual(set(result['change']),{'joint_effect'})
                    self.assertIsNone(result['change']['joint_effect']['value'])

    def test_joint_effect_requires_a_number_before_explaining_either_side(self):
        for invalid in (False, '', [], {}, {'status': 'available'}, {'value': False},
                        {'status': 'unavailable', 'value': 0}):
            for failing_demand in (1, 2):
                with self.subTest(invalid=invalid, failing_demand=failing_demand):
                    calls = []
                    self.models['joint_effect'] = dict(
                        model_id='joint', dependencies=['demand'],
                        evaluate=lambda d: invalid if d['demand'] == failing_demand else 0)
                    self.models['story'] = dict(
                        model_id='story', dependencies=['joint_effect'],
                        evaluate=lambda d: calls.append(d['joint_effect']) or 'supported')
                    result = self.run_case()
                    self.assertEqual(calls, [0] if failing_demand == 1 else [])
                    change = result['change']
                    self.assertNotIn('story', change)
                    self.assertEqual(change['joint_effect'], dict(
                        status='unavailable', reason='joint_effect_unavailable', value=None))

    def test_explicit_zero_and_negative_joint_effect_reach_the_explanation(self):
        for value in (0, -0.25, {'status': 'available', 'value': 0}):
            with self.subTest(value=value):
                self.models['joint_effect'] = dict(
                    model_id='joint', dependencies=['demand'], evaluate=lambda d: value)
                self.models['story'] = dict(
                    model_id='story', dependencies=['joint_effect'], evaluate=lambda d: 'supported')
                result = self.run_case()
                for side in ('baseline', 'change'):
                    self.assertEqual(result[side]['joint_effect']['value'], value)
                    self.assertEqual(result[side]['story']['value'], 'supported')

    def test_unavailable_baseline_comparison_stops_explanations(self):
        calls=[]
        self.models['joint_effect']=dict(model_id='joint',dependencies=['demand'],
            evaluate=lambda d:calls.append(d['demand']) or None)
        self.models['story']=dict(model_id='story',dependencies=['joint_effect'],
            evaluate=lambda d:self.fail('no benefit to explain'))
        result=self.run_case([self.change,self.base])
        self.assertEqual(calls,[2])
        self.assertIsNone(result['change']['joint_effect']['value'])

    def test_protected_outlet_cannot_become_an_exploratory_load(self):
        self.action.update(domain='flexible_load',entity_id='southoutlet_outlet1_switch')
        with self.assertRaisesRegex(ValueError,'protected'):
            self.run_case()

    def test_missing_fan_heat_does_not_suppress_separate_load(self):
        self.models['thermal']['evaluate']=lambda d:None
        self.models['joint_effect']=dict(model_id='joint',dependencies=['demand'],
            evaluate=lambda d:d['demand'])
        load=dict(self.action,domain='flexible_load',entity_id='workshop')
        spec=dict(self.change,scenario_id='load',inputs={'action_schedule':[load]})
        results=self.run_case([self.change,self.base,spec])
        self.assertEqual(results['baseline']['joint_effect']['value'],2)
        self.assertIsNone(results['change']['joint_effect']['value'])
        self.assertEqual(results['load']['joint_effect']['value'],1)

    def test_same_initial_charge_context(self):
        for spec in (self.base,self.change):
            spec['inputs']['charge_context'] = {'phase':'absorption','completion':'unknown'}
        with self.assertRaises(ValueError):
            self.run_case()

    def test_baseline_cannot_be_suppressed_by_spec(self):
        self.base['unavailable_effects'] = ['fan']
        with self.assertRaises(ValueError):
            self.run_case()

    def test_no_action_feedback_recursion(self):
        self.change['inputs']['advice'] = {'request':'stop'}
        self.models['demand']['dependencies'].append('advice')
        with self.assertRaises(ValueError):
            self.run_case()

    def test_unverified_indoor_shade_link_also_blocks_selected_potential_pv(self):
        self.action.update(domain='shade',entity_id='window')
        self.models['potential_pv'] = dict(model_id='sun',dependencies=['thermal'],evaluate=lambda d:5)
        self.assertIsNone(self.run_case()['change']['joint_effect']['value'])

    def test_eight_scenario_bound(self):
        specs=[self.base]+[dict(self.change,scenario_id=str(n)) for n in range(7)]
        self.assertEqual(len(self.run_case(specs)),8)
        with self.assertRaises(ValueError):
            self.run_case(specs+[dict(self.change,scenario_id='ninth')])

    def test_joint_effects_not_summed(self):
        self.change['inputs']['action_schedule'].append(dict(self.action,domain='vent',entity_id='window'))
        self.models['thermal']['evaluate']=lambda d: 76 if len(d['action_schedule'])==2 else 72
        self.assertEqual(self.run_case()['change']['thermal']['value'],76)

    def test_storage_and_flow_inputs_are_shared_across_all_scenarios(self):
        for key in ('storage_inputs','flow_inputs','snapshot_id'):
            self.change['inputs'][key] = {'as_of':'2026-10-31T13:00:00Z'}
            with self.assertRaises(ValueError):
                self.run_case()
            del self.change['inputs'][key]

    def test_explicit_unknown_opening_does_not_authorize_demand_only_savings(self):
        self.models['thermal']['evaluate'] = lambda d: {'status':'unavailable','reason':'opening_unknown'}
        result = self.run_case()
        self.assertEqual(result['change']['joint_effect']['reason'],'joint_effect_unavailable')

    def test_one_prescribed_fan_schedule_for_winter_summer_and_already_off(self):
        # Synthetic adapter responses exercise routing only, not fitted effects.
        def thermal(d):
            key = 'fan_off' if d['action_schedule'] or not d['fan_running'] else 'fan_on'
            return d['fixture'][key]
        self.models['thermal'].update(dependencies=['action_schedule','fan_running','fixture'],evaluate=thermal)
        self.models['demand'].update(dependencies=['action_schedule','fan_running','charge_context'],
            evaluate=lambda d: [int(d['fan_running'] and not d['action_schedule']), d['charge_context']])
        for fixture in (dict(fan_on=64,fan_off=67),dict(fan_on=78,fan_off=83)):
            for running in (True,False):
                charge = dict(phase='absorption',completion='incomplete')
                result=self.run_case(fixture=fixture,fan_running=running,charge_context=charge)
                self.assertEqual(result['baseline']['demand']['value'],[int(running),charge])
                self.assertEqual(result['change']['demand']['value'],[0,charge])
                self.assertEqual(result['change']['thermal']['value'],fixture['fan_off'])
                self.assertEqual(result['baseline']['thermal']['value'],fixture['fan_on' if running else 'fan_off'])


class FanScheduleTests(unittest.TestCase):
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


class ComparisonTests(unittest.TestCase):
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

    def test_joint_comparison_cannot_feed_the_products_it_compares(self):
        calls = []
        def model(name, dependencies):
            def evaluate(inputs):
                calls.append(name)
                return 1
            return {'model_id': name, 'dependencies': dependencies, 'evaluate': evaluate}

        models = {
            'weather': model('weather', []),
            'thermal': model('thermal', ['action_schedule']),
            'joint_effect': model('joint', ['thermal']),
            'demand': model('demand', ['joint_effect']),
        }
        fan = {'domain': 'fan', 'entity_id': 'fan1', 'value': 'OFF',
               'start': '2026-10-31T12:00:00Z', 'end': '2026-10-31T13:00:00Z',
               'effect_qualified': True}
        specs = [dict(scenario_id=name, input_snapshot_id='a'*64, inputs={'action_schedule': schedule})
                 for name, schedule in [('baseline', []), ('conserve', [fan])]]
        cache = {}
        with self.assertRaisesRegex(ValueError, 'comparison cannot feed the products it compares'):
            evaluate_household_scenarios(snapshot={'snapshot_id':'a'*64}, selected_inputs={},
                scenario_specs=specs, models=models, policy={}, cache=cache, guard=lambda: None)
        self.assertEqual(calls, [])
        self.assertEqual(cache, {})

    def test_comparison_and_descendants_never_run_on_partial_evidence(self):
        for missing in ('baseline', 'change'):
            for value in (None, {'status':'unavailable'}, {'value':None}):
                with self.subTest(missing=missing, value=value):
                    calls=[]
                    action=dict(entity_id='fan',domain='fan',effect_qualified=True,
                                start='2026-10-31T12:00:00Z',end='2026-10-31T13:00:00Z')
                    specs=[dict(scenario_id=sid,input_snapshot_id='a'*64,inputs=dict(action_schedule=actions))
                           for sid,actions in [('change',[action]),('baseline',[])]]
                    def compare(inputs):
                        calls.append(inputs['demand'])
                        return 5
                    def thermal(inputs):
                        return value if bool(inputs['action_schedule'])==(missing=='change') else 72
                    models={
                        'joint_effect':dict(model_id='j',dependencies=['demand'],evaluate=compare),
                        'tradeoff':dict(model_id='t',dependencies=['joint_effect'],
                                        evaluate=lambda d:calls.append('explain') or 6),
                        'demand':dict(model_id='d',dependencies=['action_schedule'],
                                      evaluate=lambda d:1 if d['action_schedule'] else 2),
                        'thermal':dict(model_id='h',dependencies=['action_schedule'],evaluate=thermal),
                        'weather':dict(model_id='w',dependencies=[],evaluate=lambda d:10)}
                    result=evaluate_household_scenarios(snapshot={'snapshot_id':'a'*64},
                        selected_inputs={},scenario_specs=specs,models=models,policy={},cache={},guard=lambda:None)
                    self.assertEqual(calls, [] if missing=='baseline' else [2,'explain'])
                    self.assertEqual(set(result['change']),{'weather','joint_effect'})
                    self.assertIsNone(result['change']['joint_effect']['value'])


def test_case_variant_cannot_overlap_same_window():
    import pytest
    action = dict(entity_id='fan1', domain='fan', start='2026-10-31T12:00:00Z',
                  end='2026-10-31T13:00:00Z', effect_qualified=True, value='ON')
    specs = [dict(scenario_id='baseline', input_snapshot_id='a'*64, inputs={}),
             dict(scenario_id='change', input_snapshot_id='a'*64,
                  inputs=dict(action_schedule=[action, dict(action, entity_id='FAN1', value='OFF')]))]
    with pytest.raises(ValueError, match='overlapping'):
        evaluate_household_scenarios(snapshot={'snapshot_id':'a'*64}, selected_inputs={},
            scenario_specs=specs, models={}, policy={}, cache={}, guard=lambda: None)


def test_joint_schedule_identity_survives_adapter_mutation_and_cache_replay():
    """Synthetic fingerprints exercise routing only, without assigning physical gains."""
    from household.codec import identity

    def action(entity, domain):
        return dict(entity_id=entity, domain=domain, effect_qualified=True,
                    start='2026-12-28T13:00:00Z', end='2026-12-28T14:00:00Z')

    fan = action('recirculation', 'fan')
    vent = action('opening', 'vent')
    shade = action('glazing', 'shade')
    load = action('flexible', 'flexible_load')
    schedules = {'baseline': [], 'fan': [fan], 'vent': [vent], 'shade': [shade],
                 'load': [load], 'cooling': [fan, vent], 'joint': [fan, vent, shade, load],
                 'same_joint': [fan, vent, shade, load]}
    specs = [dict(scenario_id=name, input_snapshot_id='a' * 64, inputs={'action_schedule': rows})
             for name, rows in schedules.items()]
    original = copy.deepcopy(specs)
    calls = []

    def trace(name):
        def evaluate(data):
            fingerprint = identity({'schedule': data['action_schedule']})
            calls.append((name, fingerprint))
            data['action_schedule'].clear()
            return fingerprint
        return dict(model_id=name, dependencies=['action_schedule'], evaluate=evaluate)

    def thermal(data):
        assert data['solar_admission'] == identity({'schedule': data['action_schedule']})
        return data['solar_admission']

    def compare(data):
        assert data['demand'] == data['thermal']
        return 0

    models = dict(demand=trace('demand'), solar_admission=trace('solar_admission'),
                  thermal=dict(model_id='thermal', dependencies=['solar_admission', 'action_schedule'],
                               evaluate=thermal),
                  array_pv=dict(model_id='array', dependencies=[], evaluate=lambda d: 'fixed'),
                  joint_effect=dict(model_id='joint', dependencies=['demand', 'thermal'], evaluate=compare))
    cache = {}
    for order in (specs, list(reversed(specs))):
        results = evaluate_household_scenarios(snapshot={'snapshot_id': 'a' * 64}, selected_inputs={},
            scenario_specs=order, models=models, policy={}, cache=cache, guard=lambda: None)
        assert specs == original
        for name, rows in schedules.items():
            expected = identity({'schedule': rows})
            for product in ('demand', 'solar_admission', 'thermal'):
                assert results[name][product]['value'] == expected
            assert results[name]['array_pv'] == results['baseline']['array_pv']
            assert results[name]['joint_effect']['value'] == 0
        assert len(calls) == len(set(calls)) == 14
