"""Issue-bound, non-selectable comparisons on original forecasts.

A comparison is retained inside the existing original advice capsule. The
baseline and each child describe the same target, weather and original
snapshot. Their scenario identities exclude subsequent evidence. Evaluation
and applicability belong to a separate, short-lived decision.
"""
from datetime import timedelta
from math import isfinite
from .codec import canonical, identity
from .forecast_graph import NumericalCache
from .scenarios import evaluate_household_scenarios
from .state_fields import clock

SCHEMA = 'earthship-shadow-comparison/v1'
RULE = 'fan-schedule/v1'
BOUND = 8192
HOUR = timedelta(hours=1)
DEMAND = ('household_demand', 'household', 'inverter_ac_output', 'kWh', 'interval_total')
AIR = ('air_temperature', 'hallway', 'model_state', 'degF', 'point')
CHARGE = ('reported_soc', 'battery_bank', 'nominal_storage', 'percent', 'point')
SCOPE = ('target', 'entity_id', 'physical_scope', 'unit', 'temporal_kind')


def site_fan():
    """A real question with no verified duty, marginal demand or comfort effect."""
    return dict(source='unverified_household_ventilation', minutes_in_baseline=None,
                minutes_proposed=None, watts=None, cooling_f_per_hour=None)


def _validate_fan(fan):
    if fan == site_fan():
        return
    if set(fan) != set(site_fan()) or fan['source'] != 'isolated_fixture':
        raise ValueError('no selected fan response model')
    for k, maximum in (('watts', 1000), ('minutes_in_baseline', 60), ('minutes_proposed', 60),
                       ('cooling_f_per_hour', 10)):
        v = fan[k]
        if k == 'cooling_f_per_hour' and v is None:
            continue
        if type(v) not in (float, int) or not isfinite(v) or not 0 <= v <= maximum:
            raise ValueError('bounded fixture parameters required')


def _target(bundle, scope, start, end, now):
    products = [p for p in bundle['products'] if p['target'] == scope[0]]
    if len(products) != 1:
        return None
    p = products[0]
    if (tuple(p[k] for k in SCOPE) != scope or p['quality'] == 'unavailable'
            or not clock(p['available_at']) <= now < clock(p['valid_until'])):
        return None
    if any(p[k] != bundle[k] for k in ('input_snapshot_id', 'scenario_id', 'origin')):
        raise ValueError('inconsistent child inputs')
    matches = [r for r in p['intervals'] if clock(r['end']) == end
               and (scope[-1] == 'point' or clock(r['start']) == start)]
    if len(matches) != 1:
        return None
    return dict(product_id=p['product_id'], quality=p['quality'], valid_until=p['valid_until'],
                value=matches[0]['value'])


def _schedule_hours(d):
    schedule = d['action_schedule']
    if not schedule:
        return 0
    action, = schedule
    return (action['minutes'] - d['assumptions']['minutes_in_baseline']) / 60


def _demand(d):
    v = d['original_ac_kwh']
    if v is None or not d['action_schedule']:
        return v
    f = d['assumptions']
    if f['minutes_in_baseline'] * f['watts'] / 60000 > v:
        raise ValueError('fan budget exceeds ordinary demand')
    return v + d['hours'] * f['watts'] / 1000


def _air(d):
    v = d['original_air_f']
    if v is None or not d['action_schedule']:
        return v
    return v - d['hours'] * d['assumptions']['cooling_f_per_hour']


def _node(name, deps, fn):
    return dict(model_id=RULE + '/' + name, dependencies=deps, evaluate=fn)


_MODELS = {
    'hours': _node('hours', ['assumptions', 'action_schedule'], _schedule_hours),
    'demand': _node('ac', ['original_ac_kwh', 'assumptions', 'hours', 'action_schedule'], _demand),
    'thermal': _node('air', ['original_air_f', 'assumptions', 'hours', 'action_schedule'], _air),
}


def _value(result, name):
    row = result.get(name)
    return row['value'] if row and row['status'] == 'available' else None


def _context(snapshot, bundle, original):
    if snapshot['snapshot_id'] == bundle['input_snapshot_id']:
        return None
    if original is None or original['snapshot_id'] != bundle['input_snapshot_id']:
        return 'original_snapshot_missing'
    if any(original.get(k) != snapshot.get(k) for k in ('config_revision', 'code_revision')):
        return 'operating_context_changed'
    before = original.get('operating_context', {})
    after = snapshot.get('operating_context', {})
    if before != after:
        # The forecast source-only snapshot withholds the bank declaration.
        # The selected products carry the actual original bank binding.
        # Accept that one enrichment only, keeping both snapshot IDs.
        old, new = (c.get('bank_configuration', {}) for c in (before, after))
        stored = [p['uncertainty']['assumptions'] for p in bundle['products']
                  if p['target'] in ('captured_pv', 'reported_soc')]
        if (old.get('status') != 'unavailable' or new.get('status') != 'declared' or not stored
                or {**before, 'bank_configuration': new} != after
                or any(p.get('bank_epoch_id') != new['epoch_id']
                       or p.get('nominal_bank_kwh') != new['nominal_bank_kwh'] for p in stored)):
            return 'operating_context_changed'
    # Changes in unrelated domains do not renew or invalidate the evidence.
    for name in set(snapshot['fields']) | set(original['fields']):
        if name.startswith(('energy/', 'thermal/', 'weather/', 'controls/')):
            if original['fields'].get(name) != snapshot['fields'].get(name):
                return 'observation_changed'
    return None


