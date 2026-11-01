"""Evaluate prescribed joint schedules, never sum independent counterfactual benefits."""
from .forecast_graph import evaluate_forecast_products
from .codec import canonical,loads
from .state_fields import clock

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
    def consumes_schedule(name,seen=None):
        if name=='action_schedule':return True
        if name not in models:return False
        seen=set() if seen is None else seen
        if name in seen:return False
        return any(consumes_schedule(dep,seen|{name}) for dep in models[name]['dependencies'])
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
            if domain not in required or any(name not in models or not consumes_schedule(name) for name in required.get(domain,set())):
                unqualified=True
            if domain=='shade' and any(consumes_schedule(name) for name in ('pv','array_pv')) and policy.get('shade_array_link_qualified') is not True:
                unqualified=True
            if unqualified:s.setdefault('unavailable_effects',[]).append(a['entity_id'])
    qualified=[s for s in scenario_specs if not s.get('unavailable_effects')]
    values=evaluate_forecast_products(selected_inputs=selected_inputs,initial_state={'snapshot_id':snapshot['snapshot_id']},
      scenarios=qualified,configuration=policy.get('configuration',{}),models=models,cache=cache,guard=guard)
    for s in scenario_specs:
        if s.get('unavailable_effects'):values[s['scenario_id']]={'joint_effect':{'status':'unavailable','reason':'joint_effect_unqualified','value':None}}
    return values
