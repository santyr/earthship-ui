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
        self.assertTrue(self.compare()['declared_criteria_met'])
        for classification in ('retrospective_physical_analysis', 'unknown', None):
            result=self.compare(data=self.fixture(classification))
            self.assertFalse(result['promotion_allowed'])
            self.assertFalse(result['declared_criteria_met'])
            self.assertEqual(result['reason'],'dataset_not_predictive')
            self.assertEqual(result['candidate_mae'],0)
    def test_policy_target_must_match_dataset_target(self):
        policy=self.policy();policy['target']='indoor_temperature'
        self.assertFalse(self.compare(policy=policy)['declared_criteria_met'])
        data=self.fixture();del data['target']
        self.assertFalse(self.compare(data=data)['declared_criteria_met'])
    def test_invalid_fixed_thresholds_cannot_qualify(self):
        for key,value in [('minimum_episodes',True),('minimum_episodes',0),
                          ('minimum_improvement',None),('minimum_improvement',-1),
                          ('tail_non_regression',float('inf')),('coverage_floor',-1),
                          ('coverage_floor',float('nan')),('policy_id','')]:
            with self.subTest(key=key,value=value):
                policy=self.policy();policy[key]=value
                self.assertFalse(self.compare(policy=policy)['declared_criteria_met'])
    def test_prediction_skill_not_action_authority(self):
        result=self.compare()
        self.assertTrue(result['declared_criteria_met'])
        self.assertEqual(result['decision'],'retain_baseline')
        self.assertFalse(result['promotion_allowed'])
        self.assertFalse(result['action_effect_qualified'])
        self.assertFalse(result['automatic_actuation'])
    def test_policy_thresholds_are_part_of_comparison_identity(self):
        first=self.policy();second={**first,'minimum_improvement':2}
        a=self.compare(policy=first);b=self.compare(policy=second)
        self.assertTrue(a['declared_criteria_met'] and b['declared_criteria_met'])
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


class EpisodeComparison(unittest.TestCase):
    @staticmethod
    def row(episode, origin, end=None, available=None):
        def day(n): return f'2026-11-{n:02d}T00:00:00Z'
        return dict(episode_id=episode, origin=day(origin),
                    target_end=day(end or origin), label_available_at=day(available or end or origin))

    def test_episode_split_disjoint(self):
        rows = [self.row('training', 1), self.row('shared', 3), self.row('shared', 4),
                self.row('other', 3), self.row('later', 7)]
        policy = dict(train_episode_count=1, test_episode_count=1, embargo_seconds=0)
        folds = chronological_folds(rows, **policy)
        self.assertEqual(folds, chronological_folds(reversed(rows), **policy))
        self.assertEqual(sorted(f['test'][0] for f in folds), ['later', 'other', 'shared'])
        for fold in folds:
            self.assertTrue(set(fold['train']).isdisjoint(fold['test']))

    def test_overlapping_targets_purged(self):
        rows = [self.row('eligible', 1, end=2, available=5),
                self.row('overlap', 2, end=5), self.row('late-label', 3, available=6),
                self.row('eligible', 2), self.row('test', 6)]
        folds = chronological_folds(rows, train_episode_count=1, test_episode_count=1,
                                    embargo_seconds=86400)
        self.assertEqual(folds[-1]['test'], ['test'])
        self.assertEqual(folds[-1]['train'], ['eligible'])

    def test_matched_coverage_comparison(self):
        rows = [dict(row_id=key, episode_id='one-day', target=10) for key in 'abcd']
        report = score_candidate(baseline={'a': 13, 'b': 15, 'c': 9000},
                                 candidate={'a': 10, 'b': 8, 'd': 9000},
                                 dataset_manifest=dict(rows=rows, dataset_id='d'*64,
                                                       classification='as_served'),
                                 evaluation_policy={})
        self.assertEqual(report['excluded'], ['c', 'd'])
        self.assertEqual(report['matched_count'], 2)
        self.assertEqual(report['independent_episode_count'], 1)
        self.assertEqual((report['coverage'], report['baseline_mae'], report['candidate_mae']),
                         (0.5, 4, 1))

    def test_unset_promotion_policy_blocks_selection(self):
        fixture = PromotionEvidence()
        for field in fixture.policy():
            policy = fixture.policy()
            del policy[field]
            with self.subTest(field=field):
                result = fixture.compare(policy=policy)
                self.assertEqual(result['decision'], 'retain_baseline')
                self.assertEqual(result['reason'], 'explicit_policy_not_fixed')


def test_caller_cannot_grant_promotion_or_certify_policy_custody():
    f = PromotionEvidence()
    policy = dict(f.policy(), policy_freeze_custody_verified=True,
                  promotion_allowed=True, reviewers=['declared-reviewer'])
    for bias in (False, True):
        report = score_candidate(baseline={'a': 60}, candidate={'a': 50},
                                 dataset_manifest=f.fixture(), evaluation_policy=policy, include_bias=bias)
        assert report['declared_criteria_met']
        assert report['criteria_failures'] == []
        assert not report['policy_freeze_custody_verified']
        assert not report['promotion_allowed']
        assert not report['selected_model_changed']
        assert report['decision'] == 'retain_baseline'
        assert report['reason'] == 'policy_freeze_unverified'
        assert ('candidate_bias' in report) == bias


def test_insufficient_evidence_is_distinct_from_a_failed_comparison():
    f = PromotionEvidence()
    data = f.fixture()
    data['rows'].append(dict(row_id='missing', episode_id='day2', target=50))
    report = f.compare(data=data, policy=dict(f.policy(), minimum_episodes=2))
    assert not report['declared_criteria_met']
    assert report['criteria_failures'] == ['insufficient_episodes', 'insufficient_coverage']
    assert report['reason'] == 'insufficient_episodes'
    assert report['decision'] == 'retain_baseline'
    assert report['independent_episode_count'] == 1
    assert report['coverage'] == 0.5
    empty = f.compare(data=dict(data, rows=[]))
    assert empty['reason'] == 'no_matched_targets'
    assert not empty['declared_criteria_met']
    report = f.compare(policy=dict(f.policy(), minimum_improvement=11, resource_limit_passed=False))
    assert report['criteria_failures'] == ['insufficient_improvement', 'resource_limit_not_met']
    assert not report['promotion_allowed']


def test_mean_improvement_cannot_offset_a_worse_overprediction_tail():
    f = PromotionEvidence()
    rows = [dict(row_id=k, episode_id=k, target=50) for k in 'abc']
    report = score_candidate(baseline=dict.fromkeys('abc', 54), candidate=dict(a=55, b=50, c=50),
                             dataset_manifest=dict(f.fixture(), rows=rows), evaluation_policy=f.policy())
    assert report['candidate_mae'] < report['baseline_mae']
    assert report['criteria_failures'] == ['tail_regression']
    assert not report['declared_criteria_met']
    assert not report['promotion_allowed']
