from datetime import timedelta
from hashlib import sha256
import json
import unittest

from review_multiday_scores import ordered, read_part, review, sensitivity, stamp

NOW = stamp('2026-12-10T12:00:00Z')
PIN = dict(at=NOW.isoformat(), digest='a' * 64)


def row(index, lead=24, actual=80):
    at = NOW - timedelta(hours=96-index)
    scores = {}
    if actual is not None:
        scores[str(lead)] = dict(soc='scored', actual=actual, forecast=81, multiday_nominal=81-actual,
                                 hold_initial_soc=82-actual)
    return dict(key=str(index).zfill(3), initial=82, origin=at.isoformat(), assessed=NOW.isoformat(),
                cohort='test', scores=scores)


class Review(unittest.TestCase):
    def test_sensitivity_keeps_coverage_and_adverse_results(self):
        rows = [row(i, 12) for i in range(3)]
        for r, value in zip(rows, (80, 77, 79)):
            r['scores']['12']['alternate'] = value
        rows.append(row(3, actual=None))
        result = sensitivity(rows, 12, NOW)
        self.assertEqual(result['missing'], {'no_report': 1})
        self.assertEqual(result['issued']['mae'], 1)
        self.assertEqual(result['alternate']['mae'], 4/3)
        self.assertEqual(result['alternate']['bias'], -4/3)
        self.assertEqual([result[k] for k in ('better', 'worse', 'tied')], [1, 1, 1])
        with self.assertRaisesRegex(ValueError, 'repeated'):
            sensitivity(rows + rows, 12, NOW)

    def test_sensitivity_rejects_incomplete_or_premature_pairs(self):
        for bad in (True, None, float('nan'), -1, 101):
            r = row(0)
            r['scores']['24']['alternate'] = bad
            with self.assertRaisesRegex(ValueError, 'alternate'):
                sensitivity([r], 24, NOW)
        with self.assertRaisesRegex(ValueError, 'assessment'):
            sensitivity([row(90)], 24, NOW)

    def test_partition_integrity(self):
        first = dict(total=2, pin=PIN, lo=0, hi=1, details=[row(0)])
        last = dict(first, lo=1, hi=2, details=[row(24)])
        self.assertEqual(ordered([first, last], PIN), [row(0), row(24)])
        for changes in [dict(lo=0), dict(hi=3), dict(pin={}), dict(total=1),
                        dict(details=[row(0)]), dict(details=[dict(row(24), key='000')])]:
            with self.assertRaises(ValueError):
                ordered([first, dict(last, **changes)], PIN)
        with self.assertRaises(ValueError):
            ordered([first], PIN)

    def test_input_pins(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as d:
            path = Path(d)/'batch'
            raw = json.dumps(PIN).encode()
            path.write_bytes(raw)
            digest = sha256(raw).hexdigest()
            self.assertEqual(read_part(path, digest), PIN)
            path.write_bytes(raw + b' ')
            with self.assertRaises(ValueError):
                read_part(path, digest)

    def test_purge_shared_endpoint_even_when_outcome_is_missing(self):
        result = review([row(0, actual=None), row(24), row(25)], NOW)['by_lead']['24']
        self.assertEqual(result['missing'], {'no_report': 1})
        self.assertEqual(result['all']['n'], 2)
        self.assertEqual((result['disjoint_selected'], result['disjoint']['n']), (2, 1))
        self.assertEqual(result['disjoint']['hold_mae'], 2)

    def test_one_actual_per_target_keeps_longest_lead(self):
        older, newer = row(0, 72), row(48)
        newer['scores']['24'].update(forecast=79, multiday_nominal=-1)
        result = review([older, newer], NOW)
        self.assertEqual((result['longest']['n'], result['longest']['bias']), (1, 1))
        self.assertFalse(result['promotion_allowed'] or result['automatic_actuation'])
        with self.assertRaisesRegex(ValueError, 'conflicting'):
            review([older, row(48, actual=81)], NOW)

    def test_missing_is_not_zero_and_late_outcomes_stay_out(self):
        self.assertIsNone(review([row(0, actual=None)], NOW)['longest'])
        with self.assertRaisesRegex(ValueError, 'assessment'):
            review([row(25, 72)], NOW)
        changed = row(0)
        changed['scores']['24']['multiday_nominal'] = 0
        with self.assertRaisesRegex(ValueError, 'paired'):
            review([changed], NOW)


if __name__ == '__main__':
    unittest.main()
