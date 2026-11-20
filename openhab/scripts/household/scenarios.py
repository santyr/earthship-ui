"""Evaluate prescribed joint schedules, never sum independent counterfactual benefits."""
from .forecast_graph import evaluate_forecast_products
from .codec import canonical,loads
from .state_fields import clock

_ARRAY_PV_PRODUCTS = frozenset({'pv', 'array_pv', 'potential_pv'})


def _affected_nodes(inputs, consumers):
    affected = set(inputs)
    pending = list(affected)
    while pending:
        for name in consumers.get(pending.pop(), ()):
            if name not in affected:
                affected.add(name)
                pending.append(name)
    return affected


def _independent_baseline_products(scenario, baseline, outputs, consumers, required):
    schedule = scenario['inputs']['action_schedule']
    if not schedule or any(action['domain'] not in required for action in schedule):
        return {}
    if set(scenario['unavailable_effects']) - {action['entity_id'] for action in schedule}:
        return {}

    # A missing model coupling still affects that domain and its descendants.
    affected = {'action_schedule'}
    for action in schedule:
        affected.update(required[action['domain']])
    inputs = scenario['inputs']
    for key in inputs.keys() | baseline.keys():
        if key not in inputs or key not in baseline or canonical(inputs[key]) != canonical(baseline[key]):
            affected.add(key)
    affected = _affected_nodes(affected, consumers)
    upstream = {'weather', 'geometry'} | _ARRAY_PV_PRODUCTS
    return {name: loads(canonical(row)) for name, row in outputs.items()
            if name in upstream and name not in affected}


def evaluate_household_scenarios(*,snapshot,selected_inputs,scenario_specs,models,policy,cache,guard):
    if not isinstance(scenario_specs,list) or not 1<=len(scenario_specs)<=8:raise ValueError('bounded scenarios required')
    for spec in scenario_specs:
        if not isinstance(spec,dict) or not isinstance(spec.get('inputs'),dict):raise ValueError('explicit scenario inputs required')
        schedule=spec['inputs'].get('action_schedule',[])
        if not isinstance(schedule,list) or len(schedule)>32:raise ValueError('bounded prescribed action schedule required')
    raw=canonical({'rows':scenario_specs})
    if len(raw)>262144:raise ValueError('bounded scenario document required')
    scenario_specs=loads(raw)['rows']
    if not 1<=len(scenario_specs)<=8 or not any(s['scenario_id']=='baseline' and not s['inputs'].get('action_schedule') for s in scenario_specs):raise ValueError('baseline and at most eight scenarios required')
    ids=[s.get('scenario_id') for s in scenario_specs]
    if any(not isinstance(sid,str) or not 1<=len(sid)<=64 for sid in ids) or len(set(ids))!=len(ids):raise ValueError('unique bounded scenario identities required')
    if 'action_schedule' in selected_inputs:raise ValueError('scenario owns the one prescribed action schedule')
    if len(models) > 32:
        raise ValueError('bounded numerical graph required')
    consumers = {}
    for name, model in models.items():
        for dependency in model['dependencies']:
            consumers.setdefault(dependency, []).append(name)
    schedule_nodes = _affected_nodes({'action_schedule'}, consumers)
    required={'fan':{'demand','thermal'},'vent':{'thermal'},'shade':{'thermal'},'flexible_load':{'demand'}}
    for s in scenario_specs:
        if s.get('input_snapshot_id')!=snapshot['snapshot_id']:raise ValueError('one original initial state required')
        schedule=s['inputs'].setdefault('action_schedule',[])
        if not isinstance(schedule,list) or len(schedule)>32:raise ValueError('bounded prescribed action schedule required')
        occupied={}
        for a in schedule:
            begin,end=clock(a['start']),clock(a['end'])
            if begin>=end:raise ValueError('bounded action window required')
            if a['entity_id'] in policy.get('protected_entities',[]):raise ValueError('protected action refused')
            windows=occupied.setdefault(a['entity_id'],[])
            if any(begin<right and left<end for left,right in windows):raise ValueError('overlapping prescribed entity actions refused')
            windows.append((begin,end))
            domain=a['domain'];unqualified=a.get('effect_qualified') is not True
            if domain not in required or any(name not in models or name not in schedule_nodes for name in required.get(domain,set())):
                unqualified=True
            if domain=='shade' and schedule_nodes.intersection(_ARRAY_PV_PRODUCTS) and policy.get('shade_array_link_qualified') is not True:
                unqualified=True
            if unqualified:s.setdefault('unavailable_effects',[]).append(a['entity_id'])
    qualified=[s for s in scenario_specs if not s.get('unavailable_effects')]
    values=evaluate_forecast_products(selected_inputs=selected_inputs,initial_state={'snapshot_id':snapshot['snapshot_id']},
      scenarios=qualified,configuration=policy.get('configuration',{}),models=models,cache=cache,guard=guard)
    for scenario in qualified:
        schedule = scenario['inputs']['action_schedule']
        products = values[scenario['scenario_id']]
        needed = {name for action in schedule for name in required[action['domain']]}
        if any(rows.get(name, {}).get('status') != 'available'
               for name in needed for rows in (values.get('baseline', {}), products)):
            for name in _affected_nodes({'joint_effect'}, consumers):
                products[name] = {'status': 'unavailable',
                                  'reason': 'required_scenario_product_unavailable', 'value': None}
    baseline_inputs = next(s['inputs'] for s in scenario_specs if s['scenario_id']=='baseline')
    for scenario in scenario_specs:
        if scenario.get('unavailable_effects'):
            partial = _independent_baseline_products(scenario, baseline_inputs,
                values.get('baseline', {}), consumers, required)
            partial['joint_effect'] = {'status':'unavailable','reason':'joint_effect_unqualified','value':None}
            values[scenario['scenario_id']] = partial
    return values
