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

    def test_existing_thermal_opt_in_never_approves_energy_or_creates_task(self):
        from household.state_policy import read_effective_advice_policy
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);path=root/'thermal.json';v=dict(schema='earthship-provisional-advice-preferences/v1',enabled=True,comfort_min_f=70,comfort_max_f=76,timezone='America/Denver')
            path.write_bytes(canonical(v));path.chmod(0o600)
            policy,guard=read_effective_advice_policy(root/'shared.json',thermal_preferences_path=path,now='2026-10-31T12:00:00Z')
            self.assertFalse(policy['approved']);self.assertNotIn('energy',policy)
            self.assertEqual(policy['existing_thermal_preferences']['comfort_f'],{'low':70,'high':76})
            self.assertEqual(policy['thermal_preference_status'],'enabled');guard()
            later,_=read_effective_advice_policy(root/'shared.json',thermal_preferences_path=path,now='2026-10-31T12:01:00Z')
            self.assertEqual(later['policy_id'],policy['policy_id'])
            self.assertNotEqual(later['existing_thermal_preferences']['available_at'],policy['existing_thermal_preferences']['available_at'])
            path.write_bytes(b'{}')
            with self.assertRaises(ValueError):guard()

    def test_disabled_or_invalid_thermal_preferences_do_not_approve_domain(self):
        from household.state_policy import read_effective_advice_policy
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);path=root/'thermal.json'
            for raw,status in [(canonical(dict(schema='earthship-provisional-advice-preferences/v1',enabled=False,comfort_min_f=70,comfort_max_f=76,timezone='America/Denver')),'disabled'),(b'{}','invalid')]:
                path.write_bytes(raw);path.chmod(0o600)
                policy,guard=read_effective_advice_policy(root/'shared.json',thermal_preferences_path=path,now='2026-10-31T12:00:00Z')
                self.assertFalse(policy['approved']);self.assertEqual(policy['thermal_preference_status'],status);guard()

    def test_missing_thermal_preferences_remain_unknown_with_appearance_guard(self):
        from household.state_policy import read_effective_advice_policy
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);path=root/'thermal.json'
            policy,guard=read_effective_advice_policy(root/'shared.json',thermal_preferences_path=path,now='2026-10-31T12:00:00Z')
            self.assertIsNone(policy['existing_thermal_preferences']);guard()
            path.write_bytes(b'{}')
            with self.assertRaises(ValueError):guard()

    def test_unreadable_thermal_preferences_preserve_independent_approved_energy(self):
        from household.state_policy import read_effective_advice_policy
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);shared=root/'shared.json';thermal=root/'thermal.json'
            v=dict(schema='earthship-shared-household-advice-policy/v1',approved_at='2026-10-31T10:00:00Z',valid_until='2026-10-31T13:00:00Z',approval_ref='a'*64,reserve_soc_pct=20,plan_ahead_soc_pct=30,comfort_f=None,scenario_preference=['baseline'])
            v['policy_id']=identity(v);shared.write_bytes(canonical(v));shared.chmod(0o600)
            thermal.write_bytes(b'{}');thermal.chmod(0o644)
            p,g=read_effective_advice_policy(shared,thermal_preferences_path=thermal,now='2026-10-31T12:00:00Z')
            self.assertTrue(p['approved']);self.assertEqual(p['energy']['reserve_soc_pct'],20)
            self.assertEqual(p['thermal_preference_status'],'unavailable');self.assertIsNone(p['existing_thermal_preferences']);g()

    def test_malformed_shared_values_use_declared_policy_refusal(self):
        from household.state_policy import _shared_from_raw
        for field,values in [('comfort_f',[42,True,'warm',[],{'low':70},{'low':True,'high':76},{'low':70,'high':'76'}]),('approval_ref',[None,42,True,[],{}])]:
            for value in values:
                with self.subTest(field=field,value=value):
                    policy=dict(schema='earthship-shared-household-advice-policy/v1',approved_at='2026-10-31T10:00:00Z',valid_until='2026-10-31T13:00:00Z',approval_ref='a'*64,reserve_soc_pct=20,plan_ahead_soc_pct=30,comfort_f=None,scenario_preference=['baseline'])
                    policy[field]=value;policy['policy_id']=identity(policy)
                    with self.assertRaises(ValueError):
                        _shared_from_raw(canonical(policy),now='2026-10-31T12:00:00Z')
