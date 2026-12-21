"""Offline human-declared demand what-if on the selected native AC grid."""
from decimal import Decimal
from math import isfinite

from .advice.policy import EXCLUDED
from .codec import canonical, identity
from .forecast_views import select_state_product
from .state_fields import clock


def _kwh(value):
    if type(value) not in (int, float) or not isfinite(value) or value < 0:
        raise ValueError('finite nonnegative kWh required')
    return Decimal(str(value))


def _selected_demand(state, now):
    product = select_state_product(state, target='household_demand', now=now)
    bundle = state['forecast'] or {}
    if (bundle.get('scenario_id') != 'baseline' or product is None or clock(product["available_at"]) > clock(now) or not product['intervals']
            or (product['entity_id'], product['physical_scope'], product['unit'], product['temporal_kind'])
            != ('household', 'inverter_ac_output', 'kWh', 'interval_total')):
        return None
    return product


def evaluate_demand_scenario(state, *, assumptions, adjustments, now):
    """None rebound_start means foregone energy; a shift must repay the full amount."""
    return _adjust(state, _selected_demand(state, now), assumptions, adjustments, now)


def _adjust(state, product, assumptions, adjustments, now):
    if not isinstance(adjustments, list) or not 1 <= len(adjustments) <= 32:
        raise ValueError('one to 32 explicit adjustments required')
    if len(canonical(dict(assumptions=assumptions, adjustments=adjustments))) > 65536:
        raise ValueError('bounded what-if document required')
    body = dict(schema='earthship-conditional-demand-scenario/v1', evaluated_at=now,
                state_id=state['state_id'], bundle_id=(state['forecast'] or {}).get('bundle_id'),
                product_id=None if product is None else product['product_id'],
                assumptions_id=identity(assumptions) if isinstance(assumptions,dict) else None,
                adjustments_id=identity({'rows':adjustments}), valid_until=None,
                basis=None, action_effect_qualified=False, automatic_actuation=False,
                demand_unit='kWh', temporal_kind='interval_total')

    def result(reason, intervals=None):
        report = dict(body, status='unavailable' if reason else 'conditional', reason=reason, intervals=intervals)
        return {**report, 'scenario_id':identity(report)}

    if product is None:
        return result('selected_demand_unavailable')
    if not isinstance(assumptions,dict) or assumptions.get('basis') != 'owner_declared_what_if':
        return result('declared_budget_unavailable')
    if set(assumptions) != {'basis','state_id','product_id','declared_at','valid_until','protected_entities','budgets'}:
        raise ValueError('closed owner assumption required')
    if assumptions['state_id'] != state['state_id'] or assumptions['product_id'] != product['product_id']:
        return result('original_demand_differs')
    deadline = min(clock(assumptions['valid_until']),clock(product['valid_until']),clock(state['forecast']['valid_until']))
    # The declaration identifies this exact published state and demand product.
    first_available = max(clock(state['published_at']), clock(product['available_at']))
    if not first_available <= clock(assumptions['declared_at']) <= clock(now) < deadline:
        return result('declared_budget_unavailable')
    body.update(basis=assumptions['basis'],valid_until=deadline.isoformat())
    rows = product['intervals']
    by_start = {clock(r['start']):i for i,r in enumerate(rows)}
    projected = [_kwh(row['value']) for row in rows]
    budgets = assumptions['budgets']
    if not isinstance(budgets,list) or len(budgets)>len(rows):
        raise ValueError('bounded interval declarations required')
    protected = assumptions['protected_entities']
    if (not isinstance(protected,list) or len(protected)>128
            or any(not isinstance(name,str) or not 1<=len(name)<=128 for name in protected)):
        raise ValueError('explicit bounded protected entity list required')
    protected = {name.casefold() for name in (*protected, *EXCLUDED)}
    remaining = {}
    for budget in budgets:
        if set(budget) != {'start','end','essential_kwh','included_discretionary_kwh'}:
            raise ValueError('closed interval declaration required')
        i = by_start.get(clock(budget['start']))
        if i is None or clock(budget['end']) != clock(rows[i]['end']):
            return result('original_window_differs')
        loads = budget['included_discretionary_kwh']
        if i in remaining or not isinstance(loads,dict) or len(loads)>32:
            raise ValueError('unique native budget with bounded entity declarations required')
        remaining[i] = {entity:_kwh(value) for entity,value in loads.items()}
        if _kwh(budget['essential_kwh']) + sum(remaining[i].values()) > projected[i]:
            return result('discretionary_budget_exceeds_baseline')

    for request in adjustments:
        if set(request) != {'entity','start','kwh','rebound_start'}:
            raise ValueError('closed incremental adjustment required')
        i = by_start.get(clock(request['start']))
        entity = request['entity']
        if not isinstance(entity,str) or not 1<=len(entity)<=128 or entity.strip()!=entity:
            raise ValueError('explicit entity required')
        if entity.casefold() in protected:
            return result('protected_demand')
        if i not in remaining or entity not in remaining[i]:
            return result('declared_budget_unavailable')
        amount = _kwh(request['kwh'])
        if amount > remaining[i][entity]:
            return result('increment_exceeds_included_load')
        remaining[i][entity] -= amount
        projected[i] -= amount
        if request['rebound_start'] is not None:
            j = by_start.get(clock(request['rebound_start']))
            if j is None or j <= i:
                return result('rebound_window_unavailable')
            projected[j] += amount
    return result(None,[{**row,'value':float(value)} for row,value in zip(rows,projected,strict=True)])


