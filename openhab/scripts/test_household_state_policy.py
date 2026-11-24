import tempfile,unittest
from pathlib import Path
from household.state_policy import read_shared_policy
from household.codec import identity,canonical
class Policy(unittest.TestCase):
    def test_unset_is_pending_and_never_invents_reserve(self):
        with tempfile.TemporaryDirectory() as d:
            p,g=read_shared_policy(Path(d)/'none.json',now='2026-10-31T12:00:00Z');self.assertEqual(p,{'approved':False});g()
    def test_policy_identity_expiry_and_source_change_guard(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'policy.json';v=dict(schema='earthship-shared-household-advice-policy/v1',approved_at='2026-10-31T10:00:00Z',valid_until='2026-10-31T13:00:00Z',approval_ref='a'*64,reserve_soc_pct=20,plan_ahead_soc_pct=30,comfort_f=None,scenario_preference=['baseline']);v['policy_id']=identity(v);path.write_bytes(canonical(v));path.chmod(0o600)
            p,g=read_shared_policy(path,now='2026-10-31T12:00:00Z');self.assertTrue(p['approved']);self.assertEqual(p['energy']['reserve_soc_pct'],20);g()
            p,_=read_shared_policy(path,now='2026-10-31T13:00:00Z');self.assertFalse(p['approved'])
            path.write_bytes(b'{}')
            with self.assertRaises(ValueError):g()
