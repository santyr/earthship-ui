from datetime import datetime, timedelta, timezone
import unittest
from packet_coverage import packet_coverage


class TestPackets(unittest.TestCase):
    def setUp(self):
        self.start = datetime(2026, 12, 7, 1, 0, 15, tzinfo=timezone.utc)
        self.sample = (self.start, self.start + timedelta(seconds=1), {})
        self.lookups = []

    def lookup(self, target):
        self.lookups.append(target)
        return None, {'measurement': 0}

    def test_maturity_and_first_hour(self):
        first = self.start + timedelta(hours=1, minutes=5)
        before = packet_coverage({'a': self.sample}, self.lookup, first - timedelta(microseconds=1))
        self.assertEqual(before['totals'], {'immature': 6})
        self.assertEqual(self.lookups, [])
        after = packet_coverage({'a': self.sample}, self.lookup, first)
        self.assertEqual(after['totals'], {'packets_present': 1, 'immature': 5})
        self.assertEqual(self.lookups, [self.start + timedelta(hours=1)])

    def test_overlapping_target_is_read_once_with_distinct_requirements(self):
        second = self.start + timedelta(hours=5)
        result = packet_coverage({'a': self.sample, 'b': (second, second + timedelta(seconds=4), {})},
                                 self.lookup, second + timedelta(hours=2))
        self.assertEqual(len(self.lookups), 2)
        self.assertEqual(result['details']['a']['6'], 'missing_hour')
        self.assertEqual(result['details']['b']['1'], 'packets_present')

    def test_keep_real_prior_coverage(self):
        inputs = {'hour_sources': {'6': {}}, 'endpoint_sources': {'1': {}}}
        result = packet_coverage({'a': (*self.sample[:2], inputs)}, self.lookup,
                                 self.start + timedelta(hours=7))
        self.assertEqual(result['totals'], {'retained_in_candidate': 1, 'packets_present': 1, 'immature': 4})
        self.assertEqual(len(self.lookups), 1)

    def test_no_packet_is_not_a_measurement(self):
        result = packet_coverage({'a': self.sample}, lambda t: (None, None),
                                 self.start + timedelta(hours=7))
        self.assertEqual(result['totals'], {'missing_endpoint': 1, 'missing_hour_endpoint': 1, 'immature': 4})

    def test_bound(self):
        with self.assertRaises(ValueError):
            packet_coverage(dict.fromkeys(range(129), self.sample), self.lookup, self.start)
        self.assertEqual(self.lookups, [])


if __name__ == '__main__':
    unittest.main()
