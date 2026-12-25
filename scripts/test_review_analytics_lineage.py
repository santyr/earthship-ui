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


class ProductCoverage(unittest.TestCase):
    def setUp(self):
        self.rows = [state(1, -1, -5), state(2, 4, -5), state(3, 9, 5),
                     state(4, 14, 10), state(5, 21, 20)]
        for row in self.rows:
            row['windows'] = dict(air=(row['origin'], row['until']))

    def measure(self):
        from review_analytics_lineage import confirmed_coverage
        return confirmed_coverage(self.rows, begin=t(0), end=t(20), target='air')

    def test_late_product_early_expiry_and_carry(self):
        for row in self.rows[:2]:
            row['windows']['air'] = (t(1), t(6))
        self.rows[2]['windows'] = {}
        self.assertEqual(self.measure()['gaps'], [
            dict(begin=t(0), end=t(1), seconds=60),
            dict(begin=t(6), end=t(14.1), seconds=486)])
        self.assertEqual(confirmed_coverage(self.rows, begin=t(0), end=t(20))['gaps'], [])

    def test_product_cannot_outlive_bundle(self):
        self.rows[2]['windows']['air'] = (t(5), t(30))
        self.rows[3]['windows']['air'] = (t(10), t(30))
        self.rows[3]['available'] = False
        self.assertEqual(self.measure()['gaps'], [dict(begin=t(14.1), end=t(20), seconds=354)])

    def test_product_expires_in_a_gap_between_confirmations(self):
        self.rows[2]['confirmed'] = t(11)
        self.rows[1]['windows']['air'] = (t(-5), t(30))
        self.rows[0]['windows']['air'] = (t(-5), t(30))
        self.assertEqual(self.measure()['gaps'], [dict(begin=t(10), end=t(11), seconds=60)])

    def test_late_product_arriving_after_replacement_is_never_visible(self):
        self.rows[2]['windows']['air'] = (t(16), t(19))
        self.assertEqual(self.measure()['gaps'], [dict(begin=t(9.1), end=t(14.1), seconds=300)])

    def test_duplicate_unavailable_or_inapplicable_target_is_missing(self):
        from review_analytics_lineage import product_windows
        product = dict(target='air', available_at=t(0), valid_until=t(9), quality='conditional')
        state = dict(forecast=dict(products=[product]), applicability={'products': {}})
        self.assertEqual(product_windows(state), {'air': (t(0), t(9))})
        state['forecast']['products'].append(dict(product))
        self.assertEqual(product_windows(state), {})
        state['forecast']['products'].pop()
        state['applicability']['products']['air'] = dict(available=False)
        self.assertEqual(product_windows(state), {})
        state['applicability']['products'].clear()
        product['quality'] = 'unavailable'
        self.assertEqual(product_windows(state), {})

    def test_review_reads_once_per_root_and_preserves_missing_targets(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from review_analytics_lineage import review_confirmations
        inputs = {r['state']: r for r in self.rows}
        calls = []

        def read(store, key, *, guard):
            calls.append(key)
            row = inputs[key]
            marker = dict(confirmed_at=row['confirmed'], bundle_id=row['bundle'])
            product = dict(target='air', quality='conditional', available_at=row['origin'],
                           valid_until=row['until'])
            bundle = dict(origin=row['origin'], valid_until=row['until'], products=[product])
            return marker, dict(generation_sequence=row['seq'], previous_state_id=row['previous'],
                                published_at=row['at'], forecast=bundle, applicability={},
                                component_status={'forecast': {'available': row['available']}})

        module = SimpleNamespace(read_confirmed_state=read)
        with patch.dict('sys.modules', {'household.state_confirmation': module}):
            result = review_confirmations('fixture', self.rows[-1]['state'], begin=t(0), end=t(20),
                                          targets=['air', 'mass'], guard=lambda: None)
            self.assertNotIn('cadence', result)
            self.assertEqual(calls, list(reversed(inputs)))
            calls.clear()
            timed = review_confirmations('fixture', self.rows[-1]['state'], begin=t(0), end=t(20),
                                         targets=['air', 'mass'], guard=lambda: None, cadence=True)
        targets = timed['cadence']['by_target']
        self.assertEqual(targets['air']['no_timely_issue'], [t(0), t(15)])
        self.assertEqual(targets['mass']['no_timely_issue'], [t(i) for i in (0, 5, 10, 15)])
        self.assertEqual(targets['mass']['unavailable_seconds'], 1200)
        self.assertEqual(timed.pop('cadence')['no_timely_issue'], [t(0), t(15)])
        self.assertEqual(timed, result)
        self.assertEqual(calls, list(reversed(inputs)))
        self.assertEqual(result['products']['air'], result['forecast'])
        self.assertEqual(result['products']['mass']['unavailable_seconds'], 1200)
        self.assertEqual(result['confirmations'], len(self.rows))


class Cadence(unittest.TestCase):
    def measure(self, rows, end=15):
        from review_analytics_lineage import confirmed_cadence
        return confirmed_cadence(rows, begin=t(0), end=t(end))

    def test_missed_issue_covered_by_original_then_physical_refresh(self):
        rows = [state(1, -1, -5), state(2, 1, 0), state(3, 10, 0),
                state(4, 11, 10), state(5, 15, 10)]
        result = self.measure(rows)
        self.assertEqual(result['slots'], 3)
        self.assertEqual(result['no_timely_issue'], [t(5)])
        self.assertEqual(result['unavailable_seconds'], 0)
        self.assertEqual(result['carried_seconds'], 432)
        self.assertEqual(result['current_slot_seconds'], 468)
        self.assertEqual(result['max_first_confirmation_seconds'], 66)

    def test_expiry_splits_missed_slot_and_carry_is_bounded(self):
        rows = [state(1, -1, -5), state(2, 11, 10), state(3, 15, 10)]
        result = self.measure(rows)
        self.assertEqual(result['no_timely_issue'], [t(0), t(5)])
        self.assertEqual(result['carried_seconds'], 600)
        self.assertEqual(result['unavailable_seconds'], 66)
        self.assertEqual(result['current_slot_seconds'], 234)

    def test_boundary_is_late_and_unavailable_confirmation_does_not_count(self):
        rows = [state(1, -1, -5), state(2, 4, 0), state(3, 6, 5), state(4, 10, 10)]
        rows[1]['confirmed'] = t(5)
        rows[2]['available'] = False
        result = self.measure(rows, 10)
        self.assertEqual(result['no_timely_issue'], [t(0), t(5)])
        self.assertIsNone(result['max_first_confirmation_seconds'])
        self.assertEqual(result['carried_seconds'], 366)
        self.assertEqual(result['unavailable_seconds'], 234)

    def test_no_bundle_until_new_issue(self):
        rows = [state(1, -1, -5), state(2, 1, 0), state(3, 5, 5)]
        rows[0].update(available=False, bundle=None, origin=None, until=None)
        result = self.measure(rows, 5)
        self.assertEqual(result['unavailable_seconds'], 66)
        self.assertEqual(result['carried_seconds'], 0)
        self.assertEqual(result['no_timely_issue'], [])

    def test_disallow_partial_slots_missing_edges_and_off_grid_origins(self):
        rows = [state(1, -1, -5), state(2, 2, 1), state(3, 15, 15)]
        with self.assertRaisesRegex(ValueError, 'off-grid'):
            self.measure(rows)
        with self.assertRaises(ValueError):
            self.measure([state(1, -1, -5), state(2, 15, 15)], 12)
        with self.assertRaises(ValueError):
            self.measure(rows[1:])

    def test_product_missing_delayed_and_expired_within_available_bundle(self):
        from review_analytics_lineage import confirmed_cadence
        rows = [state(1, -1, -5), state(2, 1, 0), state(3, 6, 5), state(4, 11, 10), state(5, 15, 10)]
        for row in rows:
            row['windows'] = {}
        rows[0]['windows']['air'] = (t(-5), t(10))
        rows[1]['windows']['air'] = (t(2), t(6))
        rows[3]['windows']['air'] = (t(15), t(20))
        result = confirmed_cadence(rows, begin=t(0), end=t(15), target='air')
        self.assertEqual(result['no_timely_issue'], [t(5), t(10)])
        self.assertEqual(result['current_slot_seconds'], 180)
        self.assertEqual(result['carried_seconds'], 126)
        self.assertEqual(result['unavailable_seconds'], 594)
        self.assertEqual(result['max_first_confirmation_seconds'], 120)
        self.assertEqual(self.measure(rows)['no_timely_issue'], [])
