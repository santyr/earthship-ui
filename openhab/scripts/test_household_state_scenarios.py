import unittest,copy
from household.scenarios import evaluate_household_scenarios
class Scenarios(unittest.TestCase):
    def test_unknown_joint_effect_never_calls_numeric_adapter_or_mutates_spec(self):
        calls=[];specs=[{'scenario_id':'baseline','input_snapshot_id':'a'*64,'inputs':{}},
          {'scenario_id':'shade','input_snapshot_id':'a'*64,'inputs':{'action_schedule':[{'entity_id':'front','domain':'shade','start':'2026-10-31T12:00:00Z','end':'2026-10-31T18:00:00Z','effect_qualified':False}]}}]
        before=copy.deepcopy(specs)
        v=evaluate_household_scenarios(snapshot={'snapshot_id':'a'*64},selected_inputs={},scenario_specs=specs,models={'thermal':{'model_id':'t','dependencies':['action_schedule'],'evaluate':lambda d:calls.append(d)}},policy={},cache={},guard=lambda:None)
        self.assertEqual(calls,[]);self.assertIsNone(v['shade']['joint_effect']['value']);self.assertEqual(specs,before)
    def test_baseline_and_eight_scenario_bound(self):
        with self.assertRaises(ValueError):evaluate_household_scenarios(snapshot={'snapshot_id':'a'*64},selected_inputs={},scenario_specs=[],models={},policy={},cache={},guard=lambda:None)
