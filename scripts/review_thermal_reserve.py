"""Replay finite loss offsets and air comfort from an existing private trial.

No absolute capacity inference. A dark stress test removes only solar input.
The other alternatives each change one assumption or reuse one earlier fit.
No outcome data enter this program. Read the separate scoring file later.
"""
from datetime import timedelta

from household.codec import identity
from household.state_fields import clock
from review_heat_response import CONTRASTS, celsius, fahrenheit
from review_issued_heat import RULE as TRIAL
from review_thermal_inputs import check
from score_issued_heat import BOUNDS, COUNT, FIRST, HOUR, DAYS, ROLES
from thermal_model.heat_balance import Forcing, State, quantity
from thermal_model.heat_reserve import study

SCHEMA = 'earthship-conditional-loss-offset/v1'
FITS = ('glass','wall_mixed','wall_offset','small_mass','large_mass','no_mass_outdoor','light_scale')
SINGLE = ('serving_mass','opaque_covered_quarter','reduced_glazing','no_internal')
CASES = (*FITS,*SINGLE)
FLOOR, CEILING = (celsius(BOUNDS[k]) for k in ('cold','hot'))


def _comfort(v):
    return dict(low_f=fahrenheit(v['low'][1]), low_at=v['low'][0], high_f=fahrenheit(v['high'][1]),
                high_at=v['high'][0], first_below=v['first_below'], first_above=v['first_above'],
                through=v['through'], hours_below=v['hours_below'], hours_above=v['hours_above'],
                cold_degree_f_hours=1.8*v['cold_k_hours'], hot_degree_f_hours=1.8*v['hot_k_hours'],
                crossing_method=v['interpolation'])


def _arm(name, fit, initial, origin, raw, guard):
    # The glass fit implicitly absorbed the operation of any shades. Scaling
    # today's heat by 75% again tests sensitivity, never an inferred effect.
    factor = {'opaque_covered_quarter': .75, 'reduced_glazing': .9}.get(name, CONTRASTS.get(name, CONTRASTS['glass']).fraction)
    solar = [v['offered']*factor for v in raw['exposure']]
    internal = 0. if name == 'no_internal' else fit.assumed_internal_kw
    t = origin
    weather = []
    state = fit.operator.inverse(*initial)
    for (temp, _), heat in zip(raw['conditioned'],solar,strict=True):
        weather.append(Forcing(t,t+HOUR,temp,temp,heat,internal))
        t += HOUR
    result = study(fit.plant,state,weather,start=origin,lower=FLOOR,upper=CEILING,guard=guard)
    def measured(nodes):
        return [[fahrenheit(air), fahrenheit(fit.operator.predicted(State(air,mass)))] for air,mass in nodes]
    points = measured(result.pop('weather_states_c'))
    dark = measured(result.pop('dark_states_c'))
    if name == 'glass':
        # Check every endpoint without a second integration.
        check(points == raw['trajectories_f']['glass'] and dark == raw['trajectories_f']['no_sun'],
              'changed initial point or solar exposure')
    responses = dict(hourly_air_wall_f=points, heat_factor=factor, internal_kw=internal, start_mass_c=state.mass,
                     model=name if name in FITS else 'glass',
                     initial='service_estimate' if name == 'serving_mass' else 'measured_wall',
                     weather=_comfort(result.pop('conditioned')), dark=_comfort(result.pop('no_more_sun')))
    responses.update(result)
    return responses


def assess(original, trial, transfer, models, *, guard):
    day = original['day']
    check(day in DAYS and trial['schema'] == TRIAL and trial['day'] == day and
          trial['inputs'] == identity(original), 'different original or date')
    data = dict(schema=SCHEMA, day=day, fit=transfer, original=trial['inputs'],
                evidence=trial.get('review_id'), policy_band_f=BOUNDS, status='unavailable',
                training_allowed=False, issued=False, automatic_actuation=False, thermal_soc=None,
                physical_calibration_qualified=False, selection_allowed=False, cases={})
    if 'unavailable' in trial:
        check(trial['unavailable']=='no_original_pair', 'unknown refusal')
        return dict(data, reason=trial['unavailable'])
    time = clock(trial['origin'])
    check(trial['review_id']==identity({k:v for k,v in trial.items() if k!='review_id'}) and
          trial['state']==original['state'] and trial['bundle']==original['bundle'] and
          time==clock(original['issue'])==FIRST+timedelta(days=DAYS.index(day),seconds=15) and
          original['status']=='reproduced' and original['scenario']=='baseline' and
          time<=clock(original['confirmed_at'])<time+HOUR and trial['fit']==transfer and
          all(trial[k] is False for k in ('issued_challengers','automatic_actuation','selection_allowed',
                                           'training_allowed','calibration')), 'different issue or forcing')
    data.update(origin=time,state=trial['state'],bundle=trial['bundle'])
    if trial['sources']['common_snapshot'] is not True:
        return dict(data,reason='weather_selection_differs')
    if (len(trial['conditioned'])!=COUNT or len(trial['exposure'])!=COUNT or
            any(v['offered'] is None for v in trial['exposure'])):
        return dict(data,reason='incomplete_24h_glass_support')
    start = [original['original_receipts'][role]['temperatureF'] for role in ROLES]
    check(start == trial['initial_f'] and start[0]==original['initial']['air_f'], 'initial measurements changed')
    if models['glass'][0] is None:
        return dict(data,reason='no_glass_fit')
    for name in CASES:
        guard()
        fit, reason = models[name if name in FITS else 'glass']
        if fit is None:
            data['cases'][name] = dict(unavailable=reason)
            continue
        wall = original['initial']['mass_f'] if name=='serving_mass' else start[1]
        pair = [celsius(quantity(v)) for v in (start[0],wall)]
        data['cases'][name] = _arm(name,fit,pair,time,trial,guard)
    data.update(status='conditional',reason='assumed_heat_scale',resource=trial['sources']['solar'])
    return data


