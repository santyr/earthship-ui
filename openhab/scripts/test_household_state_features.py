import tempfile
import unittest
from household.features import build_features, build_training_dataset
from household.state_history import HistoryStore
from test_household_state_history import fact

ORIGIN = '2026-10-31T11:00:00Z'
KEY = 'thermal/hall/temperature/sensor_location'


def spec(**changes):
    return dict(feature_id='hall_mean', version='v2', key=KEY, unit='degF',
                window_seconds=3600, transform_id='sample_mean/v2',
                permitted_use='predictive', epoch_policy='single',
                minimum_samples=2, maximum_gap_seconds=1800, **changes)


def sample(minute, value=70, **changes):
    row = dict(fact_id=str(minute).zfill(64), key=KEY,
               event_at=f'2026-10-31T10:{minute:02d}:00Z',
               available_at=f'2026-10-31T10:{minute:02d}:00Z',
               valid_until=f'2026-10-31T10:{minute+1:02d}:00Z',
               value=value, unit='degF', epoch='sensor-v1', kind='measurement')
    return {**row, **changes}


class WindowFeatures(unittest.TestCase):
    def build(self, rows, registry=None):
        self.query = None
        def reader(**kwargs):
            self.query = kwargs
            return rows
        return build_features(snapshot={'snapshot_id':'b'*64}, history_reader=reader,
                              feature_specs=registry or [spec()], origin=ORIGIN, known_at=ORIGIN)

    def test_historical_samples_survive_current_expiry(self):
        result = self.build([sample(0, 60), sample(30, 80)])
        self.assertEqual(result['values']['hall_mean']['value'], 70)
        self.assertEqual(self.query['policy']['event_from'], '2026-10-31T10:00:00+00:00')

    def test_online_offline_features_equal(self):
        rows = [sample(0, 60), sample(30, 80)]
        self.assertEqual(self.build(rows), self.build(list(reversed(rows))))

    def test_late_report_unavailable_and_missing_unit_not_inferred(self):
        for change in ({'available_at':'2026-10-31T12:00:00Z'}, {'unit':None}):
            result = self.build([sample(0), sample(30, **change)])
            self.assertIsNone(result['values']['hall_mean']['value'])

    def test_missing_sample_and_mixed_epochs_not_averaged_away(self):
        for change in ({'value':None, 'reason':'unavailable'}, {'epoch':'replacement'},
                       {'kind':'prediction'}, {'epoch':None}):
            result = self.build([sample(0), sample(30, **change)])
            self.assertIsNone(result['values']['hall_mean']['value'])
            self.assertEqual(result['values']['hall_mean']['sample_count'], 2)

    def test_gap_and_expired_latest_withdraw(self):
        for rows, transform in (([sample(0), sample(10)], 'sample_mean/v2'),
                                ([sample(0), sample(30)], 'latest/v2')):
            registry = [{**spec(), 'transform_id':transform}]
            self.assertIsNone(self.build(rows, registry)['values']['hall_mean']['value'])

    def test_future_knowledge_and_mixed_versions_refused(self):
        with self.assertRaises(ValueError):
            build_features(snapshot={'snapshot_id':'b'*64}, history_reader=lambda **kw:[],
                           feature_specs=[spec()], origin=ORIGIN, known_at='2026-10-31T12:00:00Z')
        with self.assertRaises(ValueError):
            self.build([], [spec(), {**spec(), 'version':'v1'}])

    def test_window_is_applied_before_archive_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            store = HistoryStore(directory)
            for hour in (8, 9, 10):
                store.append_fact(fact(at=f'2026-10-31T{hour:02d}:00:00Z'))
            kwargs = dict(keys=['shades/front/position/feedback'], as_of=ORIGIN, known_at=ORIGIN)
            with self.assertRaisesRegex(ValueError, 'exceeds'):
                store.read_as_known(**kwargs, policy={'limit':1})
            rows = store.read_as_known(**kwargs, policy={'limit':1, 'event_from':'2026-10-31T10:00:00Z'})
            self.assertEqual(len(rows), 1)
            with self.assertRaises(ValueError):
                store.read_as_known(**kwargs, policy={'event_from':'2026-11-01T00:00:00Z'})


