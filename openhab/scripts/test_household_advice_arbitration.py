import copy,unittest
from household.advisories import coordinate_advice
NOW='2026-10-31T12:00:00Z'
CONSTRAINTS={k:True for k in ('protected_loads','manual_overrides','commissioning','safety_inputs','policy')}
class Arbitration(unittest.TestCase):
 def args(self):
  bundle=dict(bundle_id='a'*64,input_snapshot_id='b'*64,scenario_id='baseline',origin=NOW,valid_until='2026-10-31T12:15:00Z',products=[])
  scenario=dict(bundle_id=bundle['bundle_id'],input_snapshot_id=bundle['input_snapshot_id'],scenario_id='baseline',available_at=NOW,valid_until='2026-10-31T12:10:00Z',constraint_results=copy.deepcopy(CONSTRAINTS),actions=[dict(entity_id='fan1',effect_qualified=True)],suggestions=[dict(text='Run optional equipment.',domains=['energy'])])
  return dict(snapshot={'snapshot_id':'c'*64,'fields':{},'operating_context':{}},forecast_bundle=bundle,candidate_scenarios=[scenario],capability_registry={'fan1':{'commissioned':True,'manual_override':False,'protected':False,
      'status':'available','safety_inputs_complete':True,'snapshot_id':'c'*64,'available_at':NOW,'valid_until':'2026-10-31T12:12:00Z'}},policy={'approved':True,'scenario_preference':['baseline']},previous_report=None,now=NOW)
 def test_unknown_override_or_nonboolean_commissioning_never_passes(self):
  for key,value in [('manual_override',None),('commissioned','yes'),('protected',None),('protected',True)]:
   a=self.args();a['capability_registry']['fan1'][key]=value
   self.assertEqual(coordinate_advice(**a)['suggestions'],[])
 def test_case_variant_cannot_bypass_protection(self):
  for protected in (["FAN1"], [" fan1 "], "fan1", None, 1):
   a=self.args();a["policy"]["protected_entities"]=protected
   self.assertEqual(coordinate_advice(**a)["suggestions"],[])
 def test_aliases_cannot_prescribe_two_untimed_actions(self):
  a=self.args();a["capability_registry"]["FAN1"]=a["capability_registry"]["fan1"]
  a["candidate_scenarios"][0]["actions"].append(dict(entity_id="FAN1",effect_qualified=True))
  self.assertEqual(coordinate_advice(**a)["suggestions"],[])
 def test_policy_cannot_remove_mandatory_constraints_or_protected_entities(self):
  a=self.args();a['policy']['required_constraints']=['policy'];a['candidate_scenarios'][0]['constraint_results']={'policy':True}
  self.assertEqual(coordinate_advice(**a)['suggestions'],[])
  a=self.args();a['policy']['protected_entities']=['fan1'];self.assertEqual(coordinate_advice(**a)['suggestions'],[])
 def test_expired_or_future_scenario_is_not_selected(self):
  for key,value in [('valid_until',NOW),('available_at','2026-10-31T12:01:00Z')]:
   a=self.args();a['candidate_scenarios'][0][key]=value
   self.assertEqual(coordinate_advice(**a)['suggestions'],[])
 def test_current_critical_soc_precedes_optional_scenario(self):
  a=self.args();a['snapshot']['fields']['energy/battery_bank/reported_soc/bms_aggregate']=dict(value=12,status='available',available_at=NOW,observed_at=NOW,valid_until='2026-10-31T12:02:00Z',max_age_seconds=120)
  r=coordinate_advice(**a);self.assertEqual(r['outlook']['status'],'actual_critical');self.assertIsNone(r['scenario_id'])
  self.assertNotIn('Run optional',r['suggestions'][0]['text']);self.assertIn('essential',r['suggestions'][0]['text'])
 def test_expired_or_nonboolean_policy_cannot_select_actions(self):
  for update in ({'approved':'yes'},{'valid_until':NOW}):
   a=self.args();a['policy'].update(update)
   self.assertEqual(coordinate_advice(**a)['suggestions'],[])
 def test_critical_warning_does_not_need_discretionary_policy_approval(self):
  a=self.args();a['policy']={'approved':False}
  a['snapshot']['fields']['energy/battery_bank/reported_soc/bms_aggregate']=dict(value=12,status='available',available_at=NOW,observed_at=NOW,valid_until='2026-10-31T12:02:00Z',max_age_seconds=120)
  r=coordinate_advice(**a);self.assertEqual(r['outlook']['status'],'actual_critical');self.assertEqual(len(r['suggestions']),1)
  self.assertEqual(r['valid_until'],'2026-10-31T12:02:00+00:00');self.assertFalse(r['automatic_actuation'])
 def test_supported_suggestion_keeps_original_expiry_and_detaches_input(self):
  a=self.args();r=coordinate_advice(**a)
  self.assertEqual(r['suggestions'],a['candidate_scenarios'][0]['suggestions'])
  self.assertEqual(r['valid_until'],'2026-10-31T12:10:00+00:00')
  a['candidate_scenarios'][0]['suggestions'][0]['text']='changed'
  self.assertEqual(r['suggestions'][0]['text'],'Run optional equipment.')
 def test_current_critical_report_expires_at_original_observation_age_limit(self):
  a = self.args()
  a['snapshot']['fields']['energy/battery_bank/reported_soc/bms_aggregate'] = dict(
      value=12, status='available', observed_at='2026-10-31T11:59:30Z',
      available_at=NOW, valid_until='2026-10-31T12:14:00Z', max_age_seconds=90)
  # Native field age is inclusive at exactly 90s; publication expiry is exclusive.
  for now in (NOW, '2026-10-31T12:01:00Z'):
   a['now'] = now
   report = coordinate_advice(**a)
   self.assertEqual(report['outlook']['status'], 'actual_critical')
   from household.advisories import INCLUSIVE_AGE_DEADLINE
   expected = '2026-10-31T12:01:00' + ('.000001' if INCLUSIVE_AGE_DEADLINE else '') + '+00:00'
   self.assertEqual(report['valid_until'], expected)
   self.assertEqual(report['outlook']['valid_until'], report['valid_until'])
  a['now'] = '2026-10-31T12:01:00.000001Z'
  self.assertNotEqual(coordinate_advice(**a)['outlook']['status'], 'actual_critical')

 def assert_abstains(self, args):
  report = coordinate_advice(**args)
  self.assertIsNone(report['scenario_id'])
  self.assertEqual(report['suggestions'], [])
  self.assertFalse(report['automatic_actuation'])

 def test_conflicting_vent_and_heat_advice_resolved(self):
  args = self.args()
  vent = args['candidate_scenarios'][0]
  vent['suggestions'] = [dict(text='Vent the room.', domains=['thermal'])]
  heat = {**vent, 'suggestions':[dict(text='Retain heat in the room.', domains=['thermal'])]}
  for ordered in ([vent, heat], [heat, vent]):
   args['candidate_scenarios'] = ordered
   self.assert_abstains(args)
   self.assertIn('conflicting_scenario_definitions', coordinate_advice(**args)['reasons'])
  args['candidate_scenarios'] = [vent, copy.deepcopy(vent)]
  self.assertEqual(coordinate_advice(**args)['suggestions'], vent['suggestions'])

 def test_manual_override_wins(self):
  args = self.args()
  args['capability_registry']['fan1']['manual_override'] = True
  self.assert_abstains(args)

 def test_protected_load_not_recommended_off(self):
  args = self.args()
  args['candidate_scenarios'][0]['suggestions'][0]['text'] = 'Turn off this load.'
  args['capability_registry']['fan1']['protected'] = True
  self.assert_abstains(args)

 def test_uncommissioned_shade_not_actionable(self):
  args = self.args()
  args['candidate_scenarios'][0]['actions'][0]['entity_id'] = 'front_shade'
  args['capability_registry']['front_shade'] = dict(commissioned=False, manual_override=False, protected=False)
  self.assert_abstains(args)

 def test_unknown_safety_input_not_pass(self):
  for value in (None, False, 'unknown', 1):
   args = self.args()
   args['candidate_scenarios'][0]['constraint_results']['safety_inputs'] = value
   self.assert_abstains(args)

 def test_no_feasible_scenario_abstains(self):
  args = self.args()
  scenario = args['candidate_scenarios'][0]
  for key in ('constraint_results', 'actions'):
   with self.subTest(missing=key):
    args['candidate_scenarios'] = [{k:v for k,v in scenario.items() if k != key}]
    self.assert_abstains(args)
  for invalid in (None, {}, {'entity_id': []}):
   args['candidate_scenarios'] = [{**scenario, 'actions':[invalid]}]
   self.assert_abstains(args)


 def test_declared_safety_pass_cannot_replace_current_capability_evidence(self):
  for key, value in [('available_at',None),('available_at','2026-10-31T12:00:01Z'),
                     ('valid_until',NOW),('valid_until','bad'),('snapshot_id','a'*64),
                     ('safety_inputs_complete',None),('safety_inputs_complete',1)]:
   with self.subTest(key=key,value=value):
    args=self.args()
    args['capability_registry']['fan1'][key]=value
    self.assert_abstains(args)

 def test_all_action_evidence_deadlines_bound_advice(self):
  args=self.args()
  scenario=args['candidate_scenarios'][0]
  scenario['actions'].append(dict(entity_id='fan2',effect_qualified=True))
  scenario['joint_effect'] = dict(status='available', value=0)
  args['capability_registry']['fan2']=dict(args['capability_registry']['fan1'],
      valid_until='2026-10-31T12:03:00Z')
  before=copy.deepcopy(args)
  report=coordinate_advice(**args)
  self.assertEqual(report['suggestions'],scenario['suggestions'])
  self.assertEqual(report['valid_until'],'2026-10-31T12:03:00+00:00')
  self.assertEqual(report['outlook']['valid_until'],report['valid_until'])
  self.assertEqual(before,args)
  args['now']=report['valid_until']
  self.assert_abstains(args)

 def test_explicit_unavailable_joint_result_overrules_action_flag(self):
  for update in ({'joint_effect':{'status':'unavailable','value':None}},
                 {'unavailable_effects':['fan1']},{'joint_effect':None},{'actions':[]}):
   args=self.args()
   args['candidate_scenarios'][0].update(update)
   self.assert_abstains(args)

 def test_no_overlapping_or_ambiguous_actions_for_one_device(self):
  args=self.args()
  action=args['candidate_scenarios'][0]['actions'][0]
  args['candidate_scenarios'][0]['joint_effect'] = dict(status='available', value=0)
  args['candidate_scenarios'][0]['actions'].append(dict(action))
  self.assert_abstains(args)
  action.update(start=NOW,end='2026-10-31T12:05:00Z')
  other=args['candidate_scenarios'][0]['actions'][1]
  other.update(start='2026-10-31T12:04:00Z',end='2026-10-31T12:08:00Z')
  self.assert_abstains(args)
  other['start']=action['end']
  self.assertTrue(coordinate_advice(**args)['suggestions'])

 def test_excluded_equipment_cannot_be_made_optional_by_a_registry_entry(self):
  args=self.args()
  args['capability_registry']['feeder']=args['capability_registry'].pop('fan1')
  args['candidate_scenarios'][0]['actions'][0]['entity_id']='feeder'
  self.assert_abstains(args)

 def test_nonhuman_or_malformed_suggestion_cannot_displace_warning(self):
  for invalid in ([dict(text='Run.',domains=['energy'],command='ON')],
                  [dict(text='Run.',domains=['other'])], None, [None], ['run'], []):
   args=self.args()
   args['candidate_scenarios'][0]['suggestions']=invalid
   with self.subTest(invalid=invalid):
    self.assert_abstains(args)
    args['snapshot']['fields']['energy/battery_bank/reported_soc/bms_aggregate']=dict(
        value=10,status='available',available_at=NOW,observed_at=NOW,
        valid_until='2026-10-31T12:02:00Z',max_age_seconds=120)
    report=coordinate_advice(**args)
    self.assertEqual(report['outlook']['status'],'actual_critical')
    self.assertIn('essential',report['suggestions'][0]['text'])

 def test_unavailable_current_capability_cannot_reuse_passing_flags(self):
  for key, value in [('status','stale'),('status','unavailable'),('status',None)]:
   args=self.args()
   args['capability_registry']['fan1'][key]=value
   self.assert_abstains(args)

 def test_combined_actions_require_a_joint_result_even_when_individually_qualified(self):
  args = self.args()
  candidate = args['candidate_scenarios'][0]
  candidate['actions'].append(dict(entity_id='fan2', effect_qualified=True))
  args['capability_registry']['fan2'] = dict(args['capability_registry']['fan1'])
  self.assert_abstains(args)
  self.assertIn('joint_effect_unqualified', coordinate_advice(**args)['reasons'])
  for invalid in [False, '', {}, [], float('nan'), float('inf'),
                  {'status':'unavailable','value':0}, {'status':'available','value':None}]:
   with self.subTest(invalid=invalid):
    candidate['joint_effect'] = {'status':'available','value':invalid}
    self.assert_abstains(args)
  for valid in [0, -0.25, {'status':'available','value':0}]:
   candidate['joint_effect'] = {'status':'available','value':valid}
   self.assertEqual(coordinate_advice(**args)['suggestions'], candidate['suggestions'])

 def test_nested_missing_effect_cannot_be_replaced_by_a_successful_envelope(self):
  args = self.args()
  args['candidate_scenarios'][0]['joint_effect'] = {
      'status':'available','value':{'status':'unavailable','value':None}}
  self.assert_abstains(args)

if __name__=='__main__':unittest.main()
