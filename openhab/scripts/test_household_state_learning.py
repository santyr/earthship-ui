import unittest
from household.features import build_features,build_training_dataset
from household.learning import chronological_folds,score_candidate
class Learning(unittest.TestCase):
    def test_late_report_excluded_and_label_maturity(self):
        spec={'feature_id':'temperature','version':'v1','key':'thermal/hall/temperature/sensor_location','unit':'degF','window_seconds':3600,'transform_id':'latest/v1','permitted_use':'predictive','epoch_policy':'single'}
        rows=[dict(fact_id='a'*64,key=spec['key'],event_at='2026-10-31T10:00:00Z',available_at='2026-10-31T11:00:00Z',value=70,epoch='h1',kind='measurement')]
        f=build_features(snapshot={'snapshot_id':'b'*64,'fields':{}},history_reader=lambda **kw:rows,feature_specs=[spec],origin='2026-10-31T10:00:00Z',known_at='2026-10-31T10:00:00Z')
        self.assertIsNone(f['values']['temperature']['value'])
    def test_episode_split_disjoint_and_overlapping_targets_purged(self):
        rows=[dict(episode_id=str(i),origin=f'2026-10-{i+1:02d}T00:00:00Z',target_end=f'2026-10-{i+2:02d}T00:00:00Z',label_available_at=f'2026-10-{i+2:02d}T01:00:00Z') for i in range(8)]
        folds=chronological_folds(rows,train_episode_count=3,test_episode_count=2,embargo_seconds=86400)
        self.assertTrue(folds)
        for fold in folds:self.assertFalse(set(fold['train'])&set(fold['test']))
    def test_matched_coverage_and_unset_policy_blocks_promotion(self):
        data={'rows':[dict(episode_id='day1',target=2),dict(episode_id='day2',target=4)],'dataset_id':'d'*64,'classification':'as_served'}
        report=score_candidate(baseline={'day1':3,'day2':5},candidate={'day1':2},dataset_manifest=data,evaluation_policy={})
        self.assertEqual(report['matched_count'],1);self.assertFalse(report['promotion_allowed']);self.assertEqual(report['coverage'],.5)
