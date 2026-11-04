"""H02/H03 endpoint backtests over original selected physical predictions.

Reuse the existing site residual fitter. No acquisition, original-query replay,
serving, model selection or causal interpretation is authorized here.
"""
from collections import Counter
from math import isfinite
from zoneinfo import ZoneInfo
from .codec import canonical,loads,identity
from .state_fields import clock,DIGEST
from .learning import chronological_folds,score_candidate
from .thermal_action_evaluation import evaluate_thermal_candidate

BASE=('air','mass_proxy','outdoor')
FEATURES={
    'H02':BASE+('wind','fan_power','vent_open','vent_open_observed_duration_seconds',
        'indoor_outdoor_delta_f','vent_temperature_proxy_f','wind_opening_proxy_m_s'),
    'H03':BASE+('glazing_irradiance','shade_open','shade_open_observed_duration_seconds',
        'solar_aperture_proxy_w_m2','solar_elevation_degrees','glazing_incidence_cosine')}
PROTOCOL_KEYS={'train_episode_count','embargo_seconds','minimum_training_rows','ridge','correction_limit_f','cohort_policy'}
BASELINE_COHORT_KEYS={'forecast_population','artifact_sha256','fitted_runtime_sha256','model_rule',
    'execution_runtime_sha256','coordinator_runtime_sha256','air_sensor_epoch','target','unit','evaluation'}

def _finite(v):return type(v) in (int,float) and isfinite(v)
def _sealed(body,key):return {**body,key:identity(body)}

def _inputs(dataset,protocol,trained_at):
    if (not isinstance(dataset,dict) or dataset.get('schema')!='earthship-thermal-action-dataset/v1'
            or dataset.get('dataset_id')!=identity({k:v for k,v in dataset.items() if k!='dataset_id'})
            or dataset.get('classification') not in ('as_served','as_known_reconstruction')
            or dataset.get('target')!='qualified_shared_air_endpoint_degF'):
        raise ValueError('original predictive thermal endpoint dataset required')
    if (not isinstance(protocol,dict) or set(protocol)!=PROTOCOL_KEYS
            or type(protocol['train_episode_count']) is not int or not 1<=protocol['train_episode_count']<=31
            or type(protocol['embargo_seconds']) is not int or not 0<=protocol['embargo_seconds']<=31*86400
            or type(protocol['minimum_training_rows']) is not int or not 1<=protocol['minimum_training_rows']<=512
            or not _finite(protocol['ridge']) or protocol['ridge']<=0
            or not _finite(protocol['correction_limit_f']) or not 0<protocol['correction_limit_f']<=100000):
        raise ValueError('explicit bounded diagnostic fitting protocol required')
    if protocol['cohort_policy'] not in ('exact_forecast_cohort','compatible_baseline_family'):
        raise ValueError('explicit baseline comparison cohort policy required')
    if clock(trained_at)<clock(dataset['cutoff']):raise ValueError('recorded fitting clock precedes dataset cutoff')
    rows=dataset['rows']
    if not isinstance(rows,list) or len(rows)>512:raise ValueError('bounded original endpoint rows required')
    seen=set();targets=set();cohorts={}
    for row in rows:
        key=row['row_id'];target=(row['cohort_id'],clock(row['target_end']))
        if key in seen or target in targets:raise ValueError('unique original endpoint targets required')
        seen.add(key);targets.add(target)
        if (not _finite(row['baseline']) or not _finite(row['target'])
                or row['target_scope']!='air_sensor_location_not_mass_proxy'
                or not clock(row['origin'])<clock(row['target_end'])<=clock(dataset['cutoff'])
                or not clock(row['target_end'])<=clock(row['label_available_at'])<=clock(dataset['cutoff'])):
            raise ValueError('mature original air endpoint and baseline required')
        from .shared_thermal_origin import HORIZONS
        if (type(row['horizon_hours']) is not int or row['horizon_hours'] not in HORIZONS
                or (clock(row['target_end'])-clock(row['origin'])).total_seconds()!=row['horizon_hours']*3600
                or row['episode_id']!=clock(row['origin']).astimezone(ZoneInfo('America/Denver')).date().isoformat()):
            raise ValueError('original horizon and whole Denver-day episode required')
        for name in ('row_id','cohort_id','forecast_cohort_id','baseline_artifact_sha256',
                     'forecast_origin_id','input_snapshot_id','source_score_receipt_sha256'):
            if not isinstance(row.get(name),str) or not DIGEST.fullmatch(row[name]):raise ValueError('original endpoint identities required')
        features=row['features']
        if (features.get('schema') not in ('earthship-thermal-action-candidate-features/v1','earthship-thermal-action-candidate-features/v2','earthship-thermal-action-candidate-features/v3')
                or features.get('candidate_features_id')!=identity({k:v for k,v in features.items() if k!='candidate_features_id'})
                or clock(features['origin'])!=clock(row['origin']) or clock(features['known_at'])>clock(row['origin'])
                or features['snapshot_id']!=row['input_snapshot_id']):
            raise ValueError('unchanged original-origin candidate vector required')
        if (not isinstance(features.get('cohort_id'),str) or not DIGEST.fullmatch(features['cohort_id'])
                or row['cohort_id']!=identity(dict(forecast_cohort=row['forecast_cohort_id'],
                    feature_cohort=features['cohort_id'],horizon_hours=row['horizon_hours']))):
            raise ValueError('original forecast/feature/horizon cohort required')
        dimensions=(row['forecast_cohort_id'],features['cohort_id'],row['horizon_hours'],row['baseline_artifact_sha256'])
        if row['cohort_id'] in cohorts and cohorts[row['cohort_id']]!=dimensions:raise ValueError('mixed thermal cohorts refused')
        cohorts[row['cohort_id']]=dimensions
        original_cohort=row.get('forecast_cohort')
        if original_cohort is not None:
            if (not isinstance(original_cohort,dict) or set(original_cohort)!=BASELINE_COHORT_KEYS
                    or identity(original_cohort)!=row['forecast_cohort_id']
                    or original_cohort['artifact_sha256']!=row['baseline_artifact_sha256']):
                raise ValueError('original baseline cohort custody differs')
        if protocol['cohort_policy']=='compatible_baseline_family' and original_cohort is None:
            raise ValueError('complete original baseline cohort required for family comparison')
        values=features['values']
        if not isinstance(values,dict) or len(values)>64:raise ValueError('bounded original candidate values required')
        for name in set(FEATURES['H02'])|set(FEATURES['H03']):
            if values.get(name) is not None and not _finite(values[name]):raise ValueError('finite candidate inputs or explicit missing values required')
    return rows

