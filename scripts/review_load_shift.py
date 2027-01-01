"""One conditional change to an issued load profile, with full rebound.

Demand and array energy are interval totals. This sensitivity assumes constant
power inside each native step, no external DC and no forecast of future charger
phase. Do not infer a discretionary budget, measured savings or a new SoC.
"""
from datetime import timedelta
from math import fsum, isclose

from household.codec import identity
from household.dc_balance import Bank, Limits, Supply, nonnegative, simulate
from household.demand_scenario import compare_selected_demand
from household.forecast_views import select_state_product
from household.state_fields import clock
from review_storage_sensitivity import summarize

HOUR = timedelta(hours=1)


def supplies(steps, hourly_ac, *, origin):
    """Prorate PV at shifted AC boundaries. Validate the entire common prefix."""
    if not 1 <= len(hourly_ac) <= 72 or not 1 <= len(steps) <= 72*24:
        raise ValueError('bounded potential and demand required')
    at = cursor = clock(origin)
    stop = at+len(hourly_ac)*HOUR
    pv = []
    for p in steps:
        if cursor == stop:
            break
        start, end = clock(p['start']), clock(p['end'])
        if start != cursor or not start < end <= start+HOUR:
            raise ValueError('gap or overlap in issued potential')
        while cursor < min(end,stop):
            i = (cursor-at)//HOUR
            right = min(end, at+(i+1)*HOUR)
            share = (right-cursor)/(end-start)
            pv.append(Supply(cursor.isoformat(), right.isoformat(), nonnegative(p['potential_pv_kwh'])*share,
                             nonnegative(hourly_ac[i])*((right-cursor)/HOUR), 0., Limits('unknown'), 'assumed_absent'))
            cursor = right
    if cursor != stop or not isclose(fsum(r.load_ac_kwh for r in pv),fsum(hourly_ac),
                                      rel_tol=0.,abs_tol=1e-9):
        raise ValueError('incomplete potential or AC coverage')
    return pv


def review(state, *, now, bank, assumptions, cloudy, extra, guard):
    if not isinstance(bank,Bank):
        raise ValueError('explicit hypothetical bank required')
    named = compare_selected_demand(state, assumptions=assumptions, cloudy_routine=cloudy,
                                    extra_conservation=extra, now=now)
    bundle = state['forecast'] or {}
    parent = dict(state=state['state_id'], bundle=bundle.get('bundle_id'), evaluation=now)
    out = dict(schema='earthship-demand-storage-sensitivity/v1', **parent,
               demand_comparison=named['comparison_id'], forecasts={}, issued_replacements=False,
               motion_allowed=False, automatic_actuation=False, proposal_allowed=False,
               training_allowed=False, thermal_effect=None, effect_qualified=False,
               phase='unknown', other_dc='assumed_absent', distribution='constant_within_native_step',
               reason=named['reason'], valid_until=None)
    if not named['baseline']:
        return out
    guard()
    demand, solar, gauge = [select_state_product(state,target=k,now=now)
                            for k in ('household_demand','potential_pv','reported_soc')]
    if any(not p or not p['intervals'] or clock(p['available_at'])>clock(now)
           for p in (demand,solar,gauge)):
        return dict(out,reason='missing_selected_product')
    if ((solar['unit'],solar['temporal_kind'],solar['physical_scope'])!=('kWh','interval_total','array_dc')
            or (gauge['unit'],gauge['temporal_kind'])!=('percent','point')
            or gauge['initial_value'] is None or any(p['scenario_id']!='baseline' for p in (demand,solar,gauge))):
        return dict(out,reason='incompatible_product')
    origin = bundle['origin']
    original = demand['intervals']
    if (not 1<=len(original)<=72 or any(clock(r['start'])!=clock(origin)+i*HOUR or
            clock(r['end'])!=clock(origin)+(i+1)*HOUR for i,r in enumerate(original))):
        return dict(out,reason='unsupported_ac_grid')
    if clock(solar['intervals'][-1]['end']) < clock(original[-1]['end']):
        return dict(out,reason='insufficient_sunlight_coverage')
    out['valid_until'] = min(clock(p['valid_until']) for p in (demand,solar,gauge,bundle)).isoformat()
    out['products'] = {p['target']:p['product_id'] for p in (demand,solar,gauge)}
    # Keep the same forcing, initial state, controller and reference household
    # for every alternative, including scenarios with the same net kWh.
    pv = [dict(start=r['start'],end=r['end'],potential_pv_kwh=r['value']) for r in solar['intervals']]
    root = identity(dict(parent=parent, products=out['products']))
    results = out['forecasts']

    def calculate(rows, scenario, until):
        guard()
        trace = supplies(pv,[r['value'] for r in rows],origin=origin)
        result = simulate(bank,gauge['initial_value'],trace,origin=origin,parent_id=root)
        return dict(parent_id=root, scenario_id=scenario, valid_until=until,
                    ac_kwh=fsum(x.load_ac_kwh for x in trace), status='conditional',
                    potential_kwh=fsum(x.potential_kwh for x in trace), nominal=summarize(result,origin),
                    minimum=result['minimum'], first_unmet=result['first_unmet_endpoint'],
                    first_cutoff=result['first_floor_endpoint'], recharge=result['first_recharge_after_minimum'])

    results['hold'] = hold = calculate(original,'baseline',out['valid_until'])
    for name, option in named['alternatives'].items():
        attempt = option['result']
        if attempt['status'] != 'conditional':
            results[name] = dict(status='withheld',reason=attempt['reason'],scenario_id=attempt['scenario_id'])
            continue
        until = min(clock(attempt['valid_until']),clock(out['valid_until']))
        trial = calculate(attempt['intervals'],attempt['scenario_id'],until.isoformat())
        if (trial['potential_kwh']!=hold['potential_kwh'] or
                not isclose(hold['ac_kwh']-trial['ac_kwh'],option['avoided_kwh'],rel_tol=0.,abs_tol=1e-9)):
            raise ValueError('unexpected supply or unbalanced rebound')
        results[name] = dict(trial, avoided_kwh=option['avoided_kwh'], deferred_kwh=option['deferred_kwh'])
    guard()
    return dict(out, review_id=identity(out))
