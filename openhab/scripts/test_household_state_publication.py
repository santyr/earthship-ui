import tempfile,unittest,copy
from test_household_state_contracts import snapshot,NOW
from household.state_publication import assemble_household_state,publish_household_state,read_current
from household.state_contracts import validate_household_state
class Publication(unittest.TestCase):
    def state(self,previous=None):return assemble_household_state(snapshot=snapshot([]).to_dict(),forecast=None,advisories=None,history={'event_count':0},applicability={},previous_state=previous,now=NOW)
    def test_atomic_commit_and_old_job_refusal(self):
        with tempfile.TemporaryDirectory() as d:
            a=self.state();publish_household_state(a,store=d,expected_current_id=None,guard=lambda:None)
            b=self.state(a);publish_household_state(b,store=d,expected_current_id=a['state_id'],guard=lambda:None)
            with self.assertRaises(ValueError):publish_household_state(a,store=d,expected_current_id=a['state_id'],guard=lambda:None)
            self.assertEqual(read_current(d)['state_id'],b['state_id'])
    def test_corrupt_root_refused(self):
        a=self.state();a['generation_sequence']=20
        with self.assertRaises(ValueError):validate_household_state(a,now=NOW)
    def test_failed_write_keeps_old(self):
        with tempfile.TemporaryDirectory() as d:
            a=self.state();publish_household_state(a,store=d,expected_current_id=None,guard=lambda:None)
            def fail():raise OSError('simulated full disk')
            with self.assertRaises(OSError):publish_household_state(self.state(a),store=d,expected_current_id=a['state_id'],guard=fail)
            self.assertEqual(read_current(d),a)
    def test_closed_schema_and_byte_limit(self):
        a=self.state();a['credential']='forbidden'
        with self.assertRaises(ValueError):validate_household_state(a,now=NOW)
    def test_retention_budget_refuses_without_deleting_originals(self):
        with tempfile.TemporaryDirectory() as d:
            a=self.state();publish_household_state(a,store=d,expected_current_id=None,guard=lambda:None)
            with self.assertRaises(ValueError):publish_household_state(self.state(a),store=d,expected_current_id=a['state_id'],guard=lambda:None,maximum_store_bytes=1)
            self.assertEqual(read_current(d),a)
