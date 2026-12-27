"""Human-only arbitration with current-alarm precedence and bounded hysteresis."""
from math import isfinite
from .state_fields import clock
from .codec import identity,canonical,loads
# Immutable release choice. Historical reports carry their exact module hash.
# The withdrawal companion retains conflict checks and restores the earlier
# critical report deadline. The independent alarm and source validity are unchanged.
INCLUSIVE_AGE_DEADLINE = True
EXPLAIN_THERMAL_TRANSITIONS = True

MANDATORY_CONSTRAINTS={'protected_loads','manual_overrides','commissioning','safety_inputs','policy'}
SEVERITY={'unavailable':0,'on_track':1,'plan_ahead':2,'conserve':3,'cutoff_risk':4,'actual_critical':5}
def energy_outlook(points,*,measured_soc,policy,now,valid_until,previous=None,issue_id=None,_replay_v1=False):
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
    # A completed reduction keeps its evidence for inspection. Only an
    # uninterrupted pending reduction can spend that time on a later issue.
    # Keep the last severity through gaps, never the elapsed improvement.
    if previous and not _replay_v1:
        pending = previous.get('reason', 'deescalation_pending') == 'deescalation_pending'
        expired = previous.get('valid_until') and clock(previous['valid_until']) <= t
        if not pending or expired or status == 'unavailable' or previous['status'] == 'unavailable':
            previous = {**previous, 'improvement_started_at': None, 'improvement_issues': []}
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

def _storage_selection(bundle, now):
    """Only the unique nominal battery forecast can support a reserve claim."""
    rows = [product for product in bundle['products'] if product['target']=='reported_soc']
    if not rows:
        return None, None
    if len(rows)!=1:
        return None, 'ambiguous_storage_forecast'
    product = rows[0]
    expected = dict(entity_id='battery_bank', physical_scope='nominal_storage',
                    unit='percent', temporal_kind='point')
    if any(product.get(key)!=value for key,value in expected.items()):
        return None, 'storage_scope_mismatch'
    if product.get('quality') not in ('conditional','qualified'):
        return None, 'storage_forecast_unavailable'
    if not clock(product['available_at']) <= clock(now) < clock(product['valid_until']):
        return None, 'storage_forecast_outside_window'
    return product, None


def _action_eligible(action, registry, policy, *, historical, legacy_protection):
    if not isinstance(action, dict) or action.get('effect_qualified') is not True:
        return False
    entity = action.get('entity_id')
    if not historical and (not isinstance(entity, str) or not entity):
        return False
    if not isinstance(registry, dict):
        return False
    capability = registry.get(entity)
    return (isinstance(capability, dict) and capability.get('commissioned') is True
            and capability.get('manual_override') is False and capability.get('protected') is False
            and (not (historical or legacy_protection) or entity not in policy.get('protected_entities', [])))


def _joint_result_available(scenario, actions):
    # Individual qualifications do not establish how a combined schedule
    # behaves. Keep measured zero distinct from an absent or failed model.
    if 'joint_effect' not in scenario:
        return len(actions) == 1
    effect = scenario['joint_effect']
    if not isinstance(effect, dict) or effect.get('status') != 'available':
        return False
    value = effect.get('value')
    if isinstance(value, dict):
        if value.get('status', 'available') != 'available':
            return False
        value = value.get('value')
    return type(value) is int or (type(value) is float and isfinite(value))


