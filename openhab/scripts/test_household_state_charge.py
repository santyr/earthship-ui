import unittest
from household_charge_context import derive_charge_context
from household_charge_accounting import reconcile_charge_episode
def e(value):return dict(value=value,qualified=True,hardware_epoch='bank1',observed_at='2026-10-31T11:59:00Z',available_at='2026-10-31T11:59:00Z',valid_until='2026-10-31T12:05:00Z',source_ref='a'*64)
class Charge(unittest.TestCase):
    def test_100_absorption_not_complete(self):
        c=derive_charge_context(phase_evidence=e('absorption'),soc_evidence=e(100),battery_power_evidence=e(500),now='2026-10-31T12:00:00Z')
        self.assertEqual(c['direction'],'charging');self.assertEqual(c['completion'],'unknown');self.assertIsNone(c['completion_eta_minutes'])
        c=derive_charge_context(phase_evidence=e('absorption'),soc_evidence=e(100),battery_power_evidence=e(-20),now='2026-10-31T12:00:00Z')
        self.assertEqual(c['direction'],'discharging')
    def test_saturated_energy_is_terminal_not_capacity(self):
        c=reconcile_charge_episode(ordered_power_intervals=[{'start':'2026-10-31T10:00:00Z','end':'2026-10-31T11:00:00Z','power_w':500},{'start':'2026-10-31T11:00:00Z','end':'2026-10-31T11:30:00Z','power_w':-100}],charge_milestones=[],coverage_policy={})
        self.assertEqual(c['terminal_charge_kwh'],.5);self.assertEqual(c['terminal_discharge_kwh'],.05);self.assertIsNone(c['recoverable_storage_kwh'])
    def test_transition_milestones_require_preceding_state_and_available_history(self):
        history=[dict(target='reported_soc',value=99,qualified=True,hardware_epoch='bank1',observed_at='2026-10-31T10:00:00Z',available_at='2026-10-31T10:00:00Z'),dict(target='reported_soc',value=100,qualified=True,hardware_epoch='bank1',observed_at='2026-10-31T11:00:00Z',available_at='2026-10-31T11:00:00Z')]
        c=derive_charge_context(phase_evidence=e('absorption'),soc_evidence=e(100),battery_power_evidence=e(500),history=history,now='2026-10-31T12:00:00Z')
        self.assertEqual(c['first_reported_100_at'],'2026-10-31T11:00:00Z');self.assertIsNone(c['absorption_transition_at'])

    def test_native_charger_stages_are_preserved_without_completion_claims(self):
        for phase in ('not_charging','bulk','absorption','overcharge','equalize','float','no_float','constant_vi','disabled'):
            with self.subTest(phase=phase):
                c=derive_charge_context(phase_evidence=e(phase),soc_evidence=e(100),battery_power_evidence=e(-20),now='2026-10-31T12:00:00Z')
                self.assertEqual(c['phase'],phase);self.assertEqual(c['direction'],'discharging')
                self.assertEqual(c['completion'],'unknown');self.assertIsNone(c['completion_eta_minutes'])

    def test_unqualified_or_changed_epoch_breaks_transition_evidence(self):
        for middle in (dict(qualified=False,hardware_epoch='bank1',value=99),dict(qualified=True,hardware_epoch='bank2',value=99),dict(qualified=True,hardware_epoch='bank1',value=None)):
            history=[dict(target='reported_soc',value=99,qualified=True,hardware_epoch='bank1',observed_at='2026-10-31T10:00:00Z',available_at='2026-10-31T10:00:00Z'),
                     dict(target='reported_soc',observed_at='2026-10-31T10:30:00Z',available_at='2026-10-31T10:30:00Z',**middle),
                     dict(target='reported_soc',value=100,qualified=True,hardware_epoch='bank1',observed_at='2026-10-31T11:00:00Z',available_at='2026-10-31T11:00:00Z')]
            c=derive_charge_context(phase_evidence=e('float'),soc_evidence=e(100),battery_power_evidence=e(0),history=history,now='2026-10-31T12:00:00Z')
            self.assertIsNone(c['first_reported_100_at'])
