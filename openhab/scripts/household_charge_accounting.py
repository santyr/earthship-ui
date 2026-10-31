"""Integrate signed terminal intervals without inferring recoverable capacity."""
from math import isfinite
from household.state_fields import clock

def reconcile_charge_episode(*,ordered_power_intervals,charge_milestones,coverage_policy):
    if not isinstance(ordered_power_intervals,list) or len(ordered_power_intervals)>4096:raise ValueError('bounded original intervals required')
    charge=discharge=0.;previous=None;gaps=[]
    for row in ordered_power_intervals:
        a,b=clock(row['start']),clock(row['end']);p=row['power_w']
        if a>=b or previous is not None and a<previous or type(p) not in (int,float) or not isfinite(p):raise ValueError('ordered finite terminal power required')
        if previous is not None and a>previous:gaps.append([previous.isoformat(),a.isoformat()])
        e=p*(b-a).total_seconds()/3600000
        charge+=max(0,e);discharge+=max(0,-e);previous=b
    return dict(terminal_charge_kwh=charge,terminal_discharge_kwh=discharge,recoverable_storage_kwh=None,
      coverage='gapped' if gaps else 'observed_intervals_only',gaps=gaps,milestones=charge_milestones,capacity_qualified=False)