def signed(original, trial, transfer, models, *, guard):
    value=assess(original,trial,transfer,models,guard=guard)
    return dict(value,reserve_id=identity(value))


def score(assessment, outcomes):
    """Score only late, independently acquired labels. Keep gaps as gaps."""
    from score_issued_heat import errors
    day = assessment['day']
    check(day in DAYS and assessment.get('reserve_id') ==
          identity({k:v for k,v in assessment.items() if k!='reserve_id'}) and
          assessment['schema']==SCHEMA and assessment['thermal_soc'] is None and
          all(assessment[k] is False for k in ('training_allowed','selection_allowed','automatic_actuation',
                                               'issued','physical_calibration_qualified')) and
          outcomes['day']==day and assessment['original']==outcomes['input'] and
          assessment['fit']==outcomes['fit'] and outcomes['comparison']=='unqualified',
          'invalid outcome or assessment')
    if assessment['status'] == 'unavailable':
        return dict(day=day,status='unavailable',reason=assessment['reason'])
    check(assessment['status']=='conditional' and outcomes['status']=='paired' and
          set(assessment['cases'])==set(CASES) and outcomes['trial']==assessment['evidence'] and
          all(assessment[k]==outcomes[k] for k in ('state','bundle')) and
          clock(outcomes['issue']) == clock(assessment['origin']) and
          clock(outcomes['measurement_time']) >= clock(assessment['origin']) + COUNT*HOUR, 'wrong later grid')
    results = {}
    for name, a in assessment['cases'].items():
        if 'unavailable' in a:
            continue
        results[name] = {}
        for role in ROLES:
            actual = outcomes['roles'][role]
            sampled = actual['temperature_f']
            check(len(sampled)==len(actual['support'])==len(actual['receipts'])==COUNT and
                  all((x is not None)==(status=='measured') and (x is None or ref)
                      for x,status,ref in zip(sampled,actual['support'],actual['receipts'],strict=True)),
                  'wrong observation status')
            predicted = [p[ROLES.index(role)] for p in a['hourly_air_wall_f']]
            checked = errors(sampled,predicted,role)
            if name=='glass':
                check(predicted==actual['predictions']['glass'] and checked==actual['errors']['glass'],
                      'different daylight forecast or scores')
            results[name][role]=checked
    return dict(day=day,status='conditional',reserve_id=assessment['reserve_id'],
                outcomes=identity(outcomes),results=results)


def summarize(records):
    from statistics import fmean
    from collections import Counter
    check(tuple(sorted(r['day'] for r in records)) == DAYS, 'expected all scheduled dates')
    result = dict(scheduled=len(records),qualified=False,automatic_actuation=False,coverage={},slices={},
                  missing=dict(Counter(r['reason'] for r in records if r['status']=='unavailable')))
    supported = [r['results'] for r in records if r['status']=='conditional']
    for name in CASES:
        result['coverage'][name] = sum(name in s for s in supported)
        slices = result['slices'][name] = {}
        for role in ROLES:
            pairs = [(s['glass'][role],s[name][role]) for s in supported if name in s]
            steps = [(g,x) for a,b in pairs for g,x in zip(a['hourly'],b['hourly'],strict=True)
                     if g is not None and x is not None]
            days = [(a['daily'],b['daily']) for a,b in pairs if a['daily'] and b['daily']]
            def paired(values):
                if not values:
                    return None
                baseline, trial = zip(*values)
                return dict(mean_absolute_f=fmean(map(abs,trial)),bias_f=fmean(trial),
                            improvement_f=fmean(abs(g)-abs(t) for g,t in values),
                            worst_signed_f=[min(trial),max(trial)])
            slices[role] = dict(steps=len(steps),days=len(days),hourly=paired(steps),**{
                k:paired([(a[k],b[k]) for a,b in days]) for k in ('high','low','night_low','overnight_change')})
    return result
