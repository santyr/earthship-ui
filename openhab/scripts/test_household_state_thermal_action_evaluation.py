import pytest
from household.codec import identity
from household.thermal_action_evaluation import evaluate_thermal_candidate


def sealed(body,key):return {**body,key:identity(body)}
def fixture():
    rows=[dict(row_id=str(i),episode_id=str(i),origin=f'2026-10-{20+i:02d}T00:00:00Z',
        target=70,baseline=74,forecast_cohort_id='a'*64,features=dict(cohort_id='b'*64)) for i in range(3)]
    dataset=sealed(dict(schema='earthship-thermal-action-dataset/v1',classification='as_known_reconstruction',target='air',rows=rows),'dataset_id')
    predictions=[sealed(dict(row_id=r['row_id'],value=71,training_labels_available_through='2026-10-19T00:00:00Z',
        artifact_sha256='c'*64,forecast_cohort_id='a'*64,feature_cohort_id='b'*64),'prediction_id') for r in rows]
    policy=dict(target='air',minimum_episodes=3,minimum_improvement=1,tail_non_regression=0,
        coverage_floor=1,resource_limit_passed=True,fixed_before_evaluation=True,policy_id='test',
        thermal_tail_non_regression_f=dict(overprediction=0,underprediction=0))
    return dataset,predictions,policy


def run(dataset,predictions,policy):return evaluate_thermal_candidate(dataset=dataset,predictions=predictions,evaluation_policy=policy)
def change(prediction,**kw):return sealed({**{k:v for k,v in prediction.items() if k!='prediction_id'},**kw},'prediction_id')


def test_original_baseline_and_two_direction_tails():
    d,p,policy=fixture();r=run(d,p,policy)
    assert r['statistical_criteria_met']
    assert not r['predictive_eligible_for_review'] and r['decision']=='retain_baseline'
    assert 'independent_training_custody' in r['missing_qualification_evidence']
    assert r['directional_tails_f']['overprediction']==dict(baseline=4,candidate=1)
    assert not r['action_effect_qualified'] and not r['selected_model_changed']
    assert not r['training_custody_independently_verified']


def test_better_mean_cannot_hide_overheating_miss():
    d,p,policy=fixture();p[0]=change(p[0],value=68)
    r=run(d,p,policy)
    assert r['comparison']['promotion_allowed']
    assert r['directional_tails_f']['underprediction']==dict(baseline=0,candidate=2)
    assert r['decision']=='retain_baseline'


@pytest.mark.parametrize('changes',[dict(training_labels_available_through='2026-10-20T00:00:00Z'),
    dict(forecast_cohort_id='d'*64),dict(feature_cohort_id='d'*64),dict(value=True)])
def test_overlap_and_mismatched_predictions_refused(changes):
    d,p,policy=fixture();p[0]=change(p[0],**changes)
    with pytest.raises(ValueError):run(d,p,policy)


def test_unknown_policy_or_missing_predictions_retains_baseline():
    d,p,policy=fixture();policy.pop('thermal_tail_non_regression_f')
    assert run(d,p,policy)['decision']=='retain_baseline'
    assert run(d,[],policy)['decision']=='retain_baseline'
    with pytest.raises(ValueError):run(d,p+p[:1],policy)


def test_same_day_earlier_origin_defines_episode_boundary():
    d,p,policy=fixture();d['rows'][1]['episode_id']='0'
    d=sealed({k:v for k,v in d.items() if k!='dataset_id'},'dataset_id')
    p[1]=change(p[1],training_labels_available_through='2026-10-20T12:00:00Z')
    with pytest.raises(ValueError,match='episode'):run(d,p,policy)


def test_resealed_duplicate_dataset_rows_cannot_collapse_coverage():
    d,p,policy=fixture();d['rows'].append(dict(d['rows'][0]))
    d=sealed({k:v for k,v in d.items() if k!='dataset_id'},'dataset_id')
    with pytest.raises(ValueError,match='duplicate'):run(d,p,policy)
