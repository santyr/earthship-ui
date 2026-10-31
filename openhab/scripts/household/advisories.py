"""Human-only arbitration with current-alarm precedence and bounded hysteresis."""
from math import isfinite
from .state_fields import clock
from .codec import identity
SEVERITY={'unavailable':0,'on_track':1,'plan_ahead':2,'conserve':3,'cutoff_risk':4,'actual_critical':5}
def energy_outlook(points,*,measured_soc,policy,now,valid_until,previous=None,issue_id=None):
    t=clock(now);valid=clock(valid_until)>t
    minimum=None;crossing=None
    if valid:
        for p in points:
            value=p['soc_pct']
            if type(value) not in (int,float) or not isfinite(value) or not 0<=value<=100:raise ValueError('bounded forecast SoC required')
            if minimum is None or value<minimum['soc_pct']:minimum=p
            if crossing is None and value<=10:crossing=p['at']
    status='unavailable';reason='forecast_expired' if not valid else 'reserve_policy_unset'
    if minimum is not None:
        if crossing is not None:status='cutoff_risk';reason='projected_cutoff'
        elif type(policy.get('reserve_soc_pct')) in (int,float) and 10<policy['reserve_soc_pct']<=100:
            status='conserve' if minimum['soc_pct']<policy['reserve_soc_pct'] else 'plan_ahead' if type(policy.get('plan_ahead_soc_pct')) in (int,float) and minimum['soc_pct']<=policy['plan_ahead_soc_pct'] else 'on_track';reason='reserve_narrow' if status in ('conserve','plan_ahead') else 'reserve_supported'
    if measured_soc and measured_soc.get('fresh') is True and type(measured_soc.get('value')) in (float,int) and 0<=measured_soc['value']<=12:
        status='actual_critical';reason='fresh_measured_critical'
    if previous and previous['status']=='unavailable' and previous.get('last_valid_status'):
        previous={**previous,'status':previous['last_valid_status']}
    started=previous.get('improvement_started_at') if previous and status=='unavailable' else None
    issues=list(previous.get('improvement_issues',[])) if previous and status=='unavailable' else []
    if previous and previous['status']!='actual_critical' and status not in ('unavailable','actual_critical') and SEVERITY[status]<SEVERITY[previous['status']]:
        started=previous.get('improvement_started_at') or now;issues=list(previous.get('improvement_issues',[]))
        if issue_id is not None and issue_id not in issues:issues=(issues+[issue_id])[-2:]
        if len(issues)<2 or (t-clock(started)).total_seconds()<600:status=previous['status'];reason='deescalation_pending'
    return dict(status=status,reason=reason,minimum_soc_pct=None if minimum is None else minimum['soc_pct'],
      minimum_at=None if minimum is None else minimum['at'],first_cutoff_at=crossing,valid_until=valid_until,
      improvement_started_at=started,improvement_issues=issues,last_valid_status=(previous.get('last_valid_status',previous['status']) if previous else None) if status=='unavailable' else status,last_valid_issue_id=(previous.get('last_valid_issue_id') if previous else None) if status=='unavailable' else issue_id)

def coordinate_advice(*,snapshot,forecast_bundle,candidate_scenarios,capability_registry,policy,previous_report,now):
    if len(candidate_scenarios)>8:raise ValueError('bounded scenarios required')
    suggestions=[];reasons=[];selected=None
    if clock(forecast_bundle['valid_until'])<=clock(now):reasons.append('forecast_expired')
    elif not policy.get('approved'):reasons.append('pending_policy')
    else:
        eligible=[]
        for scenario in candidate_scenarios:
            constraints=scenario['constraint_results']
            required=policy.get('required_constraints',['protected_loads','manual_overrides','commissioning','safety_inputs','policy'])
            if not required or any(constraints.get(k) is not True for k in required):continue
            if any(v is not True for v in constraints.values()):continue
            actions=scenario.get('actions',[])
            if any(not capability_registry.get(a['entity_id'],{}).get('commissioned') or capability_registry[a['entity_id']].get('manual_override') or a.get('effect_qualified') is not True for a in actions):continue
            if scenario.get('bundle_id')!=forecast_bundle['bundle_id'] or scenario.get('scenario_id')!=forecast_bundle['scenario_id']:raise ValueError('scenario bundle differs')
            eligible.append(scenario)
        # Only select an explicit preference ordering. Unset priorities abstain.
        for sid in policy.get('scenario_preference',[]):
            selected=next((s for s in eligible if s['scenario_id']==sid),None)
            if selected is not None:break
        if selected is None:reasons.append('no_feasible_or_preferred_scenario')
        else:suggestions=selected.get('suggestions',[])
    storage=next((p for p in forecast_bundle['products'] if p['target']=='reported_soc'),None)
    bank=snapshot.get('operating_context',{}).get('bank_configuration',{})
    if storage is not None and bank.get('status')=='declared' and (storage['uncertainty']['assumptions'].get('bank_epoch_id')!=bank['epoch_id'] or storage['uncertainty']['assumptions'].get('nominal_bank_kwh')!=bank['nominal_bank_kwh']):
        storage=None;selected=None;suggestions=[];reasons.append('bank_configuration_changed_or_unbound')
    field=snapshot.get('fields',{}).get('energy/battery_bank/reported_soc/bms_aggregate')
    measured=None if field is None else {'value':field['value'],'fresh':field['status']=='available' and clock(field['available_at'])<=clock(now)<clock(field['valid_until']) and (clock(now)-clock(field['observed_at'])).total_seconds()<=field['max_age_seconds']}
    advice_until=forecast_bundle['valid_until'] if storage is None else min(clock(forecast_bundle['valid_until']),clock(storage['valid_until'])).isoformat()
    if policy.get('approved') and policy.get('valid_until'):advice_until=min(clock(advice_until),clock(policy['valid_until'])).isoformat()
    if measured and measured['fresh'] and measured['value'] is not None and measured['value']<=12:advice_until=min(clock(advice_until),clock(field['valid_until'])).isoformat()
    outlook=energy_outlook([] if storage is None else ([{'at':storage['origin'],'soc_pct':storage['initial_value']}] if storage['initial_value'] is not None else [])+[{'at':r['end'],'soc_pct':r['value']} for r in storage['intervals']],measured_soc=measured,policy=policy.get('energy',{}) if policy.get('approved') else {},now=now,valid_until=advice_until,previous=None if previous_report is None else previous_report.get('outlook'),issue_id=identity({'origin':forecast_bundle['origin'],'input_snapshot_id':forecast_bundle['input_snapshot_id']}))
    if policy.get('approved') and not suggestions and outlook['status'] in ('cutoff_risk','conserve','plan_ahead'):
        suggestions=[{'text':'Plan discretionary electricity use around the predicted battery low.','domains':['energy']}]
    body=dict(schema='earthship-household-advisory/v1',evaluated_at=now,policy_id=policy.get('policy_id',identity(policy)),bundle_id=forecast_bundle['bundle_id'],input_snapshot_id=forecast_bundle['input_snapshot_id'],
      scenario_id=None if selected is None else selected['scenario_id'],outlook=outlook,suggestions=suggestions,reasons=reasons,
      valid_until=advice_until,automatic_actuation=False)
    return {**body,'advisory_id':identity(body)}
