"""Historical time support, not sample frequency, determines v3 weights."""
from datetime import datetime, timedelta, timezone
from copy import deepcopy
import unittest

from household.codec import identity
from household.features import build_features, build_training_dataset


START = datetime(2026, 11, 1, 7, tzinfo=timezone.utc)
ORIGIN = (START + timedelta(hours=1)).isoformat()
KEY = 'thermal/hall/temperature/sensor_location'


def sample(minute, value=60, **changes):
    at = START + timedelta(minutes=minute)
    body = dict(schema='earthship-household-history-fact/v1', key=KEY,
        event_at=at.isoformat(), available_at=at.isoformat(), source_ref='a'*64,
        value=value, reason=None, unit='degF', kind='measurement', epoch='hall-v1',
        valid_until=(at+timedelta(hours=1)).isoformat())
    body.update(changes)
    return {**body, 'fact_id':identity(body)}


def spec(**changes):
    body = dict(feature_id='hall_mean', version='v3', key=KEY, unit='degF',
        window_seconds=3600, transform_id='held_time_mean/v3',
        permitted_use='predictive', epoch_policy='single', minimum_samples=1,
        maximum_gap_seconds=3600)
    return {**body, **changes}


class WeightedFeatures(unittest.TestCase):
    def build(self, rows, registry=None, known_at=ORIGIN):
        self.query = None
        def read(**kwargs):
            self.query = kwargs
            return rows
        self.reader = read
        return build_features(snapshot={'snapshot_id':'b'*64}, history_reader=read,
            feature_specs=registry or [spec()], origin=ORIGIN, known_at=known_at)

    def value(self, rows, **kwargs):
        return self.build(rows, **kwargs)['values']['hall_mean']

    def test_irregular_frequency_does_not_become_time_weight(self):
        out = self.value([sample(0, 60), sample(45, 80)])
        self.assertEqual(out['value'], 65)
        self.assertEqual(out['covered_seconds'], 3600)
        self.assertEqual(out['missing_seconds'], 0)
        self.assertTrue(out['contains_estimate'])
        self.assertEqual(out['support_semantics'], 'source_validity_bounded_hold')

    def test_signed_terminal_power_can_average_to_a_supported_zero(self):
        rows = [sample(0, -500, unit='W'), sample(30, 500, unit='W')]
        out = self.value(rows, registry=[spec(unit='W')])
        self.assertEqual(out['value'], 0)
        self.assertIsNone(out['reason'])

    def test_reader_cannot_exceed_original_inventory_bound(self):
        with self.assertRaisesRegex(ValueError, 'bounded'):
            self.value([sample(0)]*4097)

    def test_predecessor_covers_start_with_bounded_history_query(self):
        rows = [sample(-10, 60), sample(30, 80)]
        self.assertEqual(self.value(rows)['value'], 70)
        self.assertEqual(self.query['policy']['event_from'],
            (START-timedelta(hours=1)).isoformat())
        self.assertEqual(self.query['policy']['limit'], 4096)

    def test_expiry_and_hold_bound_never_bridge_a_gap(self):
        rows = [sample(0, 60, valid_until=(START+timedelta(minutes=15)).isoformat()),
                sample(30, 80)]
        out = self.value(rows)
        self.assertIsNone(out['value'])
        self.assertEqual(out['covered_seconds'], 2700)
        self.assertEqual(out['missing_seconds'], 900)
        out = self.value([sample(0), sample(30)], registry=[spec(maximum_gap_seconds=1200)])
        self.assertIsNone(out['value'])
        self.assertEqual(out['covered_seconds'], 2400)

    def test_missing_start_is_not_filled_backwards(self):
        out = self.value([sample(10)])
        self.assertIsNone(out['value'])
        self.assertEqual(out['missing_seconds'], 600)

    def test_invalid_receipt_stops_previous_hold_until_recovery(self):
        rows = [sample(0), sample(20, None, reason='disconnected'), sample(40, 80)]
        out = self.value(rows)
        self.assertIsNone(out['value'])
        self.assertEqual(out['covered_seconds'], 2400)

    def test_half_open_window_ignores_zero_duration_endpoint(self):
        self.assertEqual(self.value([sample(0), sample(60, None, reason='disconnected')])['value'], 60)

    def test_duplicate_delivery_is_idempotent_but_conflicting_clock_is_missing(self):
        row = sample(0)
        self.assertEqual(self.build([row]), self.build([row, row]))
        out = self.value([row, sample(0, 80), sample(30, 90)])
        self.assertIsNone(out['value'])
        self.assertIn('ambiguous_observation_clock', out['censor_reasons'])
        self.assertEqual(out['covered_seconds'], 1800)

    def test_known_correction_supersedes_without_changing_prior_knowledge(self):
        old = sample(0)
        new = sample(0, 80, available_at=(START+timedelta(minutes=30)).isoformat(),
                     supersedes_id=old['fact_id'])
        self.assertEqual(self.value([old, new])['value'], 80)
        self.assertEqual(self.value([old, new], known_at=(START+timedelta(minutes=20)).isoformat())['value'], 60)

    def test_late_or_future_observation_cannot_enter_the_feature(self):
        late = sample(30, 100, available_at=(START+timedelta(hours=2)).isoformat())
        self.assertEqual(self.value([sample(0), late, sample(70, 100)])['value'], 60)
        self.assertIsNone(self.value([late])['value'])

    def test_epoch_change_or_estimated_input_is_explicit(self):
        out = self.value([sample(0), sample(30, 80, epoch='replacement')])
        self.assertIsNone(out['value'])
        self.assertIn('mixed_or_unknown_epoch', out['censor_reasons'])
        out = self.value([sample(0, kind='derived_estimate')])
        self.assertEqual(out['value'], 60)
        self.assertTrue(out['contains_estimated_input'])

    def test_malformed_original_and_wrong_unit_are_refused_or_censored(self):
        bad = sample(0); bad['value'] = 90
        with self.assertRaises(ValueError): self.value([bad])
        # Native-unit rebinding is refused by the existing original-fact reader.
        with self.assertRaises(ValueError): self.value([sample(0, unit='degC')])

    def test_microsecond_boundaries_conserve_complete_support(self):
        rows = [sample(0)]
        for offset in (1, 123457, 2345678, 123456789, 3599999999):
            at = START+timedelta(microseconds=offset)
            rows.append(sample(0, event_at=at.isoformat(), available_at=at.isoformat()))
        out = self.value(rows)
        self.assertEqual(out['covered_seconds'], 3600)
        self.assertEqual(out['missing_seconds'], 0)
        self.assertAlmostEqual(out['value'], 60)

    def test_minimum_support_counts_contributing_originals(self):
        out = self.value([sample(-50), sample(0), sample(60)],
                         registry=[spec(minimum_samples=2)])
        self.assertIsNone(out['value'])
        self.assertEqual(out['sample_count'], 1)

    def test_registry_bounds_versions_and_knowledge_are_explicit(self):
        for change in ({'window_seconds':0}, {'minimum_samples':True},
                       {'maximum_gap_seconds':0}, {'transform_id':'sample_mean/v2'}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.value([], registry=[spec(**change)])
        with self.assertRaises(ValueError):
            self.value([], registry=[spec(), spec(feature_id='other', version='v2')])
        with self.assertRaises(ValueError):
            self.value([], known_at=(START+timedelta(hours=2)).isoformat())

    def test_online_offline_order_and_exact_serving_vector_agree(self):
        rows = [sample(0), sample(45, 80)]
        vector = self.build(rows)
        self.assertEqual(vector, self.build(list(reversed(rows))))
        episode = dict(episode_id='charge-day', target_end=ORIGIN,
            label_available_at=ORIGIN, label_kind='measurement', target=65,
            snapshot={'snapshot_id':'b'*64}, history_reader=lambda **kw:rows,
            serving_features=vector)
        args = dict(feature_specs=[spec()], episode_index=lambda at:episode,
            origins=[ORIGIN], cutoff=ORIGIN, policy={'classification':'as_served'})
        self.assertEqual(len(build_training_dataset(**args)['rows']), 1)
        episode['serving_features'] = deepcopy(vector)
        episode['serving_features']['values']['hall_mean']['value'] = 60
        episode['serving_features']['feature_set_id'] = identity(
            {k:v for k,v in episode['serving_features'].items() if k!='feature_set_id'})
        self.assertEqual(build_training_dataset(**args)['excluded'][0]['reason'],
                         'serving_reconstruction_disagreement')
