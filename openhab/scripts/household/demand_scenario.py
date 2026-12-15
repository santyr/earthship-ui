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


def evaluate_demand_scenario(state, *, assumptions, adjustments, now):
    """None rebound_start means foregone energy; a shift must repay the full amount."""
    if not isinstance(adjustments, list) or not 1 <= len(adjustments) <= 32:
        raise ValueError('one to 32 explicit adjustments required')
    if len(canonical(dict(assumptions=assumptions, adjustments=adjustments))) > 65536:
        raise ValueError('bounded what-if document required')
    product = select_state_product(state, target='household_demand', now=now)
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

    if (product is None or not product['intervals'] or
        (product['entity_id'],product['physical_scope'],product['unit'],product['temporal_kind']) !=
        ('household','inverter_ac_output','kWh','interval_total') or state['forecast']['scenario_id'] != 'baseline'):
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
        if not isinstance(entity,str) or not 1<=len(entity)<=128:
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
