"""Synthetic receipt boundaries, with no device, broker or service access."""
from datetime import datetime
import unittest

from household.power_capture import collect_charger_source
from household.power_snapshot import charger_context_row
from household.state_fields import build_household_snapshot, normalize_observation
from test_household_state_contracts import NOW, receipt, snapshot, spec


class Sources(unittest.TestCase):
    def test_mapping_change_ends_old_epoch(self):
        for name in ('mapping_epoch', 'source_epoch', 'hardware_epoch', 'transform_version',
                     'key', 'temporal_kind', 'value_type', 'kind'):
            with self.subTest(name=name):
                raw = dict(receipt(), **{name: 'other'})
                with self.assertRaisesRegex(ValueError, name):
                    normalize_observation(raw, field_spec=spec(), available_at=NOW)
        for epoch in ('m1', 'm2'):
            raw = dict(receipt(), mapping_epoch=epoch)
            field = normalize_observation(raw, field_spec=dict(spec(), mapping_epoch=epoch),
                                          available_at=NOW)
            self.assertEqual(field['mapping_epoch'], epoch)
        with self.assertRaisesRegex(ValueError, 'mapping_epoch'):
            normalize_observation(dict(receipt(), mapping_epoch=None), field_spec=spec(), available_at=NOW)

    def test_source_availability_cannot_move_earlier(self):
        late = '2026-10-31T12:01:00Z'
        with self.assertRaisesRegex(ValueError, 'available_at'):
            normalize_observation(dict(receipt(), available_at=late), field_spec=spec(), available_at=NOW)
        field = normalize_observation(receipt(), field_spec=spec(), available_at=late)
        self.assertEqual(snapshot([field]).to_dict()['fields'][field['key']]['reason'], 'future_source')

    def test_restore_does_not_confirm_device(self):
        for evidence in ('restore', 'restore_on_startup', 'command', 'autoupdate'):
            raw = dict(receipt(), evidence_class=evidence)
            field = normalize_observation(raw, field_spec=spec(), available_at=NOW)
            self.assertIsNone(field['value'])
            self.assertEqual(field['reason'], 'not_physical_observation')

    def test_unchanged_poll_is_fresh(self):
        unchanged = '2026-10-30T08:00:00Z'
        raw = dict(receipt(), last_changed_at=unchanged)
        field = normalize_observation(raw, field_spec=spec(), available_at=NOW)
        view = snapshot([field]).to_dict()['fields'][field['key']]
        self.assertEqual(view['last_changed_at'], unchanged)
        self.assertEqual(view['observed_at'], NOW)
        self.assertEqual(view['status'], 'available')

    def test_idle_inverter_not_active_mppt(self):
        now = datetime.fromisoformat(NOW)
        items = {'Schneider_ChargerStatus_LastUpdate': NOW, 'ChargerStatus': 'Bulk',
                 'MPPT60_Native_ChargerStatusCode': '769', 'inverter_status': 'Idle'}
        def read():
            original = collect_charger_source(reader=lambda key, remaining: items[key],
                                              clock=lambda: now, remaining=lambda: 5)
            return charger_context_row(original, as_of=now)
        self.assertEqual(read()['value'], 'bulk')
        items['ChargerStatus'] = items['inverter_status']
        self.assertEqual(read()['reason'], 'charger_stage_mapping_mismatch')
        self.assertIsNone(read()['value'])

    def test_unknown_vent_does_not_erase_pv(self):
        pv = dict(spec('mppt'), key='energy/charge_controller/dc_input_power/input_terminal', unit='W')
        vent = dict(spec('vent'), key='thermal/vent/position/physical_feedback', unit='percent')
        fields = [
            normalize_observation(dict(receipt(810), source_id='mppt'), field_spec=pv, available_at=NOW),
            normalize_observation(dict(receipt(None), source_id='vent', reason='uncommissioned'),
                                  field_spec=vent, available_at=NOW),
        ]
        groups = {key: dict(required_fields=[s['key']], max_skew_seconds=0)
                  for key, s in [('pv', pv), ('vent', vent)]}
        state = build_household_snapshot(
            observations=fields, estimates=[], entity_registry={'epoch': 'e1'},
            operating_context={}, as_of=NOW, known_at=NOW, temporal_policy={'groups': groups},
            code_revision='a'*40, config_revision='b'*64).to_dict()
        self.assertTrue(state['completeness']['pv']['available'])
        self.assertEqual(state['fields'][pv['key']]['value'], 810)
        self.assertFalse(state['completeness']['vent']['available'])
        self.assertIsNone(state['fields'][vent['key']]['value'])

    def test_explicit_matching_binding_preserves_original_field(self):
        binding = spec()
        raw = receipt()
        legacy = normalize_observation(raw, field_spec=binding, available_at=NOW)
        explicit = {**raw, **binding, 'kind': 'measurement', 'available_at': '2026-10-31T06:00:00-06:00'}
        result = normalize_observation(explicit, field_spec=binding, available_at=NOW)
        self.assertEqual(result, legacy)
        self.assertEqual(snapshot([result]).to_dict(), snapshot([legacy]).to_dict())
