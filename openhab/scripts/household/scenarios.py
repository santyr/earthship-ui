"""Evaluate prescribed joint schedules, never sum independent counterfactual benefits."""
from .forecast_graph import evaluate_forecast_products
from .codec import canonical,loads
from .state_fields import clock

def evaluate_household_scenarios(*,snapshot,selected_inputs,scenario_specs,models,policy,cache,guard):
    scenario_specs=loads(canonical({'rows':scenario_specs}))['rows']
    if not 1<=len(scenario_specs)<=8 or not any(s['scenario_id']=='baseline' and not s['inputs'].get('action_schedule') for s in scenario_specs):raise ValueError('baseline and at most eight scenarios required')
    for s in scenario_specs:
        if s.get('input_snapshot_id')!=snapshot['snapshot_id']:raise ValueError('one original initial state required')
        schedule=s['inputs'].get('action_schedule',[])
        if len(schedule)>32:raise ValueError('bounded prescribed action schedule required')
        for a in schedule:
            if not clock(a['start'])<clock(a['end']):raise ValueError('bounded action window required')
            if a['entity_id'] in policy.get('protected_entities',[]):raise ValueError('protected action refused')
            if a.get('effect_qualified') is not True:s.setdefault('unavailable_effects',[]).append(a['entity_id'])
        # Shared graph dependencies must explicitly consume action_schedule in all
        # affected domains. No shade dependency is injected into array PV.
        if schedule:
            domains={a['domain'] for a in schedule}
            if domains & {'fan','vent'} and any('action_schedule' not in m['dependencies'] for name,m in models.items() if name in ('demand','thermal')):raise ValueError('coupled action schedule missing')
    qualified=[s for s in scenario_specs if not s.get('unavailable_effects')]
    values=evaluate_forecast_products(selected_inputs=selected_inputs,initial_state={'snapshot_id':snapshot['snapshot_id']},
      scenarios=qualified,configuration=policy.get('configuration',{}),models=models,cache=cache,guard=guard)
    for s in scenario_specs:
        if s.get('unavailable_effects'):values[s['scenario_id']]={'joint_effect':{'status':'unavailable','reason':'joint_effect_unqualified','value':None}}
    return values
