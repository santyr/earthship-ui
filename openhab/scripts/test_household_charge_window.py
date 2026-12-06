import unittest
from household_charge_accounting import reconcile_charge_episode, reconcile_charge_window

POLICY=dict(schema='earthship-terminal-window-policy/v1',start='2026-11-01T00:00:00Z',end='2026-11-01T01:00:00Z',known_at='2026-11-01T02:00:00Z',maximum_interval_seconds=3600,terminal_epoch='terminal1')
def interval(**updates):
 return dict(start=POLICY['start'],end=POLICY['end'],available_at='2026-11-01T01:01:00Z',power_w=500,evidence_class='qualified_terminal_interval_mean',terminal_epoch='terminal1',source_ref='a'*64,**updates)
class Windows(unittest.TestCase):
 def run_window(self,rows):return reconcile_charge_window(ordered_power_intervals=rows,charge_milestones=[],coverage_policy=POLICY)
 def test_conservation_without_capacity_or_completion_claim(self):
  r=self.run_window([interval()]);self.assertEqual(r['terminal_charge_kwh'],.5);self.assertEqual(r['coverage'],'complete_qualified_intervals');self.assertFalse(r['capacity_qualified']);self.assertEqual(r['completion'],'unknown')
 def test_absent_intervals_censor_the_entire_window(self):
  r=self.run_window([]);self.assertEqual(r['coverage'],'censored');self.assertEqual(len(r['gaps']),1);self.assertEqual(r['supported_intervals'],0)
 def test_unqualified_epoch_or_late_interval_is_excluded(self):
  for field,value in [('evidence_class','point_sample'),('terminal_epoch','other'),('available_at','2026-11-01T03:00:00Z')]:
   row=interval();row[field]=value;r=self.run_window([row]);self.assertEqual(r['coverage'],'censored');self.assertIsNone(r['terminal_charge_kwh']);self.assertEqual(len(r['excluded']),1)
 def test_head_and_tail_gaps_are_not_filled(self):
  row=interval();row.update(start='2026-11-01T00:15:00Z',end='2026-11-01T00:45:00Z',power_w=-100)
  r=self.run_window([row]);self.assertEqual(len(r['gaps']),2);self.assertEqual(r['terminal_discharge_kwh'],.05)
 def test_overlapping_intervals_refused(self):
  with self.assertRaises(ValueError):self.run_window([interval(),interval()])
class EpisodeCoveragePolicy(unittest.TestCase):
    def test_same_interval_has_different_visibility_at_two_cutoffs(self):
        late = dict(interval(), available_at='2026-11-01T02:30:00Z')
        milestones = ['b' * 64]
        for cutoff, expected in [('2026-11-01T02:00:00Z', None), (late['available_at'], 0.5)]:
            policy = dict(POLICY, known_at=cutoff)
            inputs = dict(ordered_power_intervals=[late], charge_milestones=milestones,
                          coverage_policy=policy)
            episode = reconcile_charge_episode(**inputs)
            self.assertEqual(episode['terminal_charge_kwh'], expected)
            self.assertEqual(episode, reconcile_charge_window(**inputs))
            self.assertEqual(episode['milestone_refs'], milestones)

    def test_invalid_policy_cannot_fall_back_to_unqualified_integration(self):
        for policy in (None, [], {'schema': 'unknown'}, dict(POLICY, maximum_interval_seconds=0)):
            with self.subTest(policy=policy), self.assertRaises(ValueError):
                reconcile_charge_episode(ordered_power_intervals=[interval()],
                                         charge_milestones=[], coverage_policy=policy)

if __name__=='__main__':unittest.main()
