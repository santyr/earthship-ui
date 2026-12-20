"""Evaluate prescribed joint schedules, never sum independent counterfactual benefits."""
from .forecast_graph import evaluate_forecast_products
from .codec import canonical, loads
from .state_fields import clock


_REQUIRED = {'fan': {'demand', 'thermal'}, 'vent': {'thermal'},
             'shade': {'thermal'}, 'flexible_load': {'demand'}}
_ARRAY = {'pv', 'array_pv', 'potential_pv'}
_INITIAL = {'charge_context', 'flow_inputs', 'storage_inputs', 'snapshot_id'}
_FEEDBACK = {'advice', 'advisory', 'recommendation', 'action_request'}


def _affected(models):
    """Follow each model once, including shared ancestors in dense graphs."""
    if len(models) > 32:
        raise ValueError('bounded numerical graph required')
    affected = {'action_schedule'}
    remaining = set(models)
    while remaining:
        ready = {name for name in remaining if remaining.isdisjoint(models[name]['dependencies'])}
        if not ready:
            raise ValueError('cyclic numerical graph refused')
        for name in ready:
            deps = models[name]['dependencies']
            if not _FEEDBACK.isdisjoint(deps):
                raise ValueError('advice cannot feed a prescribed scenario')
            if not affected.isdisjoint(deps):
                affected.add(name)
        remaining -= ready
    return affected


def _available(product):
    value = product.get('value')
    if product.get('status') != 'available' or value is None:
        return False
    if isinstance(value, dict):
        return value.get('status', 'available') == 'available' and value.get('value', True) is not None
    return True


def evaluate_household_scenarios(*, snapshot, selected_inputs, scenario_specs, models, policy, cache, guard):
    if not isinstance(scenario_specs, list) or not 1 <= len(scenario_specs) <= 8:
        raise ValueError('bounded scenarios required')
    for spec in scenario_specs:
        if not isinstance(spec, dict) or not isinstance(spec.get('inputs'), dict):
            raise ValueError('explicit scenario inputs required')
        schedule = spec['inputs'].get('action_schedule', [])
        if not isinstance(schedule, list) or len(schedule) > 32:
            raise ValueError('bounded prescribed action schedule required')
        if not (_INITIAL | _FEEDBACK).isdisjoint(spec['inputs']):
            raise ValueError('shared initial charge and independent schedules required')
    raw = canonical({'rows': scenario_specs})
    if len(raw) > 262144:
        raise ValueError('bounded scenario document required')
    specs = loads(raw)['rows']
    ids = [s.get('scenario_id') for s in specs]
    if any(not isinstance(sid, str) or not 1 <= len(sid) <= 64 for sid in ids) or len(set(ids)) != len(ids):
        raise ValueError('unique bounded scenario identities required')
    if 'baseline' not in ids:
        raise ValueError('baseline required')
    if 'action_schedule' in selected_inputs:
        raise ValueError('scenario owns the one prescribed action schedule')

    affected = _affected(models)
    required, withheld, qualified = {}, {}, []
    for spec in specs:
        sid = spec['scenario_id']
        if spec.get('input_snapshot_id') != snapshot['snapshot_id']:
            raise ValueError('one original initial state required')
        schedule = spec['inputs'].setdefault('action_schedule', [])
        if sid == 'baseline' and (schedule or spec.get('unavailable_effects')):
            raise ValueError('unchanged baseline required')
        occupied = {}
        required[sid] = set()
        unqualified = bool(spec.get('unavailable_effects'))
        for action in schedule:
            begin, end = clock(action['start']), clock(action['end'])
            if begin >= end:
                raise ValueError('bounded action window required')
            entity = action['entity_id']
            if entity in policy.get('protected_entities', []):
                raise ValueError('protected action refused')
            windows = occupied.setdefault(entity, [])
            if any(begin < right and left < end for left, right in windows):
                raise ValueError('overlapping prescribed entity actions refused')
            windows.append((begin, end))
            domain = action['domain']
            if domain not in _REQUIRED or action.get('effect_qualified') is not True:
                unqualified = True
            required[sid].update(_REQUIRED.get(domain, ()))
            if domain == 'shade' and affected & _ARRAY and policy.get('shade_array_link_qualified') is not True:
                unqualified = True
        if unqualified or not required[sid].issubset(affected):
            withheld[sid] = 'joint_effect_unqualified'
        else:
            qualified.append(spec)

    values = evaluate_forecast_products(selected_inputs=selected_inputs,
        initial_state={'snapshot_id': snapshot['snapshot_id']}, scenarios=qualified,
        configuration=policy.get('configuration', {}), models=models, cache=cache, guard=guard)
    # A valid schedule is not evidence that both sides actually evaluated.
    # Keep the observed baseline, but never expose a one-sided comparison.
    for sid, products in values.items():
        if any(not _available(side[name]) for name in required[sid]
               for side in (values['baseline'], products)):
            withheld[sid] = 'joint_effect_unavailable'
    for sid, reason in withheld.items():
        values[sid] = {'joint_effect': {'status': 'unavailable', 'reason': reason, 'value': None}}
    return values
