"""Public aggregate for the separately sampled confirmed shared population."""
from datetime import timedelta
from math import fsum
from zoneinfo import ZoneInfo
from .codec import canonical,identity
from .state_fields import clock
from .shared_energy_origin import POPULATION
from .shared_energy_outcomes import validate_shared_score
from household.battery_outcomes import HORIZONS
from household_calibrated_outcomes import FLAGS,SOC_MODELS

SCHEMA='earthship-household-calibrated-energy-performance/v4'
POLICY='first_confirmed_independent_origin_per_utc_hour/v1'


def performance(rows,*,source,read_score,generated_at,guard):
    """Include mature indexed origins in coverage, even before labels arrive."""
    now=clock(generated_at.isoformat());origin=source['origin'];cohort=origin['cohort_id']
    if source['forecast_population']!=POPULATION or clock(origin['issued_at'])>now:
        raise ValueError('original shared report population required')
    accepted=[];seen=set();versions=set();values={str(h):{'soc':[],'load':[]} for h in HORIZONS}
    for i,row in enumerate(rows):
        guard()
        if i>=512:raise ValueError('bounded shared report origins required')
        if row['cohort_id']!=cohort:continue
        issue=clock(row['issued_at'])
        if not now-timedelta(days=7)<=issue<=now:raise ValueError('current shared report window required')
        hour=issue.replace(minute=0,second=0,microsecond=0)
        if hour in seen:raise ValueError('one shared sampled origin per UTC hour required')
        seen.add(hour);accepted.append(issue)
        if row['score_file_sha256'] is None:continue
        score=validate_shared_score(read_score(row));s=score['inputs']['forecast_origin']
        if (s['origin_id']!=row['origin_id'] or s['state_id']!=row['state_id'] or s['origin']['cohort_id']!=cohort or
                s['origin']['issued_at']!=row['issued_at'] or clock(score['inputs']['assessed_at'])>now):
            raise ValueError('same original indexed shared score required')
        model=s['origin']['load_model_sha256']
        if model is not None:versions.add(model)
        for h in HORIZONS:
            if now<issue+timedelta(hours=h,minutes=5):continue
            for name in ('soc','load'):
                metric=score['output']['by_horizon'][str(h)][name]
                if metric['status']=='scored':values[str(h)][name].append(metric)
    result={}
    for h in HORIZONS:
        attempted=sum(now>=issue+timedelta(hours=h,minutes=5) for issue in accepted)
        soc=values[str(h)]['soc'];load=values[str(h)]['load']
        current=[r for r in load if r['absolute_errors_kwh']['current_ac'] is not None]
        def mean(items,key,model):return None if not items else fsum(r[key][model] for r in items)/len(items)
        result[str(h)]=dict(soc=dict(attempted_count=attempted,count=len(soc),mae_soc_pct={m:mean(soc,'absolute_errors_soc_pct',m) for m in SOC_MODELS}),
            load=dict(attempted_count=attempted,count=len(load),current_count=len(current),
                mae_kwh=dict(learned_ac=mean(load,'absolute_errors_kwh','learned_ac'),current_ac=mean(current,'absolute_errors_kwh','current_ac'))))
    report=dict(schema=SCHEMA,forecast_population=POPULATION,sampling_policy=POLICY,
        generated_at=now.isoformat(),valid_until=(now+timedelta(hours=1)).isoformat(),cohort_id=cohort,
        calibration_model_sha256=origin['calibration_model_sha256'],model_version_count=len(versions),
        independent_origin_days=len({at.astimezone(ZoneInfo('America/Denver')).date() for at in accepted}),
        first_issue=min(accepted).isoformat() if accepted else None,last_issue=max(accepted).isoformat() if accepted else None,
        by_horizon=result,**FLAGS)
    report['view_sha256']=identity(report)
    if len(canonical(report))>32768:raise ValueError('bounded public shared performance required')
    return report
