from datetime import datetime, timedelta, timezone
import unittest
from review_analytics_lineage import confirmed_coverage, review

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


class ConfirmationCoverage(unittest.TestCase):
    def setUp(self):
        self.chain = [state(1, -1, -5), state(2, 6, -5), state(3, 11, 10),
                      state(4, 16, 15), state(5, 21, 20)]

    def measure(self, begin=0, end=20):
        return confirmed_coverage(self.chain, begin=t(begin), end=t(end))

    def test_carry_expires_before_replacement_confirmation(self):
        self.assertEqual(self.measure()['gaps'], [
            dict(begin=t(10), end=t(11.1), seconds=66)])
        self.assertEqual(self.measure(10.5, 11)['unavailable_seconds'], 30)

    def test_unavailable_generation_interrupts_unexpired_bundle(self):
        self.chain[1]['available'] = False
        self.assertEqual(self.measure()['gaps'], [
            dict(begin=t(6.1), end=t(11.1), seconds=300)])

    def test_contiguous_gap_across_empty_physical_generation(self):
        self.chain[2].update(available=False, bundle=None, origin=None, until=None)
        self.assertEqual(self.measure()['gaps'], [
            dict(begin=t(10), end=t(16.1), seconds=366)])

    def test_exact_handoff_and_timezone_offset(self):
        self.chain[2].update(at=t(10), confirmed=t(10))
        start = START.astimezone(timezone(timedelta(hours=-7)))
        result = confirmed_coverage(self.chain, begin=start.isoformat(), end=t(20))
        self.assertEqual(result['gaps'], [])
        self.assertEqual(result['unavailable_seconds'], 0)

    def test_refuse_missing_edges_reordering_and_extended_validity(self):
        for begin, end in [(-1, 20), (0, 22), (10, 10), (0, 1441)]:
            with self.assertRaises(ValueError):
                self.measure(begin, end)
        self.chain[1]['confirmed'] = t(12)
        with self.assertRaisesRegex(ValueError, 'confirmation order'):
            self.measure()
        self.chain[1].update(confirmed=t(6.1), until=t(16))
        with self.assertRaisesRegex(ValueError, 'deadline'):
            self.measure()