def _comparison_group(row,policy):
    if policy=='exact_forecast_cohort':return row['cohort_id']
    # Routine refits change coefficients, not necessarily the model family.
    # Keep every other original runtime/rule/sensor/target dimension fixed and
    # retain the actual selected artifact and prediction separately per origin.
    family={k:v for k,v in row['forecast_cohort'].items() if k!='artifact_sha256'}
    return identity(dict(baseline_family=family,feature_cohort=row['features']['cohort_id'],horizon_hours=row['horizon_hours']))

def _pair(row,names,kind):
    body=dict(schema='earthship-historical-learning-pair/v1',kind=kind,origin=clock(row['origin']).isoformat(),
        target_at=clock(row['target_end']).isoformat(),lead_hours=row['horizon_hours'],
        availability_basis='retained_original_origin_features_with_mature_training_labels',
        forecast_sha256=row['forecast_origin_id'],features={n:row['features']['values'][n] for n in names},
        baseline=row['baseline'],outcome=row['target'],
        label=dict(sensor_epoch=row['features']['cohort_id'],target_policy=row['target_scope'],
            source_score_receipt_sha256=row['source_score_receipt_sha256']),
        origin_labels={},prospective_score=False,automatic_actuation=False)
    return _sealed(body,'pair_sha256')