def compare_selected_demand(state, *, assumptions, cloudy_routine, extra_conservation, now):
    """Compare independent AC load assumptions against a single retained profile.

    Both lists describe only increments still present in that profile. Never
    infer a routine from cloud cover or extend this accounting to fan effects.
    """
    for rows in (cloudy_routine, extra_conservation):
        if not isinstance(rows, list):
            raise ValueError('explicit incremental schedules required')
    if len(cloudy_routine) + len(extra_conservation) > 32:
        raise ValueError('combined adjustment budget exceeded')
    product = _selected_demand(state, now)
    bundle = state['forecast'] or {}
    baseline = None
    if product is not None:
        baseline = {k: product[k] for k in ('product_id', 'model_id', 'quality', 'uncertainty',
                                            'available_at', 'valid_until')}
        baseline['valid_until'] = min(clock(product['valid_until']), clock(bundle['valid_until'])).isoformat()

    alternatives = {}
    for name, requests in [('cloudy_routine', cloudy_routine), ('extra_conservation', extra_conservation),
                           ('combined', cloudy_routine + extra_conservation)]:
        if not requests or (name == 'combined' and not (cloudy_routine and extra_conservation)):
            continue
        # Evaluate combined requests together so they spend each interval's
        # declared discretionary budget once, including repeated entities.
        result = _adjust(state, product, assumptions, requests, now)
        avoided = deferred = None
        if result['status'] == 'conditional':
            avoided = sum((_kwh(r['kwh']) for r in requests if r['rebound_start'] is None), Decimal(0))
            deferred = sum((_kwh(r['kwh']) for r in requests if r['rebound_start'] is not None), Decimal(0))
        alternatives[name] = dict(parent='baseline', hypothetical=True, result=result,
                                  avoided_kwh=None if avoided is None else float(avoided),
                                  deferred_kwh=None if deferred is None else float(deferred))

    body = dict(schema='earthship-selected-demand-comparison/v1', evaluated_at=now,
                state_id=state['state_id'], bundle_id=bundle.get('bundle_id'),
                selection_id=bundle.get('selection_id'), input_snapshot_id=bundle.get('input_snapshot_id'),
                baseline=baseline, alternatives=alternatives, automatic_actuation=False,
                reason=None if baseline else 'selected_demand_unavailable',
                action_effect_qualified=False, thermal_effect_qualified=False, storage_effect_qualified=False)
    return {**body, 'comparison_id': identity(body)}
