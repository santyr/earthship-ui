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

class PromotionEvidence(unittest.TestCase):
    def fixture(self, classification='as_served'):
        return dict(dataset_id='d'*64, classification=classification, target='battery_soc_pct',
                    rows=[dict(row_id='a', episode_id='day1', target=50)])
    def policy(self):
        return dict(target='battery_soc_pct', minimum_episodes=1, minimum_improvement=1,
                    tail_non_regression=0, coverage_floor=1, resource_limit_passed=True,
                    fixed_before_evaluation=True, policy_id='pinned-review-policy')
    def compare(self, data=None, policy=None):
        return score_candidate(baseline={'a':60},candidate={'a':50},
            dataset_manifest=self.fixture() if data is None else data,
            evaluation_policy=self.policy() if policy is None else policy)
    def test_as_served_and_retrospective_separate(self):
        self.assertTrue(self.compare()['promotion_allowed'])
        for classification in ('retrospective_physical_analysis', 'unknown', None):
            result=self.compare(data=self.fixture(classification))
            self.assertFalse(result['promotion_allowed'])
            self.assertEqual(result['reason'],'dataset_not_predictive')
            self.assertEqual(result['candidate_mae'],0)
    def test_policy_target_must_match_dataset_target(self):
        policy=self.policy();policy['target']='indoor_temperature'
        self.assertFalse(self.compare(policy=policy)['promotion_allowed'])
        data=self.fixture();del data['target']
        self.assertFalse(self.compare(data=data)['promotion_allowed'])
    def test_invalid_fixed_thresholds_cannot_qualify(self):
        for key,value in [('minimum_episodes',True),('minimum_episodes',0),
                          ('minimum_improvement',None),('minimum_improvement',-1),
                          ('tail_non_regression',float('inf')),('coverage_floor',-1),
                          ('coverage_floor',float('nan')),('policy_id','')]:
            with self.subTest(key=key,value=value):
                policy=self.policy();policy[key]=value
                self.assertFalse(self.compare(policy=policy)['promotion_allowed'])
    def test_prediction_skill_not_action_authority(self):
        result=self.compare()
        self.assertEqual(result['decision'],'eligible_for_review')
        self.assertFalse(result['action_effect_qualified'])
        self.assertFalse(result['automatic_actuation'])
    def test_policy_thresholds_are_part_of_comparison_identity(self):
        first=self.policy();second={**first,'minimum_improvement':2}
        a=self.compare(policy=first);b=self.compare(policy=second)
        self.assertTrue(a['promotion_allowed'] and b['promotion_allowed'])
        self.assertNotEqual(a['comparison_id'],b['comparison_id'])
        self.assertNotEqual(a['evaluation_policy_id'],b['evaluation_policy_id'])
    def test_policy_document_is_detached_with_explicit_custody_limit(self):
        from household.codec import identity
        policy=self.policy();policy['reviewers']=['fixture-reviewer']
        result=self.compare(policy=policy)
        self.assertEqual(result['evaluation_policy_id'],identity(policy))
        self.assertEqual(result['evaluation_policy'],policy)
        policy['reviewers'].append('later-reviewer')
        self.assertEqual(result['evaluation_policy']['reviewers'],['fixture-reviewer'])
        self.assertFalse(result['policy_freeze_custody_verified'])
    def test_directional_tail_policy_is_retained_in_full(self):
        policy=self.policy();policy['thermal_tail_non_regression_f']={'underprediction':0,'overprediction':1}
        result=self.compare(policy=policy)
        self.assertEqual(result['evaluation_policy']['thermal_tail_non_regression_f'],policy['thermal_tail_non_regression_f'])
    def test_unretainable_policy_cannot_be_eligible(self):
        for extra in (float('nan'),object(),'x'*16385):
            with self.subTest(extra_type=type(extra).__name__):
                policy=self.policy();policy['extra']=extra
                result=self.compare(policy=policy)
                self.assertFalse(result['promotion_allowed'])
                self.assertIsNone(result['evaluation_policy'])
                self.assertIsNone(result['evaluation_policy_id'])
