"""Charge phase, terminal direction and completion are independent evidence."""
from household.state_fields import clock,DIGEST
from math import isfinite
from itertools import groupby

def _usable(e,now):
    return isinstance(e,dict) and e.get('qualified') is True and all(k in e for k in ('observed_at','available_at','valid_until','source_ref')) and isinstance(e['source_ref'],str) and DIGEST.fullmatch(e['source_ref']) is not None and clock(e['observed_at'])<=clock(e['available_at'])<=now<clock(e['valid_until'])
def _first_transition(rows, target, epoch, valid, reached):
    if not isinstance(epoch,str) or not 1 <= len(epoch) <= 128:
        return None
    previous = None
    stream = (r for r in rows if r.get('target') == target)
    for observed, group in groupby(stream, key=lambda r:clock(r['observed_at'])):
        simultaneous = list(group)
        value = simultaneous[0].get('value')
        if any(r.get('qualified') is not True or r.get('hardware_epoch') != epoch
               or observed > clock(r['available_at']) or not valid(r.get('value'))
               or r['value'] != value for r in simultaneous):
            previous = None
            continue
        if previous is not None and reached(value) and not reached(previous):
            return min(r['observed_at'] for r in simultaneous)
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
    first_100=None;absorption_at=None
    if history is not None:
        if not isinstance(history,list) or len(history)>4096:raise ValueError('bounded original charge history required')
        rows=sorted((r for r in history if r.get('available_at') and clock(r['available_at'])<=t and r.get('observed_at') and clock(r['observed_at'])<=t),key=lambda r:clock(r['observed_at']))
        phase_epoch = phase_evidence.get('hardware_epoch') if phase is not None else None
        first_100 = _first_transition(rows,'reported_soc',bank_epoch,
            lambda v:type(v) in (int,float) and 0<=v<=100, lambda v:v==100)
        absorption_at = _first_transition(rows,'phase',phase_epoch,
            lambda v:isinstance(v,str) and v in supported, lambda v:v=='absorption')
    return dict(reported_soc_pct=soc,phase=phase,phase_reason=None if phase else 'phase_source_unqualified',
      terminal_power_w=power,direction='unknown' if power is None else 'charging' if power>0 else 'discharging' if power<0 else 'idle',
      completion='confirmed' if complete else 'unknown',completion_eta_minutes=None,
      first_reported_100_at=first_100,absorption_transition_at=absorption_at,milestone_scope='retained_observed_transitions_only',capacity_inference='not_supported',automatic_actuation=False)
