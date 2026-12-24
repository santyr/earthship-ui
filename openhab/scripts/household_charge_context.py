"""Charge phase, terminal direction and completion are independent evidence."""
from household.state_fields import clock,DIGEST
from math import isfinite
from itertools import groupby

def _usable(e,now):
    return isinstance(e,dict) and e.get('qualified') is True and all(k in e for k in ('observed_at','available_at','valid_until','source_ref')) and isinstance(e['source_ref'],str) and DIGEST.fullmatch(e['source_ref']) is not None and clock(e['observed_at'])<=clock(e['available_at'])<=now<clock(e['valid_until'])

def _milestone(history, target, evidence, now, supported):
    """An observation can only follow an earlier, unambiguous point of the same epoch."""
    epoch = evidence.get('hardware_epoch') if isinstance(evidence, dict) else None
    if not isinstance(epoch, str) or not 1 <= len(epoch) <= 128:
        return None
    points = []
    for row in history:
        if row.get('target') != target or not row.get('available_at'):
            continue
        available = clock(row['available_at'])
        if available > now:
            continue
        if not row.get('observed_at'):
            return None
        observed = clock(row['observed_at'])
        value = row.get('value')
        valid = (row.get('qualified') is True and row.get('hardware_epoch') == epoch
                 and observed <= available)
        if target == 'reported_soc':
            valid = valid and type(value) in (int, float) and 0 <= value <= 100
        else:
            valid = valid and isinstance(value, str) and value in supported
        points.append((observed, row['observed_at'], value if valid else None))

    previous = None
    points.sort(key=lambda point: point[:2])
    for _, group in groupby(points, key=lambda point: point[0]):
        _, stamp, value = next(group)
        if value is None or any(other != value for _, _, other in group):
            previous = None
            continue
        destination = 100 if target == 'reported_soc' else 'absorption'
        if previous is not None and previous != destination and value == destination:
            return stamp
        previous = value
    return None


def derive_charge_context(*,phase_evidence,soc_evidence,battery_power_evidence,voltage_evidence=None,completion_evidence=None,history=None,policy=None,now):
    t=clock(now);phase=phase_evidence.get('value') if _usable(phase_evidence,t) else None
    # Preserve all native mapper stages plus the original generic contexts.
    supported={'not_charging','bulk','absorption','overcharge','equalize','float',
               'no_float','constant_vi','disabled','idle','fault'}
    if phase not in supported:phase=None
    soc=soc_evidence.get('value') if _usable(soc_evidence,t) else None
    if type(soc) not in (int,float) or not isfinite(soc) or not 0<=soc<=100:soc=None
    power=battery_power_evidence.get('value') if _usable(battery_power_evidence,t) else None
    if type(power) not in (int,float) or not isfinite(power):power=None
    # Completion belongs to a specific bank; a fresh receipt from a previous
    # installation cannot establish completion for the current SoC observation.
    bank_epoch=soc_evidence.get('hardware_epoch') if _usable(soc_evidence,t) and soc is not None else None
    complete=(isinstance(bank_epoch,str) and 1<=len(bank_epoch)<=128
        and _usable(completion_evidence,t)
        and completion_evidence.get('hardware_epoch')==bank_epoch
        and completion_evidence.get('value') is True
        and completion_evidence.get('evidence_class')=='verified_completion')
    first_100 = absorption_at = None
    if history is not None:
        if (not isinstance(history, list) or len(history) > 4096
                or any(not isinstance(row, dict) for row in history)):
            raise ValueError('bounded original charge history required')
        first_100 = _milestone(history, 'reported_soc', soc_evidence, t, supported)
        absorption_at = _milestone(history, 'phase', phase_evidence, t, supported)
    return dict(reported_soc_pct=soc,phase=phase,phase_reason=None if phase else 'phase_source_unqualified',
      terminal_power_w=power,direction='unknown' if power is None else 'charging' if power>0 else 'discharging' if power<0 else 'idle',
      completion='confirmed' if complete else 'unknown',completion_eta_minutes=None,
      first_reported_100_at=first_100,absorption_transition_at=absorption_at,milestone_scope='retained_observed_transitions_only',capacity_inference='not_supported',automatic_actuation=False)
