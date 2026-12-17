"""One native observation can arrive through several immutable query packets."""
import tempfile
import unittest
from copy import deepcopy

from household.codec import identity
from household.state_history import HistoryStore, native_observation_id


def fact(**changes):
    value = dict(schema='earthship-household-history-fact/v2',
        key='thermal/hallway/air_temperature/receiver_proxy',
        event_at='2026-11-04T11:00:00+00:00', available_at='2026-11-04T11:01:00+00:00',
        valid_until='2026-11-04T11:02:00+00:00', source_ref='a'*64,
        value=70, reason=None, unit='degF', kind='derived_estimate', epoch='receiver-and-sensor-v1',
        supersedes_id=None)
    value.update(changes)
    value['native_observation_id'] = native_observation_id(value)
    return {**value, 'fact_id':identity(value)}


class NativeFactIdentity(unittest.TestCase):
    def test_new_wrapper_retains_first_original_and_interpretation(self):
        with tempfile.TemporaryDirectory() as d:
            store = HistoryStore(d); first = fact()
            a = store.append_fact(first)
            b = store.append_fact(fact(source_ref='b'*64, available_at='2026-11-04T11:01:30+00:00'))
            self.assertEqual(a, b)
            self.assertEqual(store.count(), 1)
            result = store.read_as_known(keys=[first['key']], as_of=first['event_at'],
                known_at='2026-11-04T11:02:00+00:00')
            self.assertEqual(result, [first])
            store.rebuild_index()
            self.assertEqual(store.append_fact(fact(source_ref='c'*64)), a)

    def test_conflicting_value_expiry_and_backdating_are_refused(self):
        with tempfile.TemporaryDirectory() as d:
            store = HistoryStore(d); store.append_fact(fact())
            for changes in ({'value':71}, {'valid_until':'2026-11-04T11:03:00+00:00'},
                            {'available_at':'2026-11-04T11:00:30+00:00'}):
                with self.subTest(changes=changes), self.assertRaises(ValueError):
                    store.append_fact(fact(source_ref='b'*64, **changes))
            self.assertEqual(store.count(), 1)

    def test_unchanged_new_native_observation_and_epoch_remain_distinct(self):
        with tempfile.TemporaryDirectory() as d:
            store = HistoryStore(d)
            for changes in ({}, {'event_at':'2026-11-04T11:00:01+00:00'}, {'epoch':'new-sensor'}):
                store.append_fact(fact(**changes))
            self.assertEqual(store.count(), 3)

    def test_explicit_correction_does_not_mutate_original(self):
        with tempfile.TemporaryDirectory() as d:
            store = HistoryStore(d); old = fact(); store.append_fact(old)
            new = fact(value=72, supersedes_id=old['fact_id'])
            store.append_fact(new)
            self.assertNotEqual(old['native_observation_id'], new['native_observation_id'])
            self.assertEqual(store.count(), 2)

    def test_identity_and_native_provenance_are_required(self):
        with tempfile.TemporaryDirectory() as d:
            store = HistoryStore(d)
            for changes in ({'native_observation_id':'f'*64}, {'epoch':None}, {'kind':'operator_report'}):
                row = deepcopy(fact()); row.update(changes)
                row['fact_id'] = identity({k:v for k,v in row.items() if k!='fact_id'})
                with self.subTest(changes=changes), self.assertRaises(ValueError): store.append_fact(row)

    def test_v1_does_not_gain_new_identity_semantics(self):
        with tempfile.TemporaryDirectory() as d:
            store = HistoryStore(d)
            for source in ('a'*64, 'b'*64):
                row = fact(source_ref=source); row.pop('native_observation_id'); row.pop('fact_id')
                row['schema'] = 'earthship-household-history-fact/v1'; row['fact_id'] = identity(row)
                store.append_fact(row)
            self.assertEqual(store.count(), 2)
