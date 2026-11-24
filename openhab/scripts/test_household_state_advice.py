import unittest
from household.advisories import energy_outlook,coordinate_advice
class Advice(unittest.TestCase):
    def test_full_trajectory_cutoff_and_actual_precedence(self):
        p=[{'at':'2026-10-31T12:00:00Z','soc_pct':85},{'at':'2026-10-31T18:00:00Z','soc_pct':9},{'at':'2026-11-01T12:00:00Z','soc_pct':95}]
        v=energy_outlook(p,measured_soc=None,policy={},now='2026-10-31T12:00:00Z',valid_until='2026-10-31T12:15:00Z')
        self.assertEqual(v['status'],'cutoff_risk');self.assertEqual(v['minimum_soc_pct'],9)
        v=energy_outlook(p,measured_soc={'value':12,'fresh':True},policy={},now='2026-10-31T12:00:00Z',valid_until='2026-10-31T12:15:00Z')
        self.assertEqual(v['status'],'actual_critical')
    def test_no_policy_no_green(self):
        p=[{'at':'2026-10-31T18:00:00Z','soc_pct':80}]
        self.assertEqual(energy_outlook(p,measured_soc=None,policy={},now='2026-10-31T12:00:00Z',valid_until='2026-10-31T12:15:00Z')['status'],'unavailable')
    def test_deescalation_requires_distinct_issues_and_time(self):
        p=[{'at':'2026-10-31T18:00:00Z','soc_pct':80}];policy={'reserve_soc_pct':20}
        previous={'status':'cutoff_risk','improvement_started_at':'2026-10-31T12:00:00Z','improvement_issues':['a']}
        args=dict(measured_soc=None,policy=policy,now='2026-10-31T12:09:00Z',valid_until='2026-10-31T12:15:00Z',previous=previous,issue_id='b')
        self.assertEqual(energy_outlook(p,**args)['status'],'cutoff_risk')
        self.assertEqual(energy_outlook(p,**{**args,'now':'2026-10-31T12:10:00Z'})['status'],'on_track')
    def test_exactly_ten_is_crossing_and_expiry_immediate(self):
        p=[{'at':'2026-10-31T18:00:00Z','soc_pct':10}]
        args=dict(measured_soc=None,policy={},now='2026-10-31T12:00:00Z',valid_until='2026-10-31T12:15:00Z')
        self.assertEqual(energy_outlook(p,**args)['status'],'cutoff_risk')
        self.assertEqual(energy_outlook(p,**{**args,'now':'2026-10-31T12:15:00Z'})['status'],'unavailable')
    def test_partial_unavailability_does_not_erase_deescalation_history(self):
        p=[{'at':'2026-10-31T18:00:00Z','soc_pct':80}]
        args=dict(measured_soc=None,policy={'reserve_soc_pct':20},now='2026-10-31T12:05:00Z',valid_until='2026-10-31T12:15:00Z')
        previous={'status':'unavailable','last_valid_status':'cutoff_risk','last_valid_issue_id':'a','improvement_started_at':None,'improvement_issues':[]}
        v=energy_outlook(p,previous=previous,issue_id='b',**args)
        self.assertEqual(v['status'],'cutoff_risk');self.assertEqual(v['improvement_issues'],['b'])
