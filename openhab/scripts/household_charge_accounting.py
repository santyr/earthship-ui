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


def reconcile_charge_window(*,ordered_power_intervals,charge_milestones,coverage_policy):
    """Account only qualified interval means within an explicit observed window.

    Point samples cannot be promoted to interval means by this function. A caller
    must retain the original interval source and its actual availability.
    """
    from household.state_fields import DIGEST
    required={'schema','start','end','known_at','maximum_interval_seconds','terminal_epoch'}
    if (not isinstance(coverage_policy,dict) or set(coverage_policy)!=required or
        coverage_policy['schema']!='earthship-terminal-window-policy/v1'):
        raise ValueError('explicit terminal window policy required')
    p=coverage_policy;start,end,known=map(clock,(p['start'],p['end'],p['known_at']))
    maximum=p['maximum_interval_seconds'];epoch=p['terminal_epoch']
    if (start>=end or end>known or type(maximum) not in (float,int) or not isfinite(maximum) or
        not 0<maximum<=3600 or not isinstance(epoch,str) or not 1<=len(epoch)<=128):
        raise ValueError('bounded mature terminal window and explicit epoch required')
    if not isinstance(ordered_power_intervals,list) or len(ordered_power_intervals)>4096:
        raise ValueError('bounded original intervals required')
    if not isinstance(charge_milestones,list) or len(charge_milestones)>256:
        raise ValueError('bounded original milestones required')
    valid=[];excluded=[];previous=None;cursor=start;gaps=[];sources=[]
    for index,row in enumerate(ordered_power_intervals):
        if not isinstance(row,dict):raise ValueError('original terminal interval required')
        a,b=clock(row['start']),clock(row['end']);power=row['power_w']
        if a>=b or previous is not None and a<previous or type(power) not in (int,float) or not isfinite(power):
            raise ValueError('ordered finite terminal intervals required')
        previous=b
        reason=None
        if a<start or b>end:reason='outside_requested_window'
        elif row.get('evidence_class')!='qualified_terminal_interval_mean':reason='interval_mean_not_qualified'
        elif row.get('terminal_epoch')!=epoch:reason='terminal_epoch_mismatch'
        elif not isinstance(row.get('source_ref'),str) or not DIGEST.fullmatch(row['source_ref']):reason='original_interval_source_missing'
        elif clock(row['available_at'])>known:reason='not_available_at_cutoff'
        elif (b-a).total_seconds()>maximum:reason='interval_exceeds_coverage_bound'
        elif clock(row['available_at'])<b:reason='interval_available_before_end'
        if reason:
            excluded.append(dict(index=index,reason=reason));continue
        if a>cursor:gaps.append([cursor.isoformat(),a.isoformat()])
        cursor=b;valid.append(dict(start=a.isoformat(),end=b.isoformat(),power_w=power));sources.append(row['source_ref'])
    if cursor<end:gaps.append([cursor.isoformat(),end.isoformat()])
    totals=reconcile_charge_episode(ordered_power_intervals=valid,charge_milestones=[],coverage_policy={})
    # Milestones are retained as original references only, never evidence of
    # charge completion, action effects or recoverable battery capacity.
    if any(not isinstance(ref,str) or not DIGEST.fullmatch(ref) for ref in charge_milestones):
        raise ValueError('original milestone identities required')
    return dict(schema='earthship-terminal-charge-window/v1',start=p['start'],end=p['end'],known_at=p['known_at'],
                terminal_charge_kwh=totals['terminal_charge_kwh'] if valid else None,terminal_discharge_kwh=totals['terminal_discharge_kwh'] if valid else None,
                energy_scope='qualified_intervals_only_not_full_window_when_censored',
                coverage='complete_qualified_intervals' if not gaps else 'censored',gaps=gaps,excluded=excluded,
                supported_intervals=len(valid),source_refs=sources,milestone_refs=list(charge_milestones),
                terminal_epoch=epoch,recoverable_storage_kwh=None,capacity_qualified=False,completion='unknown',automatic_actuation=False)
