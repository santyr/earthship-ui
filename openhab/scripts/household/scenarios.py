"""Evaluate prescribed joint schedules, never sum independent counterfactual benefits."""
from .advisories import _joint_result_available
from .forecast_graph import evaluate_forecast_products
from .codec import canonical, loads
from .state_fields import clock


_REQUIRED = {'fan': {'demand', 'thermal'}, 'vent': {'thermal'},
             'shade': {'thermal'}, 'flexible_load': {'demand'}}
_ARRAY = {'pv', 'array_pv', 'potential_pv'}
_INITIAL = {'charge_context', 'flow_inputs', 'storage_inputs', 'snapshot_id'}
_FEEDBACK = {'advice', 'advisory', 'recommendation', 'action_request'}


def _consumers(models):
    """Follow each model once, including shared ancestors in dense graphs."""
    if len(models) > 32:
        raise ValueError('bounded numerical graph required')
    consumers = {}
    remaining = set(models)
    while remaining:
        ready = {name for name in remaining if remaining.isdisjoint(models[name]['dependencies'])}
        if not ready:
            raise ValueError('cyclic numerical graph refused')
        for name in ready:
            deps = models[name]['dependencies']
            if not _FEEDBACK.isdisjoint(deps):
                raise ValueError('advice cannot feed a prescribed scenario')
            for dependency in deps:
                consumers.setdefault(dependency, set()).add(name)
        remaining -= ready
    return consumers


def _descendants(inputs, consumers):
    affected = set(inputs)
    pending = list(affected)
    while pending:
        for name in consumers.get(pending.pop(), ()):
            if name not in affected:
                affected.add(name)
                pending.append(name)
    return affected


def _independent_products(spec, baseline, products, consumers, required):
    # A broken coupling may omit the edge to a physically affected product.
    # Seed those domains explicitly before following declared dependencies.
    inputs = spec['inputs']
    schedule = inputs['action_schedule']
    if not schedule or any(a['domain'] not in _REQUIRED for a in schedule):
        return {}
    if set(spec.get('unavailable_effects', ())) - {a['entity_id'] for a in schedule}:
        return {}
    changed = required | {'action_schedule'}
    for name in inputs.keys() | baseline.keys():
        if name not in inputs or name not in baseline or canonical(inputs[name]) != canonical(baseline[name]):
            changed.add(name)
    affected = _descendants(changed, consumers)
    independent = (_ARRAY | {'geometry', 'weather'}) - affected
    return {name: loads(canonical(row)) for name, row in products.items() if name in independent}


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

    consumers = _consumers(models)
    affected = _descendants({'action_schedule'}, consumers)
    comparisons = _descendants({'joint_effect'}, consumers)
    if 'joint_effect' not in models and 'joint_effect' in consumers:
        raise ValueError('comparison producer required')
    if comparisons & ({'demand', 'thermal', 'weather', 'geometry'} | _ARRAY):
        raise ValueError('comparison cannot feed the products it compares')
    from .advice.policy import protected_entity_keys
    protected = protected_entity_keys(policy.get('protected_entities', []))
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
            if not isinstance(entity, str) or not entity.strip() or entity.strip() != entity:
                raise ValueError('explicit entity required')
            if entity.casefold() in protected:
                raise ValueError('protected action refused')
            windows = occupied.setdefault(entity.casefold(), [])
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

    # Evaluate physical products before a benefit or its explanation can
    # enter the cache. Keep the original graph cache and dependency keys.
    configuration = policy.get('configuration', {})
    initial = {'snapshot_id': snapshot['snapshot_id']}
    physical = {name: model for name, model in models.items() if name not in comparisons}
    for spec in qualified:
        if not comparisons.isdisjoint(selected_inputs.keys() | configuration.keys() | spec['inputs'].keys()):
            raise ValueError('comparison cannot be supplied as an input')
    values = evaluate_forecast_products(selected_inputs=selected_inputs, initial_state=initial,
        scenarios=qualified, configuration=configuration, models=physical, cache=cache, guard=guard)
    baseline = values['baseline']
    baseline_inputs = next(s['inputs'] for s in specs if s['scenario_id'] == 'baseline')
    for sid, products in values.items():
        if any(not _available(side[name]) for name in required[sid] for side in (baseline, products)):
            withheld[sid] = 'joint_effect_unavailable'

    if 'joint_effect' in models:
        joint = {'joint_effect': models['joint_effect']}
        descendants = {k: model for k, model in models.items() if k in comparisons and k != 'joint_effect'}
        # One unsupported fan alternative must not suppress a valid independent
        # load comparison. Only compare products available on both sides.
        eligible = [sid for sid in values if sid != 'baseline' and sid not in withheld]
        for spec in sorted(qualified, key=lambda s: s['scenario_id'] != 'baseline'):
            sid = spec['scenario_id']
            if sid in withheld:
                continue
            products = values[sid]
            if sid != 'baseline' and not _joint_result_available(baseline, actions=()):
                withheld[sid] = 'joint_effect_unavailable'
                continue
            if sid == 'baseline' and not eligible and any(
                    not _available(products[k]) for alt in values for k in required[alt]):
                products['joint_effect'] = dict(status='unavailable', reason='joint_effect_unavailable', value=None)
                continue
            for graph in (joint, descendants):
                if not graph:
                    continue
                inputs = {k: v['value'] for k, v in products.items() if _available(v)}
                products.update(evaluate_forecast_products(selected_inputs={**selected_inputs, **inputs},
                    initial_state=initial, scenarios=[spec], configuration=configuration,
                    models=graph, cache=cache, guard=guard)[sid])
                # A graph envelope can contain arbitrary JSON. Require the
                # same numerical evidence as advice before any descendant
                # runs. An explicit comparison is required even for baseline.
                if not _joint_result_available(products, actions=()):
                    products['joint_effect'] = dict(status='unavailable', reason='joint_effect_unavailable', value=None)
                    break

    for spec in specs:
        sid = spec['scenario_id']
        if sid in withheld:
            partial = _independent_products(spec, baseline_inputs, baseline, consumers, required[sid])
            partial['joint_effect'] = dict(status='unavailable', reason=withheld[sid], value=None)
            values[sid] = partial
    return values
