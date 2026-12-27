"""Integrate signed terminal intervals without inferring recoverable capacity."""
from math import isfinite
from household.state_fields import clock

def reconcile_charge_episode(*,ordered_power_intervals,charge_milestones,coverage_policy):
    if coverage_policy == {}:
        return _observed_episode(ordered_power_intervals, charge_milestones)
    return reconcile_charge_window(ordered_power_intervals=ordered_power_intervals,
                                   charge_milestones=charge_milestones,
                                   coverage_policy=coverage_policy)


def _observed_episode(ordered_power_intervals, charge_milestones):
    if not isinstance(ordered_power_intervals,list) or len(ordered_power_intervals)>4096:raise ValueError('bounded original intervals required')
    if not ordered_power_intervals:
        return dict(terminal_charge_kwh=None,terminal_discharge_kwh=None,recoverable_storage_kwh=None,
                    coverage='no_observed_intervals',gaps=[],milestones=charge_milestones,capacity_qualified=False)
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
    totals=_observed_episode(valid, [])
    # Milestones are retained as original references only, never evidence of
    # charge completion, action effects or recoverable battery capacity.
    if any(not isinstance(ref,str) or not DIGEST.fullmatch(ref) for ref in charge_milestones):
        raise ValueError('original milestone identities required')
    return dict(schema='earthship-terminal-charge-window/v1',start=p['start'],end=p['end'],known_at=p['known_at'],
                terminal_charge_kwh=totals['terminal_charge_kwh'],terminal_discharge_kwh=totals['terminal_discharge_kwh'],
                energy_scope='qualified_intervals_only_not_full_window_when_censored',
                coverage='complete_qualified_intervals' if not gaps else 'censored',gaps=gaps,excluded=excluded,
                supported_intervals=len(valid),source_refs=sources,milestone_refs=list(charge_milestones),
                terminal_epoch=epoch,recoverable_storage_kwh=None,capacity_qualified=False,completion='unknown',automatic_actuation=False)


def reconcile_charge_receipts(*,observations,start,end,known_at,cutover,terminal_epoch):
    """Reuse the existing qualified held-power interval authority, without I/O.

    These are evidence-bounded held readings, not measured interval means.
    Their expiry, invalidation and sequence-gap rules belong to Solar_PV.
    """
    from hashlib import sha256
    from earthship_energy.power_evidence import parse_power_evidence,build_power_intervals
    from earthship_energy.power_intervals import account_power_intervals
    from household.codec import identity
    a,b,known,floor=map(clock,(start,end,known_at,cutover))
    if a>=b or b>known or not isinstance(terminal_epoch,str) or not terminal_epoch:
        raise ValueError('mature window and original terminal stream epoch required')
    if not isinstance(observations,list) or len(observations)>4096:
        raise ValueError('bounded original receipt window required')
    rows=[];refs=[];late=0
    for row in observations:
        if not isinstance(row,dict) or set(row)!={'persisted_at','raw'} or not isinstance(row['raw'],str) or len(row['raw'].encode())>4096:
            raise ValueError('original bounded power receipts required')
        persisted=clock(row['persisted_at'])
        if persisted>known:late+=1;continue
        rows.append((persisted,row['raw']));refs.append(sha256(row['raw'].encode()).hexdigest())

    # The interval builder ends prior support at a new recording, even
    # when the old reading would otherwise remain valid. A replacement
    # can only contribute from its persistence time onward.
    from bisect import bisect_right
    transitions = []
    def track_stream(raw, persisted):
        record = parse_power_evidence(raw, persisted)
        if record is not None and (not transitions or transitions[-1][1] != record.stream_epoch):
            transitions.append((persisted, record.stream_epoch))
        return record

    intervals = build_power_intervals(rows, 'battery.dc_power_w', a, b,
                                      cutover=floor, parser=track_stream)
    def wrong_stream(interval):
        index = bisect_right(transitions, interval.start, key=lambda change: change[0]) - 1
        return index < 0 or transitions[index][1] != terminal_epoch

    mismatch = any(wrong_stream(interval) for interval in intervals)
    accounting=account_power_intervals(intervals,window_start=a,window_end=b)
    supported=accounting.covered_seconds>0 and not mismatch
    result=dict(schema='earthship-terminal-receipt-accounting/v1',start=start,end=end,known_at=known_at,cutover=cutover,
                terminal_epoch=terminal_epoch,receipt_window_id=identity(observations),source_refs=refs,
                available_receipts=len(rows),late_receipts_excluded=late,
                interval_semantics='qualified_evidence_bounded_held_power_not_measured_interval_mean',
                terminal_sign_convention='positive_charge_negative_discharge',
                coverage='censored_epoch_mismatch' if mismatch else 'complete' if accounting.coverage==1 else 'censored',
                terminal_charge_kwh=accounting.positive_kwh if supported else None,
                terminal_discharge_kwh=accounting.negative_kwh if supported else None,
                covered_seconds=accounting.covered_seconds if not mismatch else 0,
                missing_seconds=accounting.missing_seconds if not mismatch else accounting.window_seconds,
                energy_scope='supported_intervals_only_not_full_window_when_censored',
                recoverable_storage_kwh=None,capacity_qualified=False,completion='unknown',automatic_actuation=False)

    from pathlib import Path
    import earthship_energy.power_evidence as evidence_runtime
    import earthship_energy.power_intervals as interval_runtime
    result['source_runtime_manifest']={name:sha256(Path(path).read_bytes()).hexdigest() for name,path in
        [('household_charge_accounting.py',__file__),('power_evidence.py',evidence_runtime.__file__),('power_intervals.py',interval_runtime.__file__)]}
    result['report_id']=identity(result)
    return result
