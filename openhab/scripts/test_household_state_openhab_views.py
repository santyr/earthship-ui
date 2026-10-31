import unittest
import test_household_state_publication as fixture
from household.state_views import openhab_projection
class Views(unittest.TestCase):
    def test_projection_keeps_parent_and_unknown_forecast(self):
        state=fixture.Publication().state();p=openhab_projection(state,now=state['published_at'])
        self.assertEqual(p['state_id'],state['state_id']);self.assertEqual(p['status'],'unavailable');self.assertIsNone(p['minimum_soc_pct'])