def evaluate_thermal_residuals(*,dataset,protocol,trained_at,evaluation_policy,guard=lambda:None):
    """Retain models/receipts for later whole-day tests and matched ablations."""
    # The caller's deadline callback cannot alter inputs between folds.
    encoded=canonical(dataset)
    if len(encoded)>16*1024**2:raise ValueError('bounded original dataset required')
    dataset=loads(encoded)
    if not isinstance(protocol,dict) or not isinstance(evaluation_policy,dict):raise ValueError('explicit protocol and policy objects required')
    if len(canonical(protocol))>16384 or len(canonical(evaluation_policy))>16384:raise ValueError('bounded experiment declarations required')
    protocol=loads(canonical(protocol));evaluation_policy=loads(canonical(evaluation_policy))
    rows=_inputs(dataset,protocol,trained_at)
    if not callable(guard):raise ValueError('experiment deadline guard required')
    from weather_learning.site_calibration import fit_residual,predict_retrospective
    grouped={}
    for row in rows:grouped.setdefault(_comparison_group(row,protocol['cohort_policy']),[]).append(row)
    fold_cache={key:chronological_folds(source,train_episode_count=protocol['train_episode_count'],
        test_episode_count=1,embargo_seconds=protocol['embargo_seconds']) for key,source in grouped.items()}
    hypotheses={};fitted_any=False
    for hypothesis,names in FEATURES.items():
        reports=[]
        for cohort,source in sorted(grouped.items()):
            guard();folds=fold_cache[cohort]
            missing=Counter(name for row in source for name in names if row['features']['values'].get(name) is None)
            supported=lambda r:all(r['features']['values'].get(n) is not None for n in names)
            predictions=[];ablated=[];fold_reports=[];evaluated=[];receipts=[]
            for fold in folds:
                guard();train=[r for r in source if r['episode_id'] in fold['train'] and supported(r)]
                test=[r for r in source if r['episode_id'] in fold['test']];evaluated.extend(test)
                if len(train)<protocol['minimum_training_rows']:
                    fold_reports.append(dict(fold,models=None,reason='insufficient_supported_training_rows',supported_training_rows=len(train)))
                    continue
                models={}
                for variant,columns in [('candidate',names),('ablation',BASE)]:
                    guard();kind='household_air_endpoint_degF/'+hypothesis+'/'+variant
                    pairs=[_pair(row,columns,kind) for row in train]
                    models[variant]=fit_residual(pairs,kind=kind,cutoff=clock(fold['training_cutoff']),
                        trained_at=clock(trained_at),correction_limit=protocol['correction_limit_f'],ridge=protocol['ridge'])
                    guard();fitted_any=True
                through=max((r['label_available_at'] for r in train),key=clock)
                for row in test:
                    if not supported(row):continue
                    for variant,columns,target in [('candidate',names,predictions),('ablation',BASE,ablated)]:
                        guard();receipt=predict_retrospective(models[variant],
                            {n:row['features']['values'][n] for n in columns},baseline=row['baseline'],origin=clock(row['origin']))
                        receipts.append(dict(row_id=row['row_id'],variant=variant,receipt=receipt))
                        target.append(_sealed(dict(row_id=row['row_id'],value=receipt['value'],
                            training_labels_available_through=through,artifact_sha256=models[variant]['model_sha256'],
                            forecast_cohort_id=row['forecast_cohort_id'],feature_cohort_id=row['features']['cohort_id']),'prediction_id'))
                fold_reports.append(dict(fold,models=models,reason=None,supported_training_rows=len(train),
                    training_row_ids=sorted(r['row_id'] for r in train),training_labels_available_through=through))
            manifest=_sealed({**{k:v for k,v in dataset.items() if k!='dataset_id'},
                'rows':evaluated,'parent_dataset_id':dataset['dataset_id']},'dataset_id')
            comparison=evaluate_thermal_candidate(dataset=manifest,predictions=predictions,evaluation_policy=evaluation_policy)
            candidate={p['row_id']:p['value'] for p in predictions};ablation={p['row_id']:p['value'] for p in ablated}
            assert set(candidate)==set(ablation)
            ablation_report=score_candidate(baseline=ablation,candidate=candidate,dataset_manifest=manifest,evaluation_policy={})
            reports.append(dict(cohort_id=cohort,row_count=len(source),held_out_row_count=len(evaluated),folds=fold_reports,
                baseline_artifact_sha256s=sorted({r['baseline_artifact_sha256'] for r in source}),
                original_forecast_cohort_ids=sorted({r['forecast_cohort_id'] for r in source}),
                comparison=comparison,feature_ablation=ablation_report,retrospective_prediction_receipts=receipts,
                matched_candidate_row_ids=sorted(candidate),matched_ablation_row_ids=sorted(ablation),missing_features=dict(sorted(missing.items())),
                origin_months=sorted({clock(r['origin']).strftime('%Y-%m') for r in source})))
        hypotheses[hypothesis]=dict(target='air_endpoint_degF',candidate_feature_names=list(names),
            ablation_feature_names=list(BASE),cohorts=reports,remaining_targets=['mass_proxy_trajectory']+(['future_measured_AC_energy'] if hypothesis=='H02' else []))
    body=dict(schema='earthship-thermal-residual-experiment/v1',dataset_id=dataset['dataset_id'],protocol=loads(canonical(protocol)),
        fitting_clock=trained_at,hypotheses=hypotheses,fit_executed=fitted_any,source_exclusions=dataset['excluded'],
        fitting_rule='existing_target_weighted_standardized_ridge_residual_v2',
        split_basis='Denver_calendar_day_not_independent_physical_action_episode',
        ablation_population='same_supported_training_and_test_rows_as_full_candidate',
        as_served_predictions=False,decision='retain_baseline',selected_model_changed=False,action_effect_qualified=False,automatic_actuation=False,
        limitations=dict(independent_training_custody_verified=False,physical_action_episode_independence_verified=False,
            original_query_replay_qualified=False,later_season_support_qualified=False),
        unevaluated_targets={'H05':['confirmed_joint_action_episodes','future_measured_fan_AC_energy','comfort_extremes','causal_action_comparison']})
    return _sealed(body,'experiment_id')
