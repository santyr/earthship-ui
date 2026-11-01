"""Declare a fixed scoring population at actual shared weather confirmation.

No observation reads, inference or OpenHAB-emission conversion. Only points
present in the committed shared view may enter this population.
"""
from datetime import timedelta
from math import isfinite,isclose
from .codec import identity
from .state_fields import clock
from weather_learning.production_emissions import SCORE_OFFSETS
from weather_learning.production_forecast import MPH

POLICY=dict(schema='earthship-shared-weather-score-policy/v1',offset_hours=list(SCORE_OFFSETS),
            kinds=['temperature','wind'],maturity_minutes=2,issue_origin_utc_minute=30,
            population='actual_shared_hourly_points_at_predeclared_offsets',
            wind_target='hour_mean_only_not_native_instantaneous')
POLICY_ID=identity(POLICY)


def declare_shared_weather_targets(original,weather,*,confirmed_at):
    product=original['production'];emitted=clock(confirmed_at)
    decision=clock(product['decision_at'])
    if emitted<decision or emitted>=clock(weather['valid_until']):
        raise ValueError('actual unexpired shared weather confirmation required')
    rows=product['rows']
    if not isinstance(rows,list) or len(rows)>1344:raise ValueError('bounded original production rows required')
    indexed={(r['profile'],r['kind'],clock(r['at'])):r for r in rows}
    if len(indexed)!=len(rows):raise ValueError('unique original production rows required')
    first=decision.replace(minute=0,second=0,microsecond=0)+timedelta(hours=1)
    published=[];scored=[];seen=set()
    for day in weather['detail']['days']:
        for hour in day['hours']:
            at=clock(hour['at']);profile=hour.get('forecastProfile','extended')
            for kind in POLICY['kinds']:
                # A native wind point is not a measured hourly-mean target.
                actual=hour.get('tempF') if kind=='temperature' else hour.get('windMeanMph')
                if actual is None:continue
                if type(actual) not in (float,int) or not isfinite(actual):raise ValueError('finite actual published weather point required')
                row=indexed.get((profile,kind,at))
                if row is None:raise ValueError('actual shared point lacks original production row')
                prediction=row['prediction'];frame=row['forecast']
                if kind=='temperature':
                    expected=row['raw_presentation_value'] if prediction is None else prediction['point_estimate']*9/5+32
                else:
                    if prediction is None:raise ValueError('published local wind requires original mean prediction')
                    expected=prediction['point_estimate']*MPH
                if expected is None or not isclose(expected,actual,rel_tol=1e-10,abs_tol=1e-8):
                    raise ValueError('shared published point differs from original prediction')
                ref=dict(kind=kind,at=row['at'],profile=profile,row_sha256=identity(row))
                if ref['row_sha256'] in seen:raise ValueError('unique shared published point required')
                seen.add(ref['row_sha256']);published.append(ref)
                offset=1+int((at-first).total_seconds()/3600)
                if (decision.minute==POLICY['issue_origin_utc_minute'] and offset in SCORE_OFFSETS and frame is not None and emitted<at and
                    (kind=='temperature' or clock(frame['target_start'])>=emitted)):
                    scored.append(ref)
    if len(published)>1344 or len(scored)>48:raise ValueError('bounded predeclared shared score population required')
    return dict(score_policy_id=POLICY_ID,evaluation_population=POLICY['population'],
                published_rows=published,score_rows=scored)
