from datetime import datetime, timedelta, timezone
import unittest

from earthship_energy.power_intervals import PowerInterval
from meter_intersection import reconcile

START = datetime(2026, 11, 1, 7, tzinfo=timezone.utc)


def interval(a, b, watts):
    return PowerInterval(START+timedelta(minutes=a), START+timedelta(minutes=b), watts)


def evaluate(pv, terminal, ac):
    return reconcile(pv, terminal, ac, start=START, end=START+timedelta(hours=1))


class TestMeters(unittest.TestCase):
    def test_three_way_intersection(self):
        result = evaluate([interval(0, 45, 2000)], [interval(15, 30, 600), interval(30, 60, -400)],
                          [interval(0, 20, 300), interval(35, 60, 600)])
        self.assertEqual(result['seconds'], 900)
        self.assertAlmostEqual(result['controller_kwh'], .5)
        self.assertAlmostEqual(result['charge_kwh'], .05)
        self.assertAlmostEqual(result['discharge_kwh'], 400/6000)
        self.assertAlmostEqual(result['ac_kwh'], .125)
        self.assertAlmostEqual(result['unattributed_kwh'], .5-.05+400/6000-.125)

    def test_no_common_support_is_not_zero(self):
        a, b = interval(0, 30, 1), interval(30, 60, 1)
        self.assertIsNone(evaluate([a], [b], [a, b]))
        self.assertIsNone(evaluate([], [b], [a, b]))

    def test_zero_is_measured_and_negative_balance_preserved(self):
        zero = interval(0, 60, 0)
        self.assertEqual(evaluate([zero], [zero], [interval(0, 60, 200)])['unattributed_kwh'], -.2)

    def test_invalid_even_when_unmatched(self):
        for series in ([interval(0, 20, 2), interval(10, 15, 2)], [interval(0, 1, float('nan'))]):
            with self.assertRaises(ValueError):
                evaluate([], series, [])

    def test_bound_and_direction(self):
        with self.assertRaises(ValueError):
            evaluate([], [], [interval(0, 1, 1)] * 6001)
        with self.assertRaises(ValueError):
            evaluate([], [], [interval(0, 1, -1)])

    def test_matches_independent_minute_grid(self):
        from random import Random
        gen = Random(7234)
        for _ in range(30):
            streams = []
            for index in range(3):
                seq = []
                start = 0
                while start < 60:
                    end = min(start + gen.randint(1, 8), 60)
                    seq.append(interval(start, end, gen.randint(-300 if index == 1 else 0, 700)))
                    start = end + gen.randint(0, 3)
                streams.append(seq)
            rows = []
            for minute in range(60):
                t = START + timedelta(minutes=minute)
                values = [item.watts for seq in streams for item in seq if item.start <= t < item.end]
                if len(values) == 3:
                    rows.append(values)
            result = evaluate(*streams)
            self.assertEqual(result['seconds'], len(rows)*60)
            self.assertAlmostEqual(result['controller_kwh'], sum(x for x, _, _ in rows)/60000)
            self.assertAlmostEqual(result['charge_kwh'], sum(max(0, y) for _, y, _ in rows)/60000)
            self.assertAlmostEqual(result['discharge_kwh'], sum(max(0, -y) for _, y, _ in rows)/60000)
            self.assertAlmostEqual(result['ac_kwh'], sum(z for _, _, z in rows)/60000)

class TestPartition(unittest.TestCase):
    def test_preserves_unknown_and_directions(self):
        from meter_intersection import partition
        pv = [interval(0, 60, 1000)]
        battery = [interval(0, 20, -300), interval(20, 60, 600)]
        ac = [interval(5, 55, 100)]
        labels = [(interval(10, 30, 0).start, interval(10, 30, 0).end, 'bulk'),
                  (interval(40, 50, 0).start, interval(40, 50, 0).end, 'bulk')]
        by = partition(pv, battery, ac, start=START, end=START+timedelta(hours=1), labels=labels)
        self.assertEqual(by['bulk']['seconds'], 1800)
        self.assertEqual(by[None]['seconds'], 1200)
        self.assertAlmostEqual(by['bulk']['charge_kwh'], .2)
        self.assertAlmostEqual(by['bulk']['discharge_kwh'], .05)
        for key, value in evaluate(pv, battery, ac).items():
            self.assertAlmostEqual(sum(row[key] for row in by.values()), value)

    def test_reject_ambiguous_spans(self):
        from meter_intersection import partition
        for labels in [[(START, START, 'bulk')], [(START, START+timedelta(hours=2), 'bulk')],
                       [(START, START+timedelta(minutes=10), 'bulk')]*2]:
            with self.assertRaises(ValueError):
                partition([], [], [], labels=labels, start=START, end=START+timedelta(hours=1))

    def test_repeated_wall_clock_hour_and_exact_boundary(self):
        from meter_intersection import partition
        from zoneinfo import ZoneInfo
        zone = ZoneInfo('America/Denver')
        start = START.astimezone(zone)
        end = (START+timedelta(hours=1)).astimezone(zone)
        self.assertEqual((start.hour, end.hour, start.fold, end.fold), (1, 1, 0, 1))
        middle = (START+timedelta(minutes=30)).astimezone(zone)
        source = [interval(0, 30, 100), interval(30, 60, 500)]
        groups = partition(source, source, source, start=start, end=end,
                           labels=[(start, middle, 'a'), (middle, end, 'b')])
        self.assertEqual(set(groups), {'a', 'b'})
        self.assertAlmostEqual(groups['a']['charge_kwh'], .05)
        self.assertAlmostEqual(groups['b']['charge_kwh'], .25)
