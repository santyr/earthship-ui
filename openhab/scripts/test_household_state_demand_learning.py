import copy
from datetime import datetime,timedelta,timezone
from types import SimpleNamespace
from unittest.mock import patch
from zoneinfo import ZoneInfo
import unittest
from household.codec import identity,canonical
from household.demand_learning import retained_demand_dataset,evaluate_demand_anomaly


class DemandLearning(unittest.TestCase):
    def fixture(self):
        origin='2026-10-26T12:00:00+00:00';target='2026-10-26T13:00:00+00:00'
        cohort={'physical_bank_epoch':'four_modules'}
        metadata=dict(issued_at=origin,cohort_id=identity(cohort),cohort=cohort,load_model_sha256='m'*64,
            by_horizon={'1':dict(current_load_w=400,load_mean_ac_w=300)})
        output={'by_horizon':{'1':dict(target_at=target,window_start=origin,
            load=dict(status='scored',actual_known_ac_kwh=.25,coverage=1,covered_seconds=3600,
                      predictions_kwh={'learned_ac':.3,'current_ac':.4}))}}
        score=dict(receipt_sha256='c'*64,inputs=dict(origin=metadata,forecast_document_sha256='e'*64,hour_sources={
            '1':dict(source_sha256='d'*64,rows=[(target,'original_ac_receipt')])}),output=output)
        sample=dict(origin=metadata,output=output,verified_at='2026-10-26T14:00:00Z',
            assessed_at='2026-10-26T13:10:00Z',hour_source_pins={'1':'d'*64},
            forecast_document_sha256='e'*64,sample_sha256='f'*64,
            score_receipt_sha256=score['receipt_sha256'],score_document_sha256=identity(score))
        ref=dict(issued_at=origin,cohort_id=metadata['cohort_id'],sample_sha256='g'*64,
                 score_file_sha256='h'*64)
        index=dict(schema='earthship-calibrated-outcome-index/v1',origins={'one':ref})
        return score,sample,index

    def build(self,score,sample,index,cutoff='2026-10-27T00:00:00Z'):
        raw=canonical(index)
        with patch('household.demand_learning._private_file',return_value=(raw,)), \
             patch('household.demand_learning._read_sample',return_value=sample), \
             patch('household.demand_learning._read_score',return_value=score), \
             patch('earthship_energy.ac_evidence.parse_ac_evidence',return_value=SimpleNamespace(stream_epoch='ac-v1')):
            return retained_demand_dataset('/private',cutoff=cutoff)

    def test_boolean_is_not_a_one_hour_horizon(self):
        with self.assertRaisesRegex(ValueError, 'original demand horizon'):
            retained_demand_dataset('/unused', cutoff='2026-10-27T00:00:00Z', horizon_hours=True)

    def test_original_selected_baseline_and_observed_intervals_preserved(self):
        data=self.build(*self.fixture());row=data['rows'][0]
        self.assertEqual(row['baseline'],.3);self.assertEqual(row['target'],.25)
        self.assertEqual(row['feature_current_ac_anomaly_w'],100)
        self.assertEqual(row['covered_seconds'],3600)
        self.assertEqual(row['regime'],'behavior_mode_unobserved')
        self.assertEqual(data['classification'],'as_known_reconstruction')
        self.assertEqual(row['ac_epoch'],'ac-v1')

    def test_late_labels_excluded_and_complete_score_must_match(self):
        score,sample,index=self.fixture()
        data=self.build(score,sample,index,cutoff='2026-10-26T13:30:00Z')
        self.assertEqual(data['rows'],[])
        self.assertEqual(data['excluded'][0]['reason'],'label_not_mature')
        score['output']['by_horizon']['1']['load']['actual_known_ac_kwh']=.7
        with self.assertRaises(ValueError):self.build(score,sample,index)

    def seal(self, dataset):
        dataset['dataset_id'] = identity({k:v for k,v in dataset.items() if k != 'dataset_id'})
        return dataset

    def test_experiment_requires_the_original_dataset_identity(self):
        dataset = self.build(*self.fixture())
        dataset['rows'][0]['target'] += 1
        with self.assertRaisesRegex(ValueError, 'original demand dataset'):
            evaluate_demand_anomaly(dataset)

    def test_experiment_requires_mature_original_target_clocks(self):
        for changes in [
            {'label_available_at':'2026-10-28T00:00:00Z'},
            {'target_end':'2026-10-26T15:00:00Z'},
            {'target_start':'2026-10-26T11:00:00Z'},
            {'label_available_at':'2026-10-26T12:59:59Z'},
            {'episode_id':'2026-10-25'},
            {'label_available_at':'2026-10-26T13:04:59Z'},
        ]:
            with self.subTest(changes=changes):
                dataset = self.build(*self.fixture())
                dataset['rows'][0].update(changes)
                with self.assertRaisesRegex(ValueError, 'original demand target'):
                    evaluate_demand_anomaly(self.seal(dataset))

    def test_duplicate_original_target_cannot_enter_the_experiment_twice(self):
        dataset = self.build(*self.fixture())
        dataset['rows'].append({**dataset['rows'][0], 'row_id':'new-label-for-same-hour'})
        with self.assertRaisesRegex(ValueError, 'unique mature original demand target'):
            evaluate_demand_anomaly(self.seal(dataset))

    def dataset(self):
        rows=[]
        for day in range(8):
            origin=datetime(2026,10,1,tzinfo=timezone.utc)+timedelta(days=day)
            rows.append(dict(row_id=str(day),episode_id=origin.astimezone(ZoneInfo('America/Denver')).date().isoformat(),
                origin=origin.isoformat(),target_start=origin.isoformat(),
                target_end=(origin+timedelta(hours=1)).isoformat(),
                label_available_at=(origin+timedelta(hours=2)).isoformat(),
                target=.3+day*.01,baseline=.3,feature_current_ac_anomaly_w=day*10,
                cohort_id='physical-ac-v1',regime='behavior_mode_unobserved'))
        return self.seal(dict(schema='earthship-household-demand-dataset/v1', rows=rows,
            cutoff='2026-11-03T00:00:00Z',horizon_hours=1,classification='as_known_reconstruction',
            target='qualified_ac_energy_over_covered_hour_intervals_kwh'))

    def test_training_transform_not_fit_on_test(self):
        dataset=self.dataset()
        a=evaluate_demand_anomaly(dataset)
        altered=copy.deepcopy(dataset)
        held_out = a['cohorts'][0]['folds'][0]['test']
        for row in altered['rows']:
            if row['episode_id'] in held_out:
                row.update(target=100, feature_current_ac_anomaly_w=-100000)
        b=evaluate_demand_anomaly(self.seal(altered))
        # First held-out day is 3 due to one-day embargo. Changing that label
        # changes scoring, never this fold's fitted transformation.
        self.assertEqual(a['cohorts'][0]['folds'][0],b['cohorts'][0]['folds'][0])
        self.assertFalse(a['promotion_allowed']);self.assertFalse(a['selected_model_changed'])
        self.assertFalse(a['action_effect_qualified'])
        self.assertGreater(a['cohorts'][0]['comparison']['matched_count'],0)

    def test_source_epoch_cohorts_never_mix(self):
        dataset=self.dataset();dataset['rows'][-1]['cohort_id']='new-meter'
        report=evaluate_demand_anomaly(self.seal(dataset))
        self.assertEqual(len(report['cohorts']),2)
        for cohort in report['cohorts']:
            self.assertFalse(cohort['comparison']['promotion_allowed'])

    def test_target_clock_breakdown_uses_target_not_issue_and_keeps_missing_features(self):
        dataset=self.dataset()
        dataset['horizon_hours']=12
        for i,row in enumerate(dataset['rows']):
            issued = datetime(2026,10,1+i,11,tzinfo=timezone.utc)-timedelta(hours=12)
            row['origin']=issued.isoformat()
            row['episode_id']=issued.astimezone(ZoneInfo('America/Denver')).date().isoformat()
            row['label_available_at']=(issued+timedelta(hours=13)).isoformat()
            row['target_start']=(datetime(2026,10,1+i,10,tzinfo=timezone.utc)).isoformat()
            row['target_end']=(datetime(2026,10,1+i,11,tzinfo=timezone.utc)).isoformat()
        dataset['rows'][-1]['feature_current_ac_anomaly_w']=None
        original=evaluate_demand_anomaly(self.seal(dataset))
        result=evaluate_demand_anomaly(dataset,by_target_hour=True)
        self.assertEqual(original['schema'],'earthship-household-demand-experiment/v1')
        cohort=result['cohorts'][0]
        self.assertEqual(cohort['folds'],original['cohorts'][0]['folds'])
        self.assertEqual(cohort['comparison'],original['cohorts'][0]['comparison'])
        bucket=cohort['target_hours'][4]
        self.assertEqual(len(cohort['target_hours']),24)
        self.assertEqual(bucket['hour'],4)
        self.assertEqual(bucket['matched_count'],cohort['comparison']['matched_count'])
        self.assertEqual(bucket['candidate_mae_kwh'],cohort['comparison']['candidate_mae'])
        self.assertEqual(bucket['eligible_count'],bucket['matched_count']+1)
        self.assertIsNone(cohort['target_hours'][0]['candidate_mae_kwh'])
        self.assertFalse(result['promotion_allowed'])

    def test_repeated_denver_hour_keeps_both_distinct_held_out_targets(self):
        dataset=self.dataset()
        for row in dataset['rows']:
            row['target_start']=row['origin']
        first=dataset['rows'][-1]
        first.update(episode_id='2026-11-01',origin='2026-11-01T07:00:00Z',
                     target_start='2026-11-01T07:00:00Z',target_end='2026-11-01T08:00:00Z',
                     label_available_at='2026-11-01T09:00:00Z')
        dataset['rows'].append({**first,'row_id':'second-fold','origin':'2026-11-01T08:00:00Z',
                                'target_start':'2026-11-01T08:00:00Z','target_end':'2026-11-01T09:00:00Z',
                                'label_available_at':'2026-11-01T09:05:00Z'})
        report=evaluate_demand_anomaly(self.seal(dataset),by_target_hour=True)
        hour=report['cohorts'][0]['target_hours'][1]
        self.assertEqual((hour['eligible_count'],hour['matched_count'],hour['independent_episode_count']),(2,2,1))


    def test_regime_report_keeps_empty_slices_and_uses_training_only_high_demand_threshold(self):
        dataset = self.dataset()
        dataset['rows'][-1]['feature_current_ac_anomaly_w'] = None
        dataset = self.seal(dataset)
        report = evaluate_demand_anomaly(dataset, regime_metrics=True)
        cohort = report['cohorts'][0]
        slices = cohort['regime_metrics']
        total = slices['all']
        self.assertEqual(report['schema'], 'earthship-household-demand-experiment/v3')
        self.assertEqual(total['matched_count'], cohort['comparison']['matched_count'])
        self.assertEqual(total['eligible_count'], total['matched_count']+1)
        self.assertEqual(sum(x['eligible_count'] for x in slices['weekday'].values()),total['eligible_count'])
        self.assertEqual(slices['season']['winter']['matched_count'], 0)
        self.assertIsNone(slices['season']['winter']['baseline_bias'])
        self.assertLess(total['baseline_bias'], 0)
        self.assertEqual(slices['high_demand']['eligible_count'], total['eligible_count'])
        self.assertEqual(slices['behavior']['unknown'], total)
        self.assertEqual(slices['behavior']['extra_conservation']['eligible_count'], 0)
        first = cohort['folds'][0]
        altered = copy.deepcopy(dataset)
        for row in altered['rows']:
            if row['episode_id'] in first['test']:
                row['target'] = 40
        rerun = evaluate_demand_anomaly(self.seal(altered), regime_metrics=True)
        self.assertEqual(first['high_demand_threshold_kwh'], rerun['cohorts'][0]['folds'][0]['high_demand_threshold_kwh'])
        self.assertFalse(report['promotion_allowed'])