def compare(*, snapshot, bundle, policy, now, original, fan, guard, cache=None):
    """Evaluate once per worker decision. No input is a command or eligible action."""
    _validate_fan(fan)
    instant, issued = clock(now), clock(bundle['origin'])
    if (bundle['scenario_id'] != 'baseline' or
            not issued <= clock(bundle['available_at']) <= instant < clock(bundle['valid_until'])):
        return []
    # Six hours is the first common scored lead after the partly elapsed
    # first hour. Compare its final AC interval and the two endpoints.
    start, end = issued + 5 * HOUR, issued + 6 * HOUR
    if instant >= start:
        return []
    selected = {k: _target(bundle, scope, start, end, instant)
                for k, scope in [('ac', DEMAND), ('air', AIR), ('soc', CHARGE)]}
    sources = {name: {k: v for k, v in p.items() if k != 'value'} if p else None
               for name, p in selected.items()}
    base = {k: p['value'] if p else None for k, p in selected.items()}
    until = min([start, clock(bundle['valid_until'])] +
                [clock(p['valid_until']) for p in selected.values() if p])
    if policy.get('valid_until') and policy.get('approved') is True:
        until = min(until, clock(policy['valid_until']))
    parent = dict(bundle_id=bundle['bundle_id'], input_snapshot_id=bundle['input_snapshot_id'],
                  origin=bundle['origin'], start=start.isoformat(), end=end.isoformat(),
                  weather_id=(bundle.get('weather') or {}).get('weather_id'), products=sources)
    parent_id = identity(parent)
    simulated = fan['source'] == 'isolated_fixture'
    coupled = simulated and fan['cooling_f_per_hour'] is not None
    schedule = [dict(entity_id='ventilation_fan', domain='fan', start=parent['start'], end=parent['end'],
                     minutes=fan['minutes_proposed'], effect_qualified=coupled)]
    child = identity(dict(parent_id=parent_id, rule=RULE, fan=fan, schedule=schedule))
    specs = [dict(input_snapshot_id=parent['input_snapshot_id'], scenario_id=sid,
                  inputs=dict(action_schedule=rows)) for sid, rows in [('baseline', []), (child, schedule)]]
    inputs = dict(original_ac_kwh=base['ac'], original_air_f=base['air'], assumptions=fan)
    results = evaluate_household_scenarios(snapshot={'snapshot_id': parent['input_snapshot_id']},
        selected_inputs=inputs, scenario_specs=specs, models=_MODELS, policy=policy,
        cache=NumericalCache() if cache is None else cache, guard=guard)
    hold, rival = results['baseline'], results[child]
    if (_value(hold, 'demand'), _value(hold, 'thermal')) != (base['ac'], base['air']):
        raise ValueError('hold must match the selected forecast')
    reason = _context(snapshot, bundle, original)
    trial = dict(ac=_value(rival, 'demand'), air=_value(rival, 'thermal'), soc=None)
    if reason:
        status = 'revoked'
        trial = dict.fromkeys(trial)
    elif not simulated:
        status, reason = 'withheld', 'fan_duty_power_and_thermal_response_unverified'
    elif not coupled or trial['air'] is None or trial['ac'] is None:
        status, reason = 'withheld', 'paired_effect_unavailable'
        # An independent energy sensitivity can be displayed even when the
        # joint graph correctly refuses an unknown cooling response.
        if base['ac'] is not None:
            inputs = dict(inputs, action_schedule=schedule)
            try:
                trial['ac'] = _demand(dict(inputs, hours=_schedule_hours(inputs)))
            except ValueError:
                trial['ac'] = None
        trial['air'] = None
    else:
        status, reason = 'illustration', 'synthetic_response'
    common = dict(schema=SCHEMA, rule=RULE, parent_id=parent_id, **parent,
                  current_snapshot_id=snapshot['snapshot_id'], policy_id=policy.get('policy_id', identity(policy)),
                  available_at=now, valid_until=until.isoformat(), constraint_results={'shadow_only': False},
                  automatic_actuation=False, eligible=False, promotion_allowed=False)
    records = []
    for spec, kind, message, values in ((specs[0], 'hold', None, base), (specs[1], status, reason, trial)):
        row = dict(common, scenario_id=spec['scenario_id'], status=kind, reason=message, values=values,
                   schedule=spec['inputs']['action_schedule'], assumptions=fan)
        records.append(dict(row, comparison_id=identity(row)))
    if len(canonical(dict(rows=records))) > BOUND:
        raise ValueError('bounded comparison required')
    return records
