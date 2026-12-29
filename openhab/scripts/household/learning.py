"""Chronological episode comparisons. Reports cannot promote models or actuate."""
from datetime import timedelta
from math import fsum,isfinite
from .codec import identity,canonical,loads
from .state_fields import clock

def chronological_folds(rows,*,train_episode_count,test_episode_count,embargo_seconds):
    if type(embargo_seconds) is not int or embargo_seconds<0 or train_episode_count<1 or test_episode_count<1:raise ValueError('explicit chronological policy required')
    groups={}
    for row in rows:groups.setdefault(row['episode_id'],[]).append(row)
    # Whole episodes can start together. Break ties by their stable identity so
    # reordering the same input cannot change fold membership or fitted scores.
    order = sorted(groups, key=lambda episode: (
        min(clock(row['origin']) for row in groups[episode]), canonical(episode)))
    folds = []
    for index in range(train_episode_count,len(order),test_episode_count):
        test=order[index:index+test_episode_count]
        boundary=min(clock(r['origin']) for e in test for r in groups[e])-timedelta(seconds=embargo_seconds)
        train=[e for e in order[:index] if all(clock(r['target_end'])<boundary and clock(r['label_available_at'])<=boundary for r in groups[e])]
        if len(train)>=train_episode_count:folds.append({'train':train[-train_episode_count:],'test':test,'training_cutoff':boundary.isoformat()})
    return folds

def score_candidate(*,baseline,candidate,dataset_manifest,evaluation_policy,include_bias=False):
    # Retain the full bounded declaration, including per-domain tail limits and
    # reviewers. A caller's fixed-before-evaluation flag is not proof of prior
    # custody; it must not become such a claim in this report.
    policy_document=None
    if isinstance(evaluation_policy,dict):
        try:
            raw_policy=canonical(evaluation_policy)
            if len(raw_policy)<=16384:policy_document=loads(raw_policy)
        except (TypeError,ValueError,RecursionError):
            pass
    rows=dataset_manifest['rows'];matched=[];excluded=[]
    seen=set()
    for row in rows:
        key=row.get('row_id',row['episode_id'])
        if key in seen:raise ValueError('unique prediction target identity required')
        seen.add(key)
        a=baseline.get(key);b=candidate.get(key);target=row['target']
        if any(type(x) not in (int,float) or not isfinite(x) for x in (a,b,target)):
            excluded.append(key);continue
        matched.append((key,abs(a-target),abs(b-target),a-target,b-target,row.get('regime','unknown'),row['episode_id']))
    n=len(matched);support=len({r[6] for r in matched});coverage=n/len(rows) if rows else 0
    base=fsum(r[1] for r in matched)/n if n else None;cand=fsum(r[2] for r in matched)/n if n else None
    policy_keys={'target','minimum_episodes','minimum_improvement','tail_non_regression','coverage_floor','resource_limit_passed','fixed_before_evaluation','policy_id'}
    # A retrospective reconstruction can describe physical relationships but
    # cannot qualify a forecast candidate, even with excellent apparent skill.
    predictive=dataset_manifest.get('classification') in ('as_served','as_known_reconstruction')
    finite_nonnegative=lambda value:type(value) in (int,float) and isfinite(value) and value>=0
    fixed=(policy_document is not None and policy_keys<=set(policy_document)
      and policy_document['fixed_before_evaluation'] is True
      and isinstance(policy_document['policy_id'],str) and bool(policy_document['policy_id'].strip())
      and isinstance(policy_document['target'],str) and bool(policy_document['target'].strip())
      and policy_document['target']==dataset_manifest.get('target')
      and type(policy_document['minimum_episodes']) is int and policy_document['minimum_episodes']>=1
      and all(finite_nonnegative(policy_document[k]) for k in ('minimum_improvement','tail_non_regression','coverage_floor'))
      and policy_document['coverage_floor']<=1
      and type(policy_document['resource_limit_passed']) is bool)
    tail_base=max((r[3] for r in matched),default=None);tail_candidate=max((r[4] for r in matched),default=None)
    # Passing caller-declared criteria conveys no authority. This scorer
    # cannot establish when a policy was frozen or who approved selection.
    failures = []
    if not predictive:
        failures.append('dataset_not_predictive')
    if not fixed:
        failures.append('explicit_policy_not_fixed')
    if not n:
        failures.append('no_matched_targets')
    if fixed:
        if support < policy_document['minimum_episodes']:
            failures.append('insufficient_episodes')
        if coverage < policy_document['coverage_floor']:
            failures.append('insufficient_coverage')
        if n and base - cand < policy_document['minimum_improvement']:
            failures.append('insufficient_improvement')
        if n and tail_candidate - tail_base > policy_document['tail_non_regression']:
            failures.append('tail_regression')
        if not policy_document['resource_limit_passed']:
            failures.append('resource_limit_not_met')
    slices={}
    for regime in sorted({r[5] for r in matched}):
        s=[r for r in matched if r[5]==regime];slices[regime]={'count':len(s),'baseline_mae':fsum(r[1] for r in s)/len(s),'candidate_mae':fsum(r[2] for r in s)/len(s)}
    body=dict(schema='earthship-household-learning-comparison/v4',dataset_id=dataset_manifest['dataset_id'],classification=dataset_manifest['classification'],
      evaluation_policy=policy_document,evaluation_policy_id=None if policy_document is None else identity(policy_document),
      policy_freeze_custody_verified=False,
      matched_count=n,independent_episode_count=support,excluded=excluded,coverage=coverage,baseline_mae=base,candidate_mae=cand,
      baseline_max_overprediction=tail_base,candidate_max_overprediction=tail_candidate,slices=slices,
      declared_criteria_met=not failures,criteria_failures=failures,
      promotion_allowed=False,selected_model_changed=False,decision='retain_baseline',
      reason=failures[0] if failures else 'policy_freeze_unverified',
      action_effect_qualified=False,automatic_actuation=False)
    if include_bias:
        body.update(
            baseline_bias=fsum(row[3] for row in matched)/n if n else None,
            candidate_bias=fsum(row[4] for row in matched)/n if n else None)
    return {**body,'comparison_id':identity(body)}
