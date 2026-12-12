from datetime import datetime, timezone, timedelta
import unittest
from recovery_budget import pending, schedule


class TestRequirements(unittest.TestCase):
    def test_all_six_and_partial_horizons(self):
        origin = datetime(2026, 12, 7, 0, 0, 15, tzinfo=timezone.utc)
        marker = dict(available_at=(origin + timedelta(seconds=70)).isoformat())
        self.assertEqual(pending(marker, origin, None), list(schedule.HORIZONS))
        inputs = dict(hour_sources={}, endpoint_sources={})
        report = dict(score=dict(inputs=inputs))
        for i, h in enumerate(schedule.HORIZONS):
            inputs['endpoint_sources'][str(h)] = {}
            if h != 1:
                self.assertEqual(pending(marker, origin, report)[0], h)
                inputs['hour_sources'][str(h)] = {}
            self.assertEqual(pending(marker, origin, report), list(schedule.HORIZONS[i+1:]))
        self.assertIsNone(schedule._next_outcome_requirement(marker, origin, report))

    def test_exact_issue_time_requires_first_hour(self):
        origin = datetime(2026, 12, 7, tzinfo=timezone.utc)
        inputs = dict(hour_sources={}, endpoint_sources={'1': {}})
        remaining = pending(dict(available_at=origin.isoformat()), origin, dict(score=dict(inputs=inputs)))
        self.assertEqual(remaining, list(schedule.HORIZONS))


if __name__ == '__main__':
    unittest.main()
