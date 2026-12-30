"""Finite-horizon sensitivity to the heat already accessible to the hall.

Compare four starts against the same *dark* weather. A virtual air heat
source supplies only the shortfall at the lower comfort limit. Its avoided
work measures how much starting warmth can offset that particular loss.
There is no heater command, efficiency assumption or electrical conversion.
"""
from dataclasses import replace
from datetime import timedelta
from math import fsum
from .heat_balance import State, advance, discomfort, instant, quantity, MAX_STEPS

RULE = 'air-mass-avoided-heat/v1'


def _clamped(plant, state, step, lower):
    """Minimum nonnegative make-up heat, using the linear balance itself.

    The passive step is the first trial. One unit of added internal heat
    gives the slope for this exact step. This avoids a second RC solver.
    Initially cold air is allowed one step to return to the lower limit.
    """
    raw = advance(plant, state, step)
    if raw.state.air >= lower:
        return raw, 0.
    pulse = advance(plant, state, replace(step, internal_kw=step.internal_kw + 1.))
    slope = pulse.state.air - raw.state.air
    if quantity(slope) <= 0:
        raise ArithmeticError('no supported air response')
    power = quantity((lower - raw.state.air) / slope)
    row = advance(plant, state, replace(step, internal_kw=step.internal_kw + power))
    if abs(row.state.air - lower) > 1e-8:
        raise ArithmeticError('heat constraint not attained')
    return row, power * step.hours


def _trajectory(plant, initial, weather, floor, ceiling, guard, *, clamp):
    state = initial
    points = [(instant(weather[0].start), initial.air)]
    make_up, envelope, boundary, released, mass = [], [], [], [], []
    for step in weather:
        guard()
        row, heat = _clamped(plant, state, step, floor) if clamp else (advance(plant, state, step), 0.)
        make_up.append(heat)
        envelope.append(row.outside_loss)
        boundary.append(row.boundary_loss)
        released.append(max(row.mass_to_air, 0.))
        state = row.state
        points.append((instant(step.end), state.air))
        if not clamp:
            mass.append(state.mass)
    return dict(make_up=fsum(make_up), losses=fsum(envelope)+fsum(boundary),
                gross_mass_release=fsum(released), end=plant.relative_heat(state, floor),
                temperatures=None if clamp else tuple((p[1],m) for p,m in zip(points[1:],mass,strict=True)),
                comfort=None if clamp else discomfort(points, lower=floor, upper=ceiling))


def _accessible(plant, lower, hot, cold, warm, base):
    difference = plant.relative_heat(hot, lower)-plant.relative_heat(cold, lower)
    displaced = base['make_up']-warm['make_up']
    lost = warm['losses']-base['losses']
    left = warm['end']-base['end']
    if (min(map(quantity, (difference, displaced, lost, left))) < -1e-7 or
            abs(fsum((difference, -displaced, -lost, -left))) > 1e-7 * max(1., difference)):
        raise ArithmeticError('inconsistent energy difference at the comfort limit')
    return dict(initial_kwh_th=max(0., difference), used_kwh_th=max(0., displaced),
                lost_kwh_th=max(0., lost), remaining_kwh_th=max(0., left))


def study(plant, state, weather, *, start, lower, upper, guard):
    """One bounded, causal, non-issuing experiment, with explicit stress case.

    Two additional states split simultaneous surplus and deficit. The floor
    reference is uniform, the warm reference clips only initially cold nodes
    to the floor. Compare warm vs floor, then warm vs actual. This telescopes
    to actual vs floor even if air and mass start on opposite sides. The split
    depends on this order. No universal capacity percentage is defined.
    """
    if not 1 <= len(weather) <= MAX_STEPS or not -273.15 <= quantity(lower) < quantity(upper):
        raise ValueError('bounded comfort and forcing required')
    origin = t = instant(start)
    for step in weather:
        guard()
        if instant(step.start) != t or instant(step.end) > origin+timedelta(hours=72):
            raise ValueError('bounded continuous weather required')
        t = instant(step.end)
    dark = tuple(replace(f, admitted_kw=0.) for f in weather)
    baseline = State(lower, lower)
    above = State(max(state.air,lower), max(state.mass,lower))
    def run(initial, steps=dark, *, clamp=True):
        return _trajectory(plant,initial,steps,lower,upper,guard,clamp=clamp)
    base, warm = run(baseline), run(above)
    actual = warm if state == above else run(state)
    gain = _accessible(plant, lower, above, baseline, warm, base)
    debt = _accessible(plant, lower, above, state, warm, actual)
    sun = run(state,weather,clamp=False)
    night = run(state,clamp=False)
    guard()
    return dict(method=RULE,start=origin,through=t,empty_c=lower,lower_c=lower,upper_c=upper,
                conditioned=sun['comfort'],no_more_sun=night['comfort'],
                weather_states_c=sun['temperatures'], dark_states_c=night['temperatures'],
                gross_release_kwh_th=sun['gross_mass_release'],
                rough_signed_kwh_th=plant.relative_heat(state,lower),
                above_floor=gain,below_floor=debt,
                make_up_kwh_th=actual['make_up'],empty_make_up_kwh_th=base['make_up'],
                above_only_make_up_kwh_th=warm['make_up'],
                net_avoided_kwh_th=base['make_up']-actual['make_up'],
                assumption='no_new_solar_same_boundaries_internal_gains_and_losses',
                scale_identified=False,thermal_soc=None,qualified=False,automatic_actuation=False)
