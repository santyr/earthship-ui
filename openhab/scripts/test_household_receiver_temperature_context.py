"""Receiver context remains separate from unknown sensor measurement clocks."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from household.codec import identity, canonical
from household.state_sources import snapshot_from_legacy
from household.state_history import HistoryStore
from household.action_history import record_snapshot_facts
from household.receiver_temperature_context import bind_receiver_temperature_context


NOW = '2026-11-04T11:00:00+00:00'
LATER = '2026-11-04T11:00:20+00:00'
ROLES = {'air_temperature':('thermal', 'indoor', 70),
         'mass_temperature':('thermal', 'north_wall', 68),
         'outdoor_temperature':('weather', 'outdoor', 40)}


def original(changes=None):
    domains = {'thermal':{}, 'weather':{}, 'energy':{}}
    for role, (domain, stream, value) in ROLES.items():
        ref = dict(source_identity='Weather_Temperature_Evidence_JSON:'+stream,
            digest=identity(['query', role]), source_epoch='receiver-v1',
            hardware_epoch=stream+'-sensor-v1', observed_at=None,
            received_at='2026-11-04T10:59:50+00:00', available_at=NOW,
            valid_until='2026-11-04T11:01:50+00:00', quality='qualified')
        row = dict(value=value, unit='degF', reason=None, evidence=ref)
        if changes is not None: changes(role, row)
        domains[domain][role] = row
    body = dict(domains=domains, as_of=NOW, code_revision='a'*40,
        config_revision='b'*64, temporal_policy={'max_age_seconds':{role:120 for role in ROLES}})
    return {**body, 'snapshot_id':identity(body)}


def base(raw):
    return snapshot_from_legacy(raw, known_at=NOW, include_unavailable=True, source_only=True)


class ReceiverTemperatureContext(unittest.TestCase):
    def test_three_scopes_preserve_unknown_physical_clock_and_original_bytes(self):
        raw = original(); before = canonical(raw); old = base(raw)
        new = bind_receiver_temperature_context(old.to_dict(), original_snapshot=raw).to_dict()
        self.assertEqual(canonical(raw), before)
        self.assertEqual(old.to_dict()['operating_context']['original_snapshot_id'], raw['snapshot_id'])
        keys = [k for k in new['fields'] if k.endswith('/receiver_proxy')]
        self.assertEqual(len(keys), 3)
        self.assertTrue(any('/mass_proxy/' in k for k in keys))
        for key in keys:
            field = new['fields'][key]
            self.assertEqual(field['kind'], 'derived_estimate')
            self.assertEqual(field['observed_at'], '2026-11-04T10:59:50+00:00')
            self.assertEqual(field['available_at'], NOW)
            self.assertEqual(field['valid_until'], '2026-11-04T11:01:50+00:00')
        for key, field in old.to_dict()['fields'].items():
            self.assertEqual(field, new['fields'][key])
            self.assertIsNone(field['observed_at'])
            self.assertIsNone(field['value'])
        context = new['operating_context']['receiver_temperature_context']
        self.assertFalse(context['physical_measurement_clock_inferred'])
        self.assertEqual(context['clock_basis'], 'receiver_first_observation')

    def test_no_cross_snapshot_or_modified_original_binding(self):
        raw = original(); old = base(raw).to_dict()
        bad = deepcopy(raw); bad['domains']['thermal']['air_temperature']['value'] = 80
        with self.assertRaises(ValueError): bind_receiver_temperature_context(old, original_snapshot=bad)
        bad.pop('snapshot_id'); bad['snapshot_id'] = identity(bad)
        with self.assertRaises(ValueError): bind_receiver_temperature_context(old, original_snapshot=bad)

    def test_binding_is_idempotent_and_does_not_refresh_expiry(self):
        raw = original(); a = bind_receiver_temperature_context(base(raw).to_dict(), original_snapshot=raw)
        b = bind_receiver_temperature_context(a.to_dict(), original_snapshot=raw)
        self.assertEqual(a.content, b.content)

    def test_existing_physical_clock_does_not_gain_a_second_proxy_owner(self):
        raw = original(lambda role,row:row['evidence'].update(observed_at='2026-11-04T10:59:50+00:00'))
        old = base(raw)
        self.assertEqual(bind_receiver_temperature_context(old.to_dict(), original_snapshot=raw).content, old.content)

    def test_history_keeps_estimates_out_of_measured_training_labels(self):
        from household.episodes import build_thermal_endpoint
        with tempfile.TemporaryDirectory() as d:
            raw = original(); store = HistoryStore(d)
            result = record_snapshot_facts(base(raw).to_dict(), original_snapshot=raw,
                store=store, available_at=NOW, guard=lambda:None)
            self.assertEqual(store.count(), 3)
            rows = [store._read_original(pin)[0] for pin in result['fact_ids']]
            self.assertTrue(all(row['schema'].endswith('/v2') for row in rows))
            row = next(row for row in rows if '/hallway/' in row['key'])
            self.assertEqual(row['kind'], 'derived_estimate')
            episode = build_thermal_endpoint(samples=[row], key=row['key'], target_at=NOW,
                origin='2026-11-04T10:00:00Z', known_at=NOW, maximum_endpoint_age_seconds=120)
            self.assertTrue(episode['censored'])
            self.assertIsNone(episode['target'])

    def test_new_query_wrapper_does_not_multiply_native_observations(self):
        with tempfile.TemporaryDirectory() as d:
            raw = original(); store = HistoryStore(d)
            first = record_snapshot_facts(base(raw).to_dict(), original_snapshot=raw,
                store=store, available_at=NOW, guard=lambda:None)
            before = {p.name:p.read_bytes() for p in (Path(d)/'originals').iterdir()}
            other = original(lambda role,row:row['evidence'].update(digest=identity(['new query', role])))
            second = record_snapshot_facts(base(other).to_dict(), original_snapshot=other,
                store=store, available_at=LATER, guard=lambda:None)
            self.assertEqual(first['fact_ids'], second['fact_ids'])
            self.assertEqual(store.count(), 3)
            self.assertEqual(before, {p.name:p.read_bytes() for p in (Path(d)/'originals').iterdir()})

    def test_unknown_epoch_and_unqualified_context_do_not_become_values(self):
        for change in ({'hardware_epoch':None}, {'quality':'unqualified'}):
            raw = original(lambda role,row:row['evidence'].update(change))
            bound = bind_receiver_temperature_context(base(raw).to_dict(), original_snapshot=raw).to_dict()
            self.assertTrue(all(f['value'] is None for k,f in bound['fields'].items() if k.endswith('/receiver_proxy')))

    def test_source_identity_and_unit_are_not_relabelled(self):
        raw = original(lambda role,row:row['evidence'].update(source_identity='unmapped-sensor'))
        bound = bind_receiver_temperature_context(base(raw).to_dict(), original_snapshot=raw).to_dict()
        self.assertFalse(any(k.endswith('/receiver_proxy') for k in bound['fields']))
        raw = original(lambda role,row:row.update(unit='degC'))
        typed = base(original()).to_dict(); typed.pop('snapshot_id')
        typed['operating_context']['original_snapshot_id'] = raw['snapshot_id']
        typed['snapshot_id'] = identity(typed)
        with self.assertRaisesRegex(ValueError, 'unit'):
            bind_receiver_temperature_context(typed, original_snapshot=raw)

    def test_expired_and_future_context_never_creates_historical_barriers(self):
        for change in ({'received_at':'2026-11-04T10:57:00+00:00',
                        'valid_until':'2026-11-04T10:59:00+00:00'},
                       {'available_at':'2026-11-04T11:01:00+00:00'}):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as d:
                raw = original(lambda role,row:row['evidence'].update(change))
                store = HistoryStore(d)
                result = record_snapshot_facts(base(raw).to_dict(), original_snapshot=raw,
                    store=store, available_at=NOW, guard=lambda:None)
                self.assertEqual(store.count(), 0)
                self.assertTrue(result['omitted'])

    def test_changed_wrapper_cannot_backdate_a_native_observation(self):
        with tempfile.TemporaryDirectory() as d:
            store = HistoryStore(d); raw = original()
            record_snapshot_facts(base(raw).to_dict(), original_snapshot=raw,
                store=store, available_at=LATER, guard=lambda:None)
            other = original(lambda role,row:row['evidence'].update(digest=identity(['later query', role])))
            with self.assertRaisesRegex(ValueError, 'backdated'):
                record_snapshot_facts(base(other).to_dict(), original_snapshot=other,
                    store=store, available_at=NOW, guard=lambda:None)
            self.assertEqual(store.count(), 3)

    def test_source_guard_cancels_before_any_context_write(self):
        with tempfile.TemporaryDirectory() as d:
            store = HistoryStore(d); raw = original()
            def cancelled(): raise ValueError('original source changed')
            with self.assertRaisesRegex(ValueError, 'original source changed'):
                record_snapshot_facts(base(raw).to_dict(), original_snapshot=raw,
                    store=store, available_at=NOW, guard=cancelled)
            self.assertEqual(store.count(), 0)

    def test_context_is_usable_as_an_explicit_estimated_feature(self):
        from household.features import build_features
        with tempfile.TemporaryDirectory() as d:
            store = HistoryStore(d); raw = original()
            record_snapshot_facts(base(raw).to_dict(), original_snapshot=raw,
                store=store, available_at=NOW, guard=lambda:None)
            spec = dict(feature_id='receiver_air', version='v3',
                key='thermal/hallway/air_temperature/receiver_proxy', unit='degF',
                window_seconds=10, transform_id='held_time_mean/v3',
                permitted_use='predictive', epoch_policy='single', minimum_samples=1,
                maximum_gap_seconds=120)
            result = build_features(snapshot=base(raw).to_dict(), history_reader=store.read_as_known,
                feature_specs=[spec], origin=NOW, known_at=NOW)
            field = result['values']['receiver_air']
            self.assertEqual(field['value'], 70)
            self.assertTrue(field['contains_estimated_input'])