def _candidate_deadline(scenario, actions, registry, snapshot, now, policy, *, exact_names):
    """Check current evidence separately from the forecast's original snapshot."""
    from .advice.policy import protected_entity_keys
    from .state_fields import DIGEST

    current = snapshot.get('snapshot_id')
    if not isinstance(current, str) or not DIGEST.fullmatch(current):
        return None
    if not actions or scenario.get('unavailable_effects', []) != []:
        return None
    # Only closed human-facing suggestions may leave this coordinator.
    suggestions = scenario.get('suggestions')
    if not isinstance(suggestions, list) or not 1 <= len(suggestions) <= 8:
        return None
    for item in suggestions:
        if not isinstance(item, dict) or set(item) != {'text', 'domains'}:
            return None
        text, domains = item['text'], item['domains']
        if not isinstance(text, str) or len(text) > 512 or not text.strip():
            return None
        if (not isinstance(domains, list) or not 1 <= len(domains) <= 4
                or any(d not in ('energy', 'thermal', 'ventilation', 'shades') for d in domains)):
            return None
    if 'joint_effect' in scenario:
        effect = scenario['joint_effect']
        if not isinstance(effect, dict) or effect.get('status') != 'available' or effect.get('value') is None:
            return None
    t = clock(now)
    windows = {}
    try:
        if exact_names:
            from .advice.policy import EXCLUDED
            protected = EXCLUDED
        else:
            protected = protected_entity_keys(policy.get('protected_entities', []))
        deadline = clock(scenario.get('valid_until'))
        if not clock(scenario.get('available_at')) <= t < deadline:
            return None
        for action in actions:
            entity = action['entity_id']
            capability = registry[entity]
            key = entity if exact_names else entity.casefold()
            if (key in protected or (not exact_names and entity.strip() != entity)
                    or capability.get('status') != 'available'
                    or capability.get('snapshot_id') != current
                    or capability.get('safety_inputs_complete') is not True):
                return None
            until = clock(capability.get('valid_until'))
            if not clock(capability.get('available_at')) <= t < until:
                return None
            deadline = min(deadline, until)
            # An untimed prescription cannot be ordered against another.
            occupied = windows.setdefault(key, [])
            if 'start' not in action and 'end' not in action:
                if occupied:
                    return None
                occupied.append(None)
                continue
            start, end = clock(action.get('start')), clock(action.get('end'))
            if None in occupied or start >= end or end <= t:
                return None
            deadline = min(deadline, end)
            if any(start < right and left < end for left, right in occupied):
                return None
            occupied.append((start, end))
    except (ValueError, OverflowError):
        return None
    return deadline


