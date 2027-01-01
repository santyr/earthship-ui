from copy import deepcopy
from dataclasses import replace
from datetime import timedelta
import pytest

from household.codec import identity
from review_heat_response import celsius
from review_issued_heat import continue_one, RULE
from score_heat_path import extend, FIRST, ARMS, ROLES, COUNT, errors
from thermal_model.heat_balance import Plant, Wall
from thermal_model.heat_identification import Estimate


def data(compatible=True, gap=None):
    start = FIRST+timedelta(seconds=15)
    m = Estimate(Plant(5.,50.,.5,.3,.1,.4),.2,Wall(.1,.5),{})
    base = {k:(m, None) for k in ARMS}
    changed = {k:(replace(m,plant=replace(m.plant,air_share=.75)),None) for k in ARMS}
    initial = [68.,65.]
    trial = dict(schema=RULE, day='2026-12-01', inputs='earlier', fit='parent', state='root', bundle='forecast',
                 automatic_actuation=False, selection_allowed=False, training_allowed=False,
                 issued_challengers=False, calibration=False, origin=start.isoformat(), initial_f=initial,
                 conditioned=[[6.,1.]]*COUNT,sources=dict(common_snapshot=compatible),
                 exposure=[dict(horizontal=4.,offered=None if i==gap else 7.) for i in range(COUNT)],
                 trajectories_f={})
    for arm in ARMS:
        key = 'horizontal' if arm=='horizontal' else 'offered'
        forcing = [(6.,c[key] if compatible else None) for c in trial['exposure']]
        trial['trajectories_f'][arm] = continue_one(m,list(map(celsius,initial)),start,forcing)
    trial['review_id'] = identity(trial)
    row = dict(status='paired', day=trial['day'], input='earlier', state='root', bundle='forecast', roles={},
               invocation='unchanged', issue=start.isoformat(), trial=trial['review_id'], fit='parent',
               automatic_actuation=False, training_allowed=False,selection_allowed=False,comparison='unqualified')
    for i,role in enumerate(ROLES):
        paths = {k:[p[i] for p in r] + [None]*(COUNT-len(r)) for k,r in trial['trajectories_f'].items()}
        paths['issued']=[66.]*COUNT
        y = [70.]*COUNT
        row['roles'][role]=dict(temperature_f=y,predictions=paths,
                                 errors={k:errors(y,p,role) for k,p in paths.items()})
    return row, trial, base, changed


@pytest.mark.parametrize('same,gap',[(False,None),(True,12),(True,None)])
def test_response_replacement_changes_only_parameters(same,gap):
    row, trial, base, proposed = data(same,gap)
    saved = deepcopy((row,trial))
    after = extend(row,trial,'parent',base,proposed)
    assert saved==(row,trial)
    for role in ROLES:
        previous = row['roles'][role]
        new = after['roles'][role]
        assert previous['errors']['issued'] == new['errors']['issued']
        for k in ARMS:
            y = new['predictions'][k+'.path']
            n = (gap if gap and k!='horizontal' else COUNT) if same else 0
            assert y[n:] == [None]*(COUNT-n)
            assert all(v is not None for v in y[:n])
            assert not n or y!=previous['predictions'][k]
            assert (new['errors'][k+'.path']['daily'] is not None) == (n==COUNT)


@pytest.mark.parametrize('what',['weather','score','reference','permission'])
def test_mismatched_exposure_score_or_eligibility_cannot_enter_replay(what):
    row, trial, base, proposed = data()
    if what=='weather':
        trial['exposure'][8]['offered']+=1.
        trial.pop('review_id')
        trial['review_id']=row['trial']=identity(trial)
    if what=='score':
        row['roles']['air']['temperature_f'][6]=100.
    if what=='reference':
        row['roles']['mass']['predictions']['glass'][0]=42.
    if what=='permission':
        row['selection_allowed']=True
    with pytest.raises(ValueError):
        extend(row,trial,'parent',base,proposed)


def test_unresolved_date_is_counted_without_new_evidence():
    row, trial, base, proposed = data()
    row.update(status='unresolved_index')
    row.pop('roles')
    trial=dict(schema=RULE,day=row['day'],inputs=row['input'],unavailable='no_original_pair')
    skipped = extend(row,trial,'parent',base,proposed)
    assert skipped['status']=='unresolved_index' and not skipped['roles']
