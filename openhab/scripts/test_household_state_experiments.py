import unittest,copy
from household.learning_experiments import evaluate_source_age_candidate
class Experiments(unittest.TestCase):
    def data(self):
        rows=[]
        for i in range(9):
            day=f'2026-10-{i+1:02d}'
            rows.append(dict(row_id=str(i),episode_id=day,origin=day+'T00:00:00Z',target_end=day+'T01:00:00Z',label_available_at=day+'T01:05:00Z',bank_epoch='bank1',target=60+i,baseline=60,features={'values':{'age':{'value':i}}},regime='synthetic'))
        return dict(dataset_id='a'*64,classification='as_known_reconstruction',rows=rows)
    def test_fit_preprocessing_never_uses_held_out_age_or_label(self):
        data=self.data();a=evaluate_source_age_candidate(data);changed=copy.deepcopy(data)
        changed['rows'][3]['features']['values']['age']['value']=100000
        changed['rows'][3]['target']=0
        b=evaluate_source_age_candidate(changed)
        self.assertEqual(a['cohorts'][0]['folds'][0],b['cohorts'][0]['folds'][0])
        self.assertFalse(a['promotion_allowed']);self.assertFalse(a['selected_model_changed'])
    def test_bank_epochs_not_merged_to_manufacture_support(self):
        data=self.data()
        for row in data['rows']:row['bank_epoch']=row['episode_id']
        result=evaluate_source_age_candidate(data)
        self.assertTrue(all(not c['folds'] for c in result['cohorts']))
