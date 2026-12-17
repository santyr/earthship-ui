import unittest
from household_charge_context import derive_charge_context
from household_charge_accounting import reconcile_charge_episode
def e(value):return dict(value=value,qualified=True,hardware_epoch='bank1',observed_at='2026-10-31T11:59:00Z',available_at='2026-10-31T11:59:00Z',valid_until='2026-10-31T12:05:00Z',source_ref='a'*64)
class Charge(unittest.TestCase):
    def test_empty_episode_is_unknown_but_observed_zero_is_measured(self):
        milestones = ['a' * 64]
        for intervals, expected, coverage in (
            ([], None, 'no_observed_intervals'),
            ([dict(start='2026-10-31T10:00:00Z', end='2026-10-31T11:00:00Z',
                   power_w=0)], 0., 'observed_intervals_only'),
        ):
            with self.subTest(coverage=coverage):
                episode = reconcile_charge_episode(ordered_power_intervals=intervals,
                    charge_milestones=milestones, coverage_policy={})
                self.assertEqual(episode['terminal_charge_kwh'], expected)
                self.assertEqual(episode['terminal_discharge_kwh'], expected)
                self.assertEqual(episode['coverage'], coverage)
                self.assertEqual(episode['milestones'], milestones)
                self.assertIsNone(episode['recoverable_storage_kwh'])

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

    def test_completion_requires_same_known_bank_epoch(self):
        for epoch in ('bank2', None):
            with self.subTest(epoch=epoch):
                complete={**e(True),'hardware_epoch':epoch,'evidence_class':'verified_completion'}
                c=derive_charge_context(phase_evidence=e('float'),soc_evidence=e(100),battery_power_evidence=e(0),completion_evidence=complete,now='2026-10-31T12:00:00Z')
                self.assertEqual(c['completion'],'unknown')
                self.assertIsNone(c['completion_eta_minutes'])
        complete={**e(True),'evidence_class':'verified_completion'}
        c=derive_charge_context(phase_evidence=e('float'),soc_evidence=e(100),battery_power_evidence=e(0),completion_evidence=complete,now='2026-10-31T12:00:00Z')
        self.assertEqual(c['completion'],'confirmed')
        c=derive_charge_context(phase_evidence=e('float'),soc_evidence={**e(100),'hardware_epoch':None},battery_power_evidence=e(0),completion_evidence=complete,now='2026-10-31T12:00:00Z')
        self.assertEqual(c['completion'],'unknown')

    def test_impossible_source_clock_order_cannot_confirm_completion(self):
        complete={**e(True),'evidence_class':'verified_completion','available_at':'2026-10-31T11:58:00Z'}
        c=derive_charge_context(phase_evidence=e('float'),soc_evidence=e(100),battery_power_evidence=e(0),completion_evidence=complete,now='2026-10-31T12:00:00Z')
        self.assertEqual(c['completion'],'unknown')
        for field in ('phase_evidence','soc_evidence','battery_power_evidence'):
            with self.subTest(field=field):
                inputs=dict(phase_evidence=e('absorption'),soc_evidence=e(100),battery_power_evidence=e(500))
                inputs[field]['available_at']='2026-10-31T11:58:00Z'
                c=derive_charge_context(**inputs,now='2026-10-31T12:00:00Z')
                self.assertIsNone(c[dict(phase_evidence='phase',soc_evidence='reported_soc_pct',battery_power_evidence='terminal_power_w')[field]])

    def test_expired_or_invalid_current_soc_cannot_bind_completion(self):
        for changes in ({'value':None},{'qualified':False},{'valid_until':'2026-10-31T12:00:00Z'}):
            with self.subTest(changes=changes):
                complete={**e(True),'evidence_class':'verified_completion'}
                c=derive_charge_context(phase_evidence=e('float'),soc_evidence={**e(100),**changes},battery_power_evidence=e(0),completion_evidence=complete,now='2026-10-31T12:00:00Z')
                self.assertEqual(c['completion'],'unknown')
