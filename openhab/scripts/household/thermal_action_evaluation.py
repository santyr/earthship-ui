"""Compare original thermal baselines with retained offline predictions.

No fitting or activation. Prediction metadata is an admission contract, not
independent proof of fitting custody or causal action effects.
"""
from math import isfinite
from .codec import identity
from .state_fields import clock,DIGEST
from .learning import score_candidate


def evaluate_thermal_candidate(*,dataset,predictions,evaluation_policy):
    if (dataset.get('schema')!='earthship-thermal-action-dataset/v1'
            or dataset.get('dataset_id')!=identity({k:v for k,v in dataset.items() if k!='dataset_id'})):
        raise ValueError('original thermal dataset required')
    if not isinstance(predictions,list) or len(predictions)>512:
        raise ValueError('bounded retained candidate predictions required')
    if not isinstance(dataset['rows'],list) or len(dataset['rows'])>512:
        raise ValueError('bounded original thermal rows required')
    rows={r['row_id']:r for r in dataset['rows']}
    if len(rows)!=len(dataset['rows']):raise ValueError('duplicate original thermal target refused')
    baseline={key:r['baseline'] for key,r in rows.items()};candidate={};receipts=[]
    episode_start={}
    for row in rows.values():
        episode_start[row['episode_id']]=min(episode_start.get(row['episode_id'],clock(row['origin'])),clock(row['origin']))
    required={'row_id','value','training_labels_available_through','artifact_sha256','forecast_cohort_id','feature_cohort_id','prediction_id'}
    for prediction in predictions:
        if (not isinstance(prediction,dict) or set(prediction)!=required
                or prediction['prediction_id']!=identity({k:v for k,v in prediction.items() if k!='prediction_id'})):
            raise ValueError('identified retained prediction required')
        key=prediction['row_id']
        if key not in rows or key in candidate:raise ValueError('unique original thermal prediction target required')
        row=rows[key];value=prediction['value']
        if type(value) not in (int,float) or not isfinite(value):raise ValueError('finite candidate temperature required')
        if (not isinstance(prediction['artifact_sha256'],str) or not DIGEST.fullmatch(prediction['artifact_sha256'])
                or prediction['forecast_cohort_id']!=row['forecast_cohort_id']
                or prediction['feature_cohort_id']!=row['features']['cohort_id']):
            raise ValueError('candidate artifact/cohort differs')
        # Hold out the entire declared episode, including earlier targets on
        # the same day. Do not allow labels from that episode into training.
        if clock(prediction['training_labels_available_through'])>=episode_start[row['episode_id']]:
            raise ValueError('candidate training overlaps held-out episode')
        candidate[key]=value;receipts.append(prediction['prediction_id'])
    comparison=score_candidate(baseline=baseline,candidate=candidate,dataset_manifest=dataset,evaluation_policy=evaluation_policy)
    matched=[r for key,r in rows.items() if key in candidate]
    tails={}
    for direction,sign in [('overprediction',1),('underprediction',-1)]:
        tails[direction]={name:max((max(0,sign*(values[r['row_id']]-r['target'])) for r in matched),default=None)
                          for name,values in [('baseline',baseline),('candidate',candidate)]}
    limits=evaluation_policy.get('thermal_tail_non_regression_f') if isinstance(evaluation_policy,dict) else None
    fixed=(isinstance(limits,dict) and set(limits)==set(tails)
           and all(type(v) in (int,float) and isfinite(v) and v>=0 for v in limits.values()))
    tail_pass=bool(fixed and matched and all(t['candidate']-t['baseline']<=limits[name] for name,t in tails.items()))
    body=dict(schema='earthship-thermal-action-comparison/v1',dataset_id=dataset['dataset_id'],
        comparison=comparison,prediction_receipts=sorted(receipts),directional_tails_f=tails,
        directional_tail_policy_valid=fixed,directional_tail_passed=tail_pass,
        statistical_criteria_met=bool(comparison['promotion_allowed'] and tail_pass),
        predictive_eligible_for_review=False,decision='retain_baseline',
        missing_qualification_evidence=['independent_training_custody','physical_action_episode_independence',
            'original_query_replay','later_season_support','feature_ablation'],
        training_custody_independently_verified=False,physical_action_episode_independence_verified=False,
        action_effect_qualified=False,selected_model_changed=False,automatic_actuation=False)
    return {**body,'thermal_comparison_id':identity(body)}
