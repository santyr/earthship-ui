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