class ServingEvidence(unittest.TestCase):
    def test_as_served_requires_original_vector_and_exact_reconstruction(self):
        rows = [sample(0, 60), sample(30, 80)]
        snapshot = {'snapshot_id':'b'*64}
        reader = lambda **kw: rows
        vector = build_features(snapshot=snapshot, history_reader=reader,
                                feature_specs=[spec()], origin=ORIGIN, known_at=ORIGIN)
        episode = dict(episode_id='day1', snapshot=snapshot, history_reader=reader,
                       target_end=ORIGIN, label_available_at=ORIGIN,
                       label_kind='measurement', target=70)
        def dataset(classification='as_served'):
            return build_training_dataset(feature_specs=[spec()], episode_index=lambda origin:episode,
                origins=[ORIGIN], cutoff=ORIGIN, policy={'classification':classification})
        self.assertEqual(dataset()['excluded'][0]['reason'], 'serving_vector_missing')
        self.assertEqual(len(dataset('as_known_reconstruction')['rows']), 1)
        episode['serving_features'] = vector
        self.assertEqual(len(dataset()['rows']), 1)
        rows[0] = sample(0, 65)
        disagreement = dataset()
        self.assertEqual(disagreement['excluded'][0]['reason'], 'serving_reconstruction_disagreement')
        self.assertEqual(disagreement['rows'], [])
        episode['serving_features'] = {**vector, 'feature_set_id':'c'*64}
        self.assertEqual(dataset()['excluded'][0]['reason'], 'serving_vector_identity_invalid')

class LabelChronology(unittest.TestCase):
    def dataset(self, **changes):
        episode=dict(episode_id='day1',snapshot={'snapshot_id':'b'*64},
            history_reader=lambda **kw:[],target_end=ORIGIN,label_available_at=ORIGIN,
            label_kind='measurement',target=70)
        episode.update(changes)
        return build_training_dataset(feature_specs=[spec()],episode_index=lambda origin:episode,
            origins=[ORIGIN],cutoff='2026-11-01T00:00:00Z',policy={'classification':'as_known_reconstruction'})
    def test_target_before_prediction_origin_excluded(self):
        result=self.dataset(target_end='2026-10-31T10:00:00Z')
        self.assertEqual(result['rows'],[])
        self.assertEqual(result['excluded'][0]['reason'],'target_precedes_origin')
    def test_label_available_before_target_excluded(self):
        result=self.dataset(target_end='2026-10-31T12:00:00Z',label_available_at=ORIGIN)
        self.assertEqual(result['rows'],[])
        self.assertEqual(result['excluded'][0]['reason'],'label_precedes_target')
    def test_observed_nowcast_and_mature_future_target_remain_supported(self):
        self.assertEqual(len(self.dataset()['rows']),1)
        self.assertEqual(len(self.dataset(target_end='2026-10-31T12:00:00Z',
            label_available_at='2026-10-31T12:01:00Z')['rows']),1)


class LegacyFeatureVisibility(unittest.TestCase):
    def read(self, rows, *, known=ORIGIN):
        registry = dict(feature_id='hall', version='v1', key=KEY, unit='degF',
                        window_seconds=3600, transform_id='latest/v1',
                        permitted_use='predictive', epoch_policy='single')
        return build_features(snapshot={'snapshot_id': 'b'*64}, history_reader=lambda **kw: rows,
                              feature_specs=[registry], origin=ORIGIN, known_at=known)

    def test_legacy_future_knowledge_rejected(self):
        with self.assertRaisesRegex(ValueError, 'knowledge after origin'):
            self.read([], known='2026-10-31T11:00:01Z')

    def test_expired_correction_never_revives_longer_lived_original(self):
        first = sample(30, valid_until='2026-10-31T12:00:00Z')
        update = dict(first, fact_id='d'*64, value=65, supersedes_id=first['fact_id'],
                      available_at='2026-10-31T10:45:00Z', valid_until='2026-10-31T10:55:00Z')
        rows = [update, first]
        earlier = self.read(rows, known='2026-10-31T10:44:59Z')
        self.assertEqual(earlier['source_ids'], [first['fact_id']])
        self.assertEqual(self.read(rows)['source_ids'], [])
        self.assertIsNone(self.read(rows)['values']['hall']['value'])
        final = dict(update, fact_id='e'*64, supersedes_id=update['fact_id'], value=66,
                     available_at=ORIGIN, valid_until=first['valid_until'])
        self.assertEqual(self.read([first, final, update])['source_ids'], [final['fact_id']])

    def test_legacy_measurement_cannot_arrive_before_observation(self):
        row = sample(30, available_at='2026-10-31T10:29:59Z', valid_until='2026-10-31T12:00:00Z')
        self.assertIsNone(self.read([row])['values']['hall']['value'])
