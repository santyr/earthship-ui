"""Charge phase, terminal direction and completion are independent evidence."""
from household.state_fields import clock,DIGEST
from math import isfinite

def _usable(e,now):
    return isinstance(e,dict) and e.get('qualified') is True and all(k in e for k in ('observed_at','available_at','valid_until','source_ref')) and isinstance(e['source_ref'],str) and DIGEST.fullmatch(e['source_ref']) is not None and clock(e['observed_at'])<=clock(e['available_at'])<=now<clock(e['valid_until'])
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
    first_100=None;absorption_at=None;previous_soc=None;previous_phase=None
    if history is not None:
        if not isinstance(history,list) or len(history)>4096:raise ValueError('bounded original charge history required')
        rows=sorted((r for r in history if r.get('available_at') and clock(r['available_at'])<=t and r.get('observed_at') and clock(r['observed_at'])<=t),key=lambda r:clock(r['observed_at']))
        for row in rows:
            expected_epoch=(soc_evidence if row.get('target')=='reported_soc' else phase_evidence).get('hardware_epoch')
            if row.get('target') not in ('reported_soc','phase'):continue
            if row.get('qualified') is not True or expected_epoch is None or row.get('hardware_epoch')!=expected_epoch:
                if row['target']=='reported_soc':previous_soc=None
                else:previous_phase=None
                continue
            if row.get('target')=='reported_soc':
                if type(row.get('value')) in (int,float) and 0<=row['value']<=100:
                    if first_100 is None and row['value']==100 and previous_soc is not None and previous_soc<100:first_100=row['observed_at']
                    previous_soc=row['value']
                else:previous_soc=None
            elif row.get('target')=='phase':
                if row.get('value')=='absorption' and previous_phase is not None and previous_phase!='absorption' and absorption_at is None:absorption_at=row['observed_at']
                previous_phase=row.get('value') if row.get('value') in supported else None
    return dict(reported_soc_pct=soc,phase=phase,phase_reason=None if phase else 'phase_source_unqualified',
      terminal_power_w=power,direction='unknown' if power is None else 'charging' if power>0 else 'discharging' if power<0 else 'idle',
      completion='confirmed' if complete else 'unknown',completion_eta_minutes=None,
      first_reported_100_at=first_100,absorption_transition_at=absorption_at,milestone_scope='retained_observed_transitions_only',capacity_inference='not_supported',automatic_actuation=False)
