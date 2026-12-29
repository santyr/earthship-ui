"""Exhaust all maintenance trigger combinations without touching user units."""
import itertools
import unittest
from household_recovery_scores import score_binding, verify_held


class Maintenance(unittest.TestCase):
    def setUp(self):
        self.scores = ('household-calibrated-score.timer', 'thermal-provisional-score.timer')
        self.others = ('daily-pv-score.timer', 'household-calibrated-energy.path',
                       'thermal-native-six-hourly.timer', 'thermal-provisional-forecast.timer',
                       'weathernext-evaluate.timer', 'weathernext-publish.timer')
        self.rows = {name: {'route': {'Unit': name[:-6] + '.service'}} for name in self.scores}
        self.rows.update((name, {}) for name in self.others)

    def test_binding_keeps_exact_records(self):
        selected = score_binding(self.rows)
        self.assertEqual(tuple(selected), self.scores)
        for name in self.scores:
            self.assertIs(selected[name], self.rows[name])

    def test_unknown_missing_or_repointed_refused(self):
        with self.assertRaises(ValueError):
            score_binding({**self.rows, 'other.timer': {}})
        for name in self.rows:
            with self.assertRaises(ValueError):
                score_binding({k: v for k,v in self.rows.items() if k != name})
        for name in self.scores:
            with self.assertRaises(ValueError):
                score_binding({**self.rows, name: {'route': {'Unit': 'other.service'}}})

    def test_only_both_scores_inactive_may_advance(self):
        for states in itertools.product(('inactive', 'active'), repeat=len(self.rows)):
            observed = dict(zip(self.rows, states))
            if states == ('inactive',)*2 + ('active',)*6:
                verify_held(observed)
                with self.assertRaises(ValueError):
                    verify_held({**observed, 'extra.timer': 'active'})
            else:
                with self.assertRaises(ValueError):
                    verify_held(observed)
