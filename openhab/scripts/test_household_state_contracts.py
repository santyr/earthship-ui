"""Synthetic contract cases; no household device or provider transport."""
import copy, unittest
from household.state_fields import normalize_observation, build_household_snapshot, restore_shared_snapshot

NOW='2026-10-31T12:00:00+00:00'
def spec(entity='hall', **kw):
    return dict(key=f'thermal/{entity}/temperature/sensor_location', value_type='number', unit='degF',
        source_id=entity, source_epoch='s1', hardware_epoch='h1', mapping_epoch='m1', transform_version='identity/v1',
        temporal_kind='point', max_age_seconds=300, **kw)
def receipt(value=70, **kw):
    return dict(value=value, observed_at=NOW, received_at=NOW, available_at=NOW,
        valid_until='2026-10-31T12:05:00+00:00', source_ref='a'*64, source_id='hall',
        evidence_class='native_observation', **kw)
def snapshot(fields, *, groups=None):
    return build_household_snapshot(observations=fields, estimates=[],entity_registry={'epoch':'e1'},
        operating_context={}, as_of=NOW,known_at=NOW,temporal_policy={'groups':{} if groups is None else groups},
        code_revision='a'*40,config_revision='b'*64)
class Contracts(unittest.TestCase):
    def test_old_snapshot_replay_unchanged(self):
        """Replay a synthetic golden snapshot made by the original v1 commit."""
        from datetime import datetime
        from hashlib import sha256
        from pathlib import Path
        from unittest.mock import patch
        from household.codec import canonical, loads
        from household.evidence import EvidenceRef, Observation, ROLES
        from household.model_snapshot import restore_snapshot
        from household.snapshot import build_snapshot

        raw = Path(__file__).with_name('fixtures').joinpath(
            'household-snapshot-original-v1.json').read_bytes()
        self.assertEqual(sha256(raw).hexdigest(),
                         '813f5cb9be59e51e788fa1d89cbe884865768150ef556466b5ad2a0af6919650')
        fixture = loads(raw)
        self.assertIs(fixture['synthetic'], True)
        self.assertEqual(fixture['origin_revision'],
                         '24316f32a4a6986969e986a228456e12c956e679')
        original = fixture['snapshot']
        body = {key: value for key, value in original.items() if key != 'snapshot_id'}
        content = canonical(body)
        self.assertEqual(sha256(content).hexdigest(), original['snapshot_id'])
        self.assertEqual(ROLES, {
            'battery_soc': ('energy', 'percent'), 'pv_day_wh': ('energy', 'Wh'),
            'air_temperature': ('thermal', 'degF'), 'mass_temperature': ('thermal', 'degF'),
            'outdoor_temperature': ('weather', 'degF'), 'water_inventory': ('water', 'litre')})
        observations = []
        clocks = ('observed_at', 'received_at', 'available_at', 'valid_until', 'assessed_at')
        for domain in original['domains'].values():
            for row in domain.values():
                if row['evidence'] is None:
                    continue
                evidence = dict(row['evidence'])
                for key in clocks:
                    if evidence[key] is not None:
                        evidence[key] = datetime.fromisoformat(evidence[key])
                evidence['parent_digests'] = tuple(evidence['parent_digests'])
                observations.append(Observation(EvidenceRef(**evidence), row['value'], row['unit']))

        # Replay is evaluated at its original clock, even after the source expiry.
        with patch('builtins.open', side_effect=AssertionError('live replay read')), \
             patch.object(Path, 'read_bytes', side_effect=AssertionError('live replay read')):
            replayed = build_snapshot(observations,
                as_of=datetime.fromisoformat(original['as_of']),
                created_at=datetime.fromisoformat(original['created_at']),
                code_revision=original['code_revision'], config_revision=original['config_revision'],
                **original['temporal_policy'])
            restored = restore_snapshot(original)
            self.assertEqual(restored.content, content)
            self.assertEqual(replayed.content, content)
            self.assertEqual(replayed.to_dict(), original)
            self.assertEqual(restored.to_dict(), original)
            detached = restored.to_dict()
            detached['domains']['energy']['battery_soc']['value'] = 0
            self.assertEqual(restored.to_dict(), original)
        self.assertEqual(original['schema'], 'earthship-household-snapshot/v1')
        self.assertEqual(original['completeness'], {'battery_display': True, 'thermal_forecast': False})
        with self.assertRaises(ValueError):
            Observation(observations[0].ref, True, observations[0].unit)

    def test_two_zone_temperatures_keep_identity(self):
        fields=[normalize_observation(receipt(),field_spec=spec(),available_at=NOW),normalize_observation({**receipt(72),'source_id':'bed'},field_spec=spec('bed'),available_at=NOW)]
        s=snapshot(fields); self.assertEqual(len(s.to_dict()['fields']),2)
        for entity,value in (('hall',70),('bed',72)):
            actual=s.to_dict()['fields'][f'thermal/{entity}/temperature/sensor_location']
            self.assertEqual(actual['value'],value)
            self.assertEqual(actual['source_id'],entity)
            self.assertEqual(actual['unit'],'degF')
        from household.model_snapshot import restore_snapshot
        self.assertEqual(restore_snapshot(s.to_dict()).content, s.content)
    def test_boolean_not_numeric(self):
        with self.assertRaises(ValueError):normalize_observation(receipt(True),field_spec=spec(),available_at=NOW)
    def test_unknown_position_is_not_closed(self):
        shade={**spec(),'key':'thermal/front_shade/position/physical_feedback',
               'unit':'percent','minimum':0,'maximum':100}
        f=normalize_observation({**receipt(None),'reason':'uncommissioned'},field_spec=shade,available_at=NOW)
        restored=restore_shared_snapshot(snapshot([f]).to_dict()).to_dict()['fields'][shade['key']]
        self.assertIsNone(restored['value']);self.assertEqual(restored['reason'],'uncommissioned')
        self.assertEqual(restored['status'],'unavailable');self.assertEqual(restored['unit'],'percent')
    def test_one_selected_owner_per_semantic_key(self):
        f=normalize_observation(receipt(),field_spec=spec(),available_at=NOW)
        with self.assertRaises(ValueError):snapshot([f,f])
    def test_future_availability_excluded(self):
        f=normalize_observation(receipt(),field_spec=spec(),available_at='2026-10-31T12:01:00+00:00')
        self.assertIsNone(snapshot([f]).to_dict()['fields'][f['key']]['value'])
    def test_autoupdate_not_motor_feedback(self):
        f=normalize_observation({**receipt(),'evidence_class':'autoupdate'},field_spec=spec(),available_at=NOW)
        self.assertIsNone(f['value']); self.assertEqual(f['reason'],'not_physical_observation')
    def test_sensor_epoch_change_preserved(self):
        old=snapshot([normalize_observation(receipt(),field_spec=spec(),available_at=NOW)])
        original=old.content
        f=normalize_observation(receipt(),field_spec={**spec(),'hardware_epoch':'h2'},available_at=NOW)
        new=snapshot([f])
        self.assertEqual(f['hardware_epoch'],'h2')
        self.assertNotEqual(old.snapshot_id,new.snapshot_id)
        restored=restore_shared_snapshot(old.to_dict())
        self.assertEqual(restored.content,original)
        self.assertEqual(restored.to_dict()['fields'][f['key']]['hardware_epoch'],'h1')
    def test_detached_copy_and_digest(self):
        s=snapshot([]); v=s.to_dict();v['operating_context']['changed']=True
        self.assertNotIn('changed',s.to_dict()['operating_context'])
        with self.assertRaises(ValueError):restore_shared_snapshot(v)
    def test_forged_available_null_refused(self):
        f=normalize_observation(receipt(),field_spec=spec(),available_at=NOW);f['value']=None
        with self.assertRaises(ValueError):snapshot([f])
    def test_unsupported_units_and_transform_refused(self):
        with self.assertRaises(ValueError):normalize_observation(receipt(),field_spec={**spec(),'unit':'kelvin_guess'},available_at=NOW)
    def test_snapshot_and_restore_require_causal_last_change(self):
        from household.codec import identity

        field = normalize_observation(receipt(), field_spec=spec(), available_at=NOW)
        for changed_at in ('invalid-clock', '2026-10-31T12:00:01Z'):
            with self.subTest(changed_at=changed_at):
                document = snapshot([field]).to_dict()
                document['fields'][field['key']]['last_changed_at'] = changed_at
                document.pop('snapshot_id')
                document['snapshot_id'] = identity(document)
                with self.assertRaises(ValueError):
                    restore_shared_snapshot(document)
                with self.assertRaises(ValueError):
                    snapshot([{**field, 'last_changed_at': changed_at}])

    def test_fresh_unchanged_native_poll(self):
        f=normalize_observation({**receipt(),'last_changed_at':'2026-10-30T00:00:00Z'},field_spec=spec(),available_at=NOW)
        self.assertEqual(snapshot([f]).to_dict()['fields'][f['key']]['value'],70)
    def test_uncommissioned_field_has_no_fabricated_clocks_or_source(self):
        f=normalize_observation(dict(value=None,reason='uncommissioned',source_id='hall',source_ref=None,observed_at=None,received_at=None,valid_until=None),field_spec={**spec(),'source_epoch':None,'hardware_epoch':None,'mapping_epoch':None},available_at=None)
        result=snapshot([f]).to_dict()['fields'][f['key']]
        self.assertIsNone(result['source_ref']);self.assertIsNone(result['observed_at']);self.assertEqual(result['reason'],'uncommissioned')
    def test_missing_native_observation_clock_cannot_be_renewed_by_reread(self):
        with self.assertRaises(ValueError):normalize_observation({**receipt(),'observed_at':None},field_spec=spec(),available_at=NOW)
    def test_enum_state_requires_documented_vocabulary(self):
        s={**spec(),'value_type':'enum','unit':'enum','temporal_kind':'enum_state','enum_values':['bulk','absorption','float']}
        f=normalize_observation(receipt('absorption'),field_spec=s,available_at=NOW)
        self.assertEqual(f['value'],'absorption')
        with self.assertRaises(ValueError):normalize_observation(receipt('invented_phase'),field_spec=s,available_at=NOW)
    def test_mismatched_physical_scope_refused(self):
        with self.assertRaisesRegex(ValueError,'physical_scope'):
            normalize_observation(receipt(physical_scope='whole_zone'),field_spec=spec(),available_at=NOW)
    def test_mismatched_entity_refused(self):
        with self.assertRaisesRegex(ValueError,'entity_id'):
            normalize_observation(receipt(entity_id='bed'),field_spec=spec(),available_at=NOW)
    def test_receipt_unit_cannot_be_relabelled(self):
        with self.assertRaisesRegex(ValueError,'unit'):
            normalize_observation(receipt(unit='degC'),field_spec=spec(),available_at=NOW)
    def test_matching_receipt_semantics_preserve_existing_field_bytes(self):
        plain=normalize_observation(receipt(),field_spec=spec(),available_at=NOW)
        explicit=normalize_observation(receipt(unit='degF',entity_id='hall',physical_scope='sensor_location'),field_spec=spec(),available_at=NOW)
        self.assertEqual(explicit,plain)
    def test_stale_native_observation_keeps_original_clocks(self):
        f=normalize_observation(receipt(),field_spec=spec(),available_at=NOW)
        s=build_household_snapshot(observations=[f],estimates=[],entity_registry={'epoch':'e1'},operating_context={},
            as_of='2026-10-31T12:05:00+00:00',known_at='2026-10-31T12:05:00+00:00',
            temporal_policy={'groups':{}},code_revision='a'*40,config_revision='b'*64)
        field=s.to_dict()['fields'][f['key']]
        self.assertIsNone(field['value']);self.assertEqual(field['reason'],'expired_source')
        for name in ('observed_at','received_at','available_at','valid_until'):
            self.assertEqual(field[name],f[name])
    def test_field_group_skew_does_not_invalidate_unrelated_observations(self):
        hall=normalize_observation(receipt(),field_spec=spec(),available_at=NOW)
        earlier='2026-10-31T11:59:30+00:00'
        bed=normalize_observation({**receipt(72),'source_id':'bed','observed_at':earlier,'received_at':earlier},
            field_spec=spec('bed'),available_at=earlier)
        for limit,expected in ((45,True),(20,False)):
            s=build_household_snapshot(observations=[hall,bed],estimates=[],entity_registry={'epoch':'e1'},operating_context={},
                as_of=NOW,known_at=NOW,temporal_policy={'groups':{'paired_temperature':{
                    'required_fields':[hall['key'],bed['key']],'max_skew_seconds':limit}}},
                code_revision='a'*40,config_revision='b'*64).to_dict()
            self.assertEqual(s['completeness']['paired_temperature']['available'],expected)
            self.assertEqual([s['fields'][f['key']]['status'] for f in (hall,bed)],['available','available'])

    def test_group_requires_bounded_unique_semantic_field_keys(self):
        hall = normalize_observation(receipt(), field_spec=spec(), available_at=NOW)
        key = hall['key']
        invalid_groups = {'string': key, 'mapping': {key: True}, 'duplicates': [key, key],
                          'number': [0], 'unqualified': ['unqualified'], 'oversized': [key] * 257}
        for label, invalid in invalid_groups.items():
            with self.subTest(required_fields=label), self.assertRaisesRegex(ValueError, 'bounded unique semantic fields'):
                snapshot([hall], groups={'thermal': {'required_fields': invalid, 'max_skew_seconds': 0}})

        groups = {'thermal': {'required_fields': [key, spec('bed')['key']], 'max_skew_seconds': 0}}
        original = snapshot([hall], groups=groups).to_dict()
        self.assertEqual(original['fields'][key]['status'], 'available')
        self.assertEqual(original['completeness']['thermal'],
                         {'available': False, 'reason': 'required_source_unavailable_or_skewed'})
        self.assertEqual(restore_shared_snapshot(original).to_dict(), original)
