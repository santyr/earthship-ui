"""Conditional multiday projection without changing the admitted 24-hour kernel.

This extends an original profile, not its admission, availability or skill claim.
The extension's runtime belongs to the separate multiday candidate receipt.
"""
from datetime import timedelta
from math import fsum
from household_ac_load_model import project_load as project_original_load,replay_profile,RULE,_zone
from household.codec import canonical,loads,identity
from household.control_contracts import instant
from household.evidence import utc


def project_load(model,*,origin,now,horizon_hours=24):
    if type(horizon_hours) is not int or horizon_hours not in (24,72):
        raise ValueError('supported explicit elapsed-hour load horizon required')
    if horizon_hours==24:return project_original_load(model,origin=origin,now=now)
    model=replay_profile(model);origin,now=utc(origin),utc(now);inputs=model['inputs'];zone=_zone(inputs['timezone'])
    if not origin<=now<=origin+timedelta(seconds=120):raise ValueError('original bounded load issue clock required')
    reason=None
    if origin<instant(inputs['trained_at']):reason='load_model_not_available_at_issue'
    elif model['status']!='profiled':reason='load_model_support_unavailable'
    elif origin>=instant(model['valid_until']):reason='load_model_expired'
    out=dict(schema='earthship-ac-load-forecast/v2',model_rule=RULE,status='unavailable',reason=reason,
        origin=origin.isoformat(),assessed_at=now.isoformat(),model_sha256=model['model_sha256'],trained_through=model['latest_qualified_hour_end'],training_cutoff=inputs['training_end'],
        model_valid_until=model['valid_until'],horizon_hours=72,trajectory=[],total_ac_kwh=None,
        target='inverter_AC_output_energy',load_assumption='hourly_mean_held_within_each_elapsed_forecast_hour',
        prediction_intervals=None,physical_calibration_qualified=False,automatic_actuation=False,
        horizon_qualification='conditional_unvalidated_multiday_profile')
    if reason is None:
        points=[]
        for hour in range(72):
            start=origin+timedelta(hours=hour);stop=start+timedelta(hours=1);at=start;energy=0.;days=[];low=high=0.
            while at<stop:
                boundary=min(stop,at.replace(minute=0,second=0,microsecond=0)+timedelta(hours=1));bucket=model['hours'][str(at.astimezone(zone).hour)]
                fraction=(boundary-at).total_seconds()/3600000
                energy+=bucket['median_ac_w']*fraction;low+=bucket['training_min_ac_w']*fraction;high+=bucket['training_max_ac_w']*fraction
                days.append(bucket['origin_days']);at=boundary
            points.append(dict(at=stop.isoformat(),mean_ac_w=energy*1000,ac_kwh=energy,
                minimum_support_days=min(days),training_spread_mean_w=[low*1000,high*1000]))
        out.update(status='projected',trajectory=points,total_ac_kwh=fsum(row['ac_kwh'] for row in points))
    out['forecast_sha256']=identity(out);return loads(canonical(out))
