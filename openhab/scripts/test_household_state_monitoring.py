import unittest
import test_household_state_publication as fixtures
from household.state_monitoring import audit_household_state
class Monitoring(unittest.TestCase):
    def test_unavailable_forecast_not_healthy_or_qualified(self):
        s=fixtures.Publication().state();r=audit_household_state(s,now=s['published_at'])
        self.assertFalse(r['forecast_available']);self.assertEqual(r['scientific_performance'],'requires_matched_mature_outcomes')
