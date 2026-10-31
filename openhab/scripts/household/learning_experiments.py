"""Bounded registered H06 experiment. Frozen training-only preprocessing.

This is a diagnostic candidate, never a model selector or causal experiment.
"""
from statistics import median
from .codec import identity
from .learning import chronological_folds,score_candidate

def evaluate_source_age_candidate(dataset,*,train_days=2,embargo_seconds=86400):
    rows=dataset['rows'];epochs=sorted({r['bank_epoch'] for r in rows});reports=[]
    for epoch in epochs:
        cohort=[r for r in rows if r['bank_epoch']==epoch]
        folds=chronological_folds(cohort,train_episode_count=train_days,test_episode_count=1,embargo_seconds=embargo_seconds)
        baseline={};candidate={};ablated={};fold_reports=[];evaluated=[]
        for fold in folds:
            # Split entire days, purge target overlap/maturity before fitting.
            train=[r for r in cohort if r['episode_id'] in fold['train']]
            test=[r for r in cohort if r['episode_id'] in fold['test']]
            supported=lambda r:all(f['value'] is not None for f in r['features']['values'].values())
            train=[r for r in train if supported(r)]
            if not train:continue
            # Transparent regime split defined BEFORE evaluating test outcomes.
            # Median training age and residuals are training-only preprocessing.
            age=lambda r:sum(f['value'] for f in r['features']['values'].values())
            split=median(age(r) for r in train);residual=median(r['target']-r['baseline'] for r in train)
            corrections={}
            for group in (False,True):
                values=[r['target']-r['baseline'] for r in train if (age(r)>split)==group]
                corrections[group]=median(values) if values else residual
            for r in test:
                key=r['row_id'];baseline[key]=r['baseline'];ablated[key]=min(100,max(0,r['baseline']+residual))
                if supported(r):candidate[key]=min(100,max(0,r['baseline']+corrections[age(r)>split]))
                evaluated.append(r)
            fold_reports.append({**fold,'train_count':len(train),'test_count':len(test),'training_age_split_seconds':split,
              'training_global_residual_soc_pct':residual,'group_corrections_soc_pct':{str(k):v for k,v in corrections.items()}})
        manifest={**dataset,'rows':evaluated};comparison=score_candidate(baseline=baseline,candidate=candidate,dataset_manifest=manifest,evaluation_policy={})
        ablation=score_candidate(baseline=ablated,candidate=candidate,dataset_manifest=manifest,evaluation_policy={})
        reports.append(dict(bank_epoch=epoch,folds=fold_reports,comparison=comparison,feature_ablation=ablation))
    body=dict(schema='earthship-household-experiment/v1',hypothesis='H06',dataset_id=dataset['dataset_id'],candidate='training_median_source_age_residual_groups/v1',
      protocol=dict(train_days=train_days,test_days=1,embargo_seconds=embargo_seconds,preprocessing='training_only'),
      cohorts=reports,promotion_allowed=False,selected_model_changed=False,action_effect_qualified=False,
      decision='retain_baseline',limitations=['Reconstructed features are not as-served model outputs.','No fixed promotion policy or independent prospective qualification.','Response to advice remains an unobserved confounder.'])
    return {**body,'experiment_id':identity(body)}
