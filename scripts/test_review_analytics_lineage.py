from datetime import datetime, timedelta, timezone
import unittest
from review_analytics_lineage import review

START = datetime(2026, 12, 19, 18, 50, 15, tzinfo=timezone.utc)
STOP = START + timedelta(days=1)


def t(minutes):
    return (START + timedelta(minutes=minutes)).isoformat()


def state(i, at, origin):
    return dict(seq=i, state=f'{i:064x}', previous=f'{i-1:064x}', at=t(at),
                confirmed=t(at+.1), bundle=f'forecast-{origin}', origin=t(origin),
                until=t(origin+15), available=True)


def capture(s):
    return {k: s[k] for k in ('state', 'confirmed', 'bundle', 'origin', 'until')} | dict(
        issued=s['at'], captured=s['confirmed'], current=True)


class Lineage(unittest.TestCase):
    def setUp(self):
        self.chain = [state(1, -1, -5), state(2, 1, 0), state(3, 6, 0),
                      state(4, 11, 10), state(5, 1441, 1440)]
        self.rows = [capture(s) for s in self.chain[1:]]

    def run_check(self):
        return review(self.chain, self.rows, begin=t(0), end=STOP.isoformat())

    def test_carry_and_exclusive_end(self):
        actual = self.run_check()
        self.assertEqual(actual['captured_states'], 3)
        self.assertEqual(actual['distinct_origins'], 2)
        self.assertEqual(actual['extra_states_for_same_origin'], 1)
        self.assertEqual(len(actual['no_new_issue']), 286)
        self.assertEqual(actual['no_new_issue'][0], t(5))
        self.assertFalse(actual['retirement_authorized'])

    def test_capture_gap_is_separate(self):
        self.rows.pop(2)
        actual = self.run_check()
        self.assertEqual(actual['issued_without_capture'], [t(10)])
        self.assertNotIn(t(10), actual['no_new_issue'])

    def test_rewritten_expiry(self):
        self.chain[2]['until'] = self.rows[1]['until'] = t(20)
        with self.assertRaisesRegex(ValueError, 'deadline'):
            self.run_check()

    def test_expiry_boundary(self):
        self.rows[1]['captured'] = t(15)
        with self.assertRaisesRegex(ValueError, 'expired'):
            self.run_check()
        self.rows[1]['current'] = False
        self.assertEqual(self.run_check()['unavailable_at_capture'], 1)

    def test_missing_parent(self):
        self.chain.pop(2)
        with self.assertRaisesRegex(ValueError, 'sequence'):
            self.run_check()

    def test_bad_match(self):
        self.rows[0]['bundle'] = 'wrong'
        with self.assertRaisesRegex(ValueError, 'lineage'):
            self.run_check()

    def test_before_confirmation_is_visible(self):
        self.rows[0]['captured'] = self.rows[0]['issued']
        self.assertEqual(self.run_check()['captured_before_confirmation'], 1)

    def test_outside_and_repeated(self):
        self.rows.append(self.rows[-1])
        with self.assertRaisesRegex(ValueError, 'repeated'):
            self.run_check()
        self.chain.pop()
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            self.run_check()
