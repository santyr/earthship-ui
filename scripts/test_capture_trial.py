from datetime import date, timedelta
import unittest

from capture_trial import trial

DAY = date(2026, 1, 1)


def hour(**changes):
    return dict(dict(captured=1., rejected=2., potential=3., actual=1.5, seconds=3600), **changes)


class Trial(unittest.TestCase):
    def test_paired_cohorts_and_censoring(self):
        result = trial(DAY, DAY+timedelta(days=2), {
            DAY: [hour(), hour(), hour(seconds=3564, actual=1.485)],
            DAY+timedelta(days=1): [hour(actual=1.)]*3,
            DAY+timedelta(days=2): 'stream_changed'}, .25)
        self.assertEqual(result['affected'], 2)
        self.assertEqual(result['worse_days'], 1)
        self.assertEqual(result['excluded'], {'stream_changed': 1})
        self.assertAlmostEqual(result['candidate']['mae_kwh'], .25)
        self.assertAlmostEqual(result['candidate']['worst_kwh'], .5)
        self.assertAlmostEqual(result['original']['hourly_mae_kwh'][2], .2475)
        self.assertAlmostEqual(result['potential']['worst_kwh'], 2.)
        self.assertFalse(result['promotion_allowed'])
        self.assertFalse(result['automatic_actuation'])

    def test_no_pairs(self):
        out = trial(DAY, DAY, {DAY: 'no_report'}, .25)
        self.assertIsNone(out['candidate'])
        self.assertEqual(out['paired'], 0)

    def test_refuse_silent_omissions_and_invalid_input(self):
        for days in ({}, {DAY: [hour()]*2}, {DAY: [hour(seconds=3563)]*3},
                     {DAY: [hour(actual=float('nan'))]*3}, {DAY: [hour(actual=-1)]*3},
                     {DAY: [hour(potential=4)]*3}, {DAY: [hour(seconds=True)]*3}):
            with self.assertRaises(ValueError):
                trial(DAY, DAY, days, .25)

    def test_no_transfer_is_unchanged(self):
        for f in [0., 1.]:
            out = trial(DAY, DAY, {DAY: [hour(rejected=0., potential=1.)]*3}, f)
            self.assertEqual(out['affected'], 0)
            self.assertEqual(out['candidate'], out['original'])
        for f in [True, float('inf'), -1., 1.1]:
            with self.assertRaises(ValueError):
                trial(DAY, DAY, {DAY: 'missing'}, f)

    def test_only_changed_forecasts_count_as_affected(self):
        unchanged = [hour(rejected=1e-18, potential=1.)]*3
        self.assertEqual(trial(DAY, DAY, {DAY: unchanged}, .45)['affected'], 0)
        symmetric = [hour(actual=1.5)]*3
        out = trial(DAY, DAY, {DAY: symmetric}, .5)
        self.assertEqual(out['candidate'], out['original'])
        self.assertEqual(out['affected'], 1)