def coordinate_advice(*,snapshot,forecast_bundle,candidate_scenarios,capability_registry,policy,previous_report,now,baseline_thermal_enabled=True,forecast_snapshot=None,_replay_v1=False,_replay_v2=False,_replay_v3=False,_replay_unbound=False,_replay_exact_names=False,_replay_individual_effects=False,_inclusive_age=INCLUSIVE_AGE_DEADLINE,_explain_thermal=EXPLAIN_THERMAL_TRANSITIONS):
    if type(baseline_thermal_enabled) is not bool:raise ValueError('explicit baseline advice selection required')
    if not isinstance(candidate_scenarios,list) or len(candidate_scenarios)>8:raise ValueError('bounded scenarios required')
    policy_active=policy.get('approved') is True and (not policy.get('valid_until') or clock(now)<clock(policy['valid_until']))
    extra=policy.get('required_constraints',[])
    if not isinstance(extra,list) or len(extra)>32 or any(not isinstance(k,str) for k in extra):raise ValueError('bounded additional constraints required')
    required=MANDATORY_CONSTRAINTS|set(extra)
    suggestions=[];reasons=[];selected=None
    selected_deadline = None
    if clock(forecast_bundle['valid_until'])<=clock(now):reasons.append('forecast_expired')
    elif not policy_active:reasons.append('pending_policy')
    else:
        # Replay preserves the scenario semantics of the exact archived runtime.
        historical = _replay_v1 or _replay_v2 or _replay_v3
        eligible=[]
        for scenario in candidate_scenarios:
            if not isinstance(scenario, dict):
                continue
            constraints=scenario.get('constraint_results')
            if not isinstance(constraints,dict) or any(constraints.get(k) is not True for k in required):continue
            if any(v is not True for v in constraints.values()):continue
            actions=scenario.get('actions', [] if historical else None)
            if not isinstance(actions,list) or len(actions)>32:continue
            if not all(_action_eligible(a, capability_registry, policy, historical=historical, legacy_protection=(_replay_unbound or _replay_exact_names))
                       for a in actions):
                continue
            deadline = None
            if not historical and not _replay_unbound:
                if not (_replay_exact_names or _replay_individual_effects) and actions and not _joint_result_available(scenario, actions):
                    if 'joint_effect_unqualified' not in reasons:
                        reasons.append('joint_effect_unqualified')
                    continue
                deadline = _candidate_deadline(scenario, actions, capability_registry, snapshot, now, policy, exact_names=_replay_exact_names)
                if deadline is None:
                    continue
            elif scenario.get('available_at') is None or scenario.get('valid_until') is None or not clock(scenario['available_at'])<=clock(now)<clock(scenario['valid_until']):continue
            if scenario.get('input_snapshot_id')!=forecast_bundle['input_snapshot_id']:raise ValueError('scenario original snapshot differs')
            if scenario.get('bundle_id')!=forecast_bundle['bundle_id'] or scenario.get('scenario_id')!=forecast_bundle['scenario_id']:raise ValueError('scenario bundle differs')
            eligible.append((scenario, deadline))
        # Only select an explicit preference ordering. Unset priorities abstain.
        for sid in policy.get('scenario_preference',[]):
            matches = [row for row in eligible if row[0]['scenario_id'] == sid]
            if matches:
                if not historical and any(s != matches[0] for s in matches[1:]):
                    reasons.append('conflicting_scenario_definitions')
                else:
                    selected, selected_deadline = matches[0]
                break
        if selected is None:reasons.append('no_feasible_or_preferred_scenario')
        else:suggestions=loads(canonical({'suggestions':selected.get('suggestions',[])}))['suggestions']
    if _replay_v1 or _replay_v2:
        storage=next((p for p in forecast_bundle['products'] if p['target']=='reported_soc'),None)
    else:
        storage, unavailable = _storage_selection(forecast_bundle, now)
        if unavailable:
            selected=None
            suggestions=[]
            reasons.append(unavailable)
    bank=snapshot.get('operating_context',{}).get('bank_configuration',{})
    if storage is not None and bank.get('status')=='declared' and (storage['uncertainty']['assumptions'].get('bank_epoch_id')!=bank['epoch_id'] or storage['uncertainty']['assumptions'].get('nominal_bank_kwh')!=bank['nominal_bank_kwh']):
        storage=None;selected=None;suggestions=[];reasons.append('bank_configuration_changed_or_unbound')
    field=snapshot.get('fields',{}).get('energy/battery_bank/reported_soc/bms_aggregate')
    measured=None if field is None else {'value':field['value'],'fresh':field['status']=='available' and clock(field['available_at'])<=clock(now)<clock(field['valid_until']) and (clock(now)-clock(field['observed_at'])).total_seconds()<=field['max_age_seconds']}
    advice_until=forecast_bundle['valid_until'] if storage is None else min(clock(forecast_bundle['valid_until']),clock(storage['valid_until'])).isoformat()
    if selected is not None:
        deadline = selected_deadline or clock(selected['valid_until'])
        advice_until = min(clock(advice_until), deadline).isoformat()
    if policy_active and policy.get('valid_until'):advice_until=min(clock(advice_until),clock(policy['valid_until'])).isoformat()
    if measured and measured['fresh'] and measured['value'] is not None and measured['value']<=12:
        until = min(clock(advice_until),clock(field['valid_until']))
        if not (_replay_v1 or _replay_v2):
            from datetime import timedelta
            # Native age is inclusive. The published deadline is exclusive.
            # Preserve the previous spelling and bound for archived replay.
            age_limit = clock(field['observed_at']) + timedelta(seconds=field['max_age_seconds'])
            if not _replay_v3 and _inclusive_age:
                age_limit += timedelta(microseconds=1)
            until = min(until, age_limit)
        advice_until = until.isoformat()
    thermal_comparison=None
    actual_critical=measured is not None and measured['fresh'] and type(measured['value']) in (int,float) and measured['value']<=12
    if not baseline_thermal_enabled and isinstance(policy.get('existing_thermal_preferences'),dict) and policy['existing_thermal_preferences'].get('enabled') is True:
        reasons.append('thermal_baseline_disabled')
    if baseline_thermal_enabled and selected is None and not actual_critical and isinstance(policy.get('existing_thermal_preferences'),dict):
        from .state_scenarios import retained_thermal_baseline
        comparison=retained_thermal_baseline(snapshot=snapshot,forecast_bundle=forecast_bundle,policy=policy,now=now,forecast_snapshot=forecast_snapshot)
        if comparison['status']=='available':
            thermal_comparison=comparison
            advice_until=min(clock(advice_until),clock(comparison['valid_until'])).isoformat()
            reasons=['pending_energy_policy' if r=='pending_policy' else r for r in reasons]
            reasons.extend(['retained_baseline_comfort_comparison','thermal_action_effects_unqualified'])
        elif (_explain_thermal and policy['existing_thermal_preferences'].get('enabled') is True
              and comparison['reason'] in ('thermal_forecast_configuration_changed',
                                           'thermal_forecast_sensor_identity_changed')):
            reasons.append(comparison['reason'])
    # A delivery's timestamp spelling must not create an independent issue.
    # Version history conservatively: old opaque IDs cannot prove distinct UTC
    # issues under this rule, so retain severity but restart pending improvement.
    issue_prefix='forecast_issue_utc_v1:'
    issue_id=issue_prefix+identity({'origin':clock(forecast_bundle['origin']).isoformat(),'input_snapshot_id':forecast_bundle['input_snapshot_id']})
    previous_outlook=None if previous_report is None else previous_report.get('outlook')
    if previous_outlook is not None:
        prior_issues=previous_outlook.get('improvement_issues',[])
        if any(not isinstance(v,str) or not v.startswith(issue_prefix) for v in prior_issues) or previous_outlook.get('improvement_started_at') and not prior_issues:
            previous_outlook={**previous_outlook,'improvement_started_at':None,'improvement_issues':[]}
    outlook=energy_outlook([] if storage is None else ([{'at':storage['origin'],'soc_pct':storage['initial_value']}] if storage['initial_value'] is not None else [])+[{'at':r['end'],'soc_pct':r['value']} for r in storage['intervals']],measured_soc=measured,policy=policy.get('energy',{}) if policy_active else {},now=now,valid_until=advice_until,previous=previous_outlook,issue_id=issue_id,_replay_v1=_replay_v1)
    if outlook['status']=='actual_critical':
        selected=None;suggestions=[];reasons.append('fresh_measured_critical_precedes_scenarios')
        if clock(now)<clock(advice_until):suggestions=[{'text':'Battery charge is critically low; preserve essential loads and defer discretionary use.','domains':['energy']}]
    if policy_active and not suggestions and outlook['status'] in ('cutoff_risk','conserve','plan_ahead'):
        suggestions=[{'text':'Plan discretionary electricity use around the predicted battery low.','domains':['energy']}]
    if thermal_comparison is not None and outlook['status']!='actual_critical':
        suggestions.extend(thermal_comparison['suggestions'])
    body=dict(schema='earthship-household-advisory/v1',evaluated_at=now,policy_id=policy.get('policy_id',identity(policy)),bundle_id=forecast_bundle['bundle_id'],input_snapshot_id=forecast_bundle['input_snapshot_id'],
      scenario_id=(selected['scenario_id'] if selected is not None else 'baseline' if thermal_comparison is not None and outlook['status']!='actual_critical' else None),outlook=outlook,suggestions=suggestions,reasons=reasons,
      valid_until=advice_until,automatic_actuation=False)
    return {**body,'advisory_id':identity(body)}
