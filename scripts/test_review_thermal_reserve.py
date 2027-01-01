"""A service-state substitution and a measured north wall are different starts."""
from datetime import timedelta

import pytest

from household.codec import canonical, identity, loads
from review_heat_response import celsius
from review_issued_heat import continue_one
from review_thermal_reserve import CASES,FITS,score,signed,summarize
from score_issued_heat import DAYS, FIRST, HOUR, ROLES, errors
from test_score_issued_heat import FIT, fixtures
from thermal_model.heat_balance import Plant, Wall
from thermal_model.heat_identification import Estimate


def sample():
    origin=FIRST+timedelta(seconds=15)
    row, trial=fixtures()
    row.update(initial=dict(air_f=72.,mass_f=69.))
    model=Estimate(Plant(1.,8.,.4,.18,.02,.3),.15,Wall(0.,0.),{})
    temp=[(0.,2. if i<8 else 0.) for i in range(24)]
    start=[celsius(72.),celsius(71.)]
    trial.update(initial_f=[72.,71.],inputs=identity(row),
                 exposure=[dict(offered=v) for _,v in temp],conditioned=temp,
                 sources=dict(common_snapshot=True,solar='d'*64))
    for label in ('glass','no_sun'):
        trial['trajectories_f'][label]=continue_one(model,start,origin,temp if label=='glass' else [(0.,0.)]*24)
    trial['review_id']=identity({k:v for k,v in trial.items() if k!='review_id'})
    return row, trial, {k:(model,None) for k in FITS}


def run(row,trial,models):
    return loads(canonical(signed(row,trial,FIT,models,guard=lambda:None)))


def outcomes(row,trial):
    roles={}
    for i,role in enumerate(ROLES):
        observed=[70.]*24
        predicted=[v[i] for v in trial['trajectories_f']['glass']]
        roles[role]=dict(temperature_f=observed,support=['measured']*24,receipts=['a'*64]*24,
                         predictions=dict(glass=predicted),errors=dict(glass=errors(observed,predicted,role)))
    return dict(day=DAYS[0],input=identity(row),fit=FIT,comparison='unqualified',
                measurement_time=(FIRST+25*HOUR).isoformat(),state=row['state'],bundle=row['bundle'],
                trial=trial['review_id'],status='paired',issue=row['issue'],roles=roles)


def test_one_changed_start_holds_the_weather_and_hourly_support_fixed():
    row, trial, models=sample()
    measured=run(row,trial,models)
    c=measured['cases']
    assert set(c)==set(CASES)
    assert c['glass']['start_mass_c']==celsius(71)
    assert c['serving_mass']['start_mass_c']==celsius(69)
    assert c['glass']['weather']!=c['serving_mass']['weather']
    for name in ('opaque_covered_quarter','reduced_glazing'):
        assert c['glass']['dark']==c[name]['dark'] and c['glass']['weather']!=c[name]['weather']
    result=score(measured,outcomes(row,trial))
    padded=[dict(day=d,status='unavailable',reason='absent') for d in DAYS[1:]]
    report=summarize([result,*padded])
    assert report['missing']=={'absent':28}
    assert all(v==1 for v in report['coverage'].values())
    assert report['slices']['glass']['air']['hourly']['improvement_f']==0
    assert report['slices']['serving_mass']['mass']['night_low']['improvement_f']!=0
    with pytest.raises(ValueError):
        summarize([result])


def test_explicit_gaps_unavailable_fit_and_unmatched_observation():
    row,trial,models=sample()
    models['large_mass']=(None,'unstable')
    review=run(row,trial,models)
    result=outcomes(row,trial)
    assert 'large_mass' not in score(review,result)['results']
    result['roles']['air']['support'][2]='missing'
    with pytest.raises(ValueError):
        score(review,result)
    result['roles']['air']['temperature_f'][2]=None
    role=result['roles']['air']
    role['errors']['glass']=errors(role['temperature_f'],role['predictions']['glass'],'air')
    measured=score(review,result)['results']['glass']
    assert measured['air']['daily'] is None and measured['mass']['daily'] is not None
    trial['exposure'][7]['offered']=None
    with pytest.raises(ValueError):
        run(row,trial,models)
    trial['review_id']=identity({k:v for k,v in trial.items() if k!='review_id'})
    assert run(row,trial,models)['reason']=='incomplete_24h_glass_support'


def test_rewritten_endpoint_cannot_be_used_as_a_counterfactual():
    row,trial,models=sample()
    trial['trajectories_f']['no_sun'][15][1]+=1
    trial['review_id']=identity({k:v for k,v in trial.items() if k!='review_id'})
    with pytest.raises(ValueError):
        run(row,trial,models)
