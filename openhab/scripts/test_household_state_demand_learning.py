import copy
from datetime import datetime,timedelta,timezone
from types import SimpleNamespace
from unittest.mock import patch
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

    def dataset(self):
        rows=[]
        for day in range(8):
            origin=datetime(2026,10,1,tzinfo=timezone.utc)+timedelta(days=day)
            rows.append(dict(row_id=str(day),episode_id=str(day),origin=origin.isoformat(),
                target_end=(origin+timedelta(hours=1)).isoformat(),
                label_available_at=(origin+timedelta(hours=2)).isoformat(),
                target=.3+day*.01,baseline=.3,feature_current_ac_anomaly_w=day*10,
                cohort_id='physical-ac-v1',regime='behavior_mode_unobserved'))
        return dict(rows=rows,dataset_id='d'*64,classification='as_known_reconstruction')

    def test_training_preprocessing_does_not_fit_test_labels(self):
        dataset=self.dataset()
        a=evaluate_demand_anomaly(dataset)
        altered=copy.deepcopy(dataset);altered['rows'][3]['target']=100
        b=evaluate_demand_anomaly(altered)
        # First held-out day is 3 due to one-day embargo. Changing that label
        # changes scoring, never this fold's fitted transformation.
        self.assertEqual(a['cohorts'][0]['folds'][0],b['cohorts'][0]['folds'][0])
        self.assertFalse(a['promotion_allowed']);self.assertFalse(a['selected_model_changed'])
        self.assertFalse(a['action_effect_qualified'])
        self.assertGreater(a['cohorts'][0]['comparison']['matched_count'],0)

    def test_source_epoch_cohorts_never_mix(self):
        dataset=self.dataset();dataset['rows'][-1]['cohort_id']='new-meter'
        report=evaluate_demand_anomaly(dataset)
        self.assertEqual(len(report['cohorts']),2)
        for cohort in report['cohorts']:
            self.assertFalse(cohort['comparison']['promotion_allowed'])
