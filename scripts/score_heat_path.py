"""Keep the same operational weather, observations, gaps and reference models.

Input rows must already have passed score_issued_heat against their pinned
receipts. Reproduce the earlier response from the archived exposure before
introducing any new retrospective columns. Never write to the input objects.
"""
from collections import Counter
from datetime import timedelta

from compare_issued_heat import _days, _series, context
from household.codec import identity
from household.state_fields import clock
from review_heat_path import ARMS
from review_heat_response import celsius
from review_heat_transfer import DAYS, FIRST
from review_issued_heat import RULE, continue_one
from review_thermal_inputs import check
from score_issued_heat import COUNT, LEADS, ROLES, errors


def extend(row, trial, parent, base, proposed):
    day = row['day']
    check(day in DAYS and trial['day'] == day and trial['schema'] == RULE
          and trial['inputs'] == row['input'] and row['fit'] == parent
          and row['comparison'] == 'unqualified'
          and all(row[k] is False for k in ('selection_allowed', 'training_allowed','automatic_actuation')),
          'different matched issue or permission')
    roles = {}
    if row['status'] != 'paired':
        check(row['status'] in ('unresolved_index', 'no_original_pair') and
              trial['unavailable'] == 'no_original_pair', 'unknown pair exclusion')
        for role, old in row.get('roles',{}).items():
            # Still allow measured support to be counted for other products.
            roles[role] = _include(old, role, {arm:[] for arm in ARMS})
        return dict(row, roles=roles)
    check(identity({k:v for k,v in trial.items() if k!='review_id'}) == trial['review_id'] == row['trial']
          and trial['fit'] == parent and trial['origin'] == row['issue'] and
          trial['state'] == row['state'] and trial['bundle'] == row['bundle'] and
          all(trial[k] is False for k in ('selection_allowed', 'issued_challengers',
                                         'training_allowed', 'automatic_actuation', 'calibration')),
          'unmatched trial record')
    start = clock(row['issue'])
    check(start == FIRST+timedelta(days=DAYS.index(day), seconds=15) and
          len(trial['exposure']) == len(trial['conditioned']) == COUNT and
          type(trial['sources']['common_snapshot']) is bool, 'wrong forcing clock or coverage')
    initial = list(map(celsius,trial['initial_f']))
    curves = {}
    for arm in ARMS:
        component = 'horizontal' if arm == 'horizontal' else 'offered'
        forcing = [(weather[0], sky[component] if trial['sources']['common_snapshot'] else None)
                   for weather,sky in zip(trial['conditioned'],trial['exposure'],strict=True)]
        expected = trial['trajectories_f'][arm]
        check(continue_one(base[arm][0], initial, start, forcing) == expected,
              'earlier trajectory changed')
        path = continue_one(proposed[arm][0], initial, start, forcing)
        check(len(expected) == len(path), 'support changed')
        curves[arm] = path
    for r, role in enumerate(ROLES):
        old = row['roles'][role]
        for arm in ARMS:
            before = [s[r] for s in trial['trajectories_f'][arm]]
            check(old['predictions'][arm] == before + [None]*(COUNT-len(before)), 'prior score series changed')
        roles[role] = _include(old, role, {arm:[s[r] for s in v] for arm,v in curves.items()})
    return dict(row, roles=roles)


def _include(old, role, curves):
    values = old['temperature_f']
    predictions, evaluations = old['predictions'].copy(), old['errors'].copy()
    for k in ('issued', *ARMS):
        check(evaluations[k] == errors(values,predictions[k],role), 'changed receipt or reference score')
    for arm, values_f in curves.items():
        key = arm+'.path'
        check(key not in predictions, 'duplicate experimental column')
        predictions[key] = values_f+[None]*(COUNT-len(values_f))
        evaluations[key] = errors(values,predictions[key],role)
    return dict(old, predictions=predictions, errors=evaluations)


def compare(scored, trials, originals, parent, digest, base, proposed, guard):
    check([r['day'] for r in scored] == [r['day'] for r in trials] == list(DAYS)
          and all(identity(originals[r['day']]) == r['input'] for r in scored),
          'incomplete origin list')
    ctx = context(originals)
    rows = []
    for r,t in zip(scored,trials,strict=True):
        guard()
        rows.append(extend(r,t,parent,base,proposed))
    results = {}
    for role in ROLES:
        arms = results[role] = {}
        for source in ARMS:
            for reference in (source,'issued'):
                guard()
                arm = source+'.path'
                days = _days(rows,role,arm,reference)
                leads = {str(h):_series(rows,role,arm,reference,ctx,h) for h in (*LEADS,'high','low')}
                arms[arm+'_vs_'+reference] = dict(days=days,leads=leads)
    return dict(schema='earthship-retrospective-daily-response/v1', parent=parent, fit=digest,
                scheduled=len(rows), status=dict(Counter(r['status'] for r in rows)),
                inputs=identity(scored), trials=identity(trials), extended=identity(rows),
                results=results, observed_weather='unknown', qualification=False, issued=False,
                selection_allowed=False, automatic_actuation=False, training_allowed=False)
