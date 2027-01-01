"""Finite two-hour shade contrasts on shared frozen light. No commands or queues."""
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timedelta
from math import fsum

from thermal_model.heat_balance import State, Plant, Forcing, advance, discomfort, instant

from .codec import canonical, identity
from .glazing import Collection, ZONES
from .shade_study import SCOPE, Fabric, prepare, exposure
from .solar_planes import number
from .state_fields import clock, DIGEST

HOUR = timedelta(hours=1)
STEP = HOUR/12
STARTS = (0,1,2,4,6)
MAX_PLANS = 64
MATERIAL_F_HOURS = .1  # fixture sensitivity, not an equipment setting


@dataclass(frozen=True, slots=True)
class Period:
    light: Collection
    outdoor: float
    boundary: float
    internal_kw: float

    def __post_init__(self):
        if not isinstance(self.light,Collection):
            raise ValueError('unsupported glass interval')
        for v in (self.light.direct_w_th_m2,self.light.diffuse_w_th_m2,self.light.ground_w_th_m2):
            number(v,0,5000)
        number(self.outdoor,-100,80)
        number(self.boundary,-100,80)
        number(self.internal_kw,0,100)


@dataclass(frozen=True, slots=True)
class Weather:
    origin: datetime
    resource_id: str
    periods: tuple

    def __post_init__(self):
        instant(self.origin)
        if (not DIGEST.fullmatch(self.resource_id) or type(self.periods) is not tuple or
                len(self.periods)!=288 or not all(isinstance(x,Period) for x in self.periods)):
            raise ValueError('complete one-day resource required')


def weather_digest(weather):
    return identity([asdict(w) for w in weather])


def schedules(glass, frame, limits):
    """Bound the search by zones, targets and review times. No motor permutations."""
    if max(limits.dwell_minutes,limits.settle_minutes)>120:
        return
    held = frame['held']
    for target in limits.settings:
        zones = {zone:[] for zone in ZONES}
        for a in glass.apertures:
            distance = abs(held[a.shade_id]-target)
            if a.shade_id in frame['excluded'] or distance < limits.minimum_change or 2*distance>limits.max_travel:
                continue
            zones[a.zone].append(a.shade_id)
        all_windows = tuple(k for members in zones.values() for k in members)
        if not all_windows:
            continue
        for start in STARTS:
            yield target, ((start,all_windows),)
        if sum(bool(x) for x in zones.values())>1:
            staggered = tuple((i,tuple(zones[z])) for i,z in enumerate(ZONES) if zones[z])
            yield target, staggered
            for _,keys in staggered:
                yield target, ((0,keys),)


def profile(glass, held, target, groups, *, layout):
    """Changes are assumed instantaneous for the hypothetical exposure only.

    At the end of the two-hour contrast restore the reference in the math.
    No second move is proposed. Every later decision requires reassessment.
    """
    shapes = {}
    keys = [k for _,members in groups for k in members]
    for h in range(24):
        positions = dict(held)
        for start, ids in groups:
            if start <= h < start+2:
                positions.update(dict.fromkeys(ids,target))
        shapes[h] = tuple(positions[x.shade_id] for x in glass.apertures)
    units = layout.units(keys)
    return tuple(shapes.values()), dict(windows=len(keys), moves=2*len(units), direction_changes=len(units),
                                        travel_pct_points=2*fsum(abs(held[k]-target) for k in units))


def response(sky, plane, plant, initial, low, high, guard):
    points = [(sky.origin, initial.air)]
    state = initial
    received = before = after = 0.
    for i, period in enumerate(sky.periods):
        if i%96 == 0:
            guard()
        t = sky.origin+i*STEP
        x = plane[i//12]
        light = period.light
        heat = (x.direct_m2*light.direct_w_th_m2+
                x.diffuse_m2*(light.diffuse_w_th_m2+light.ground_w_th_m2))/1000
        flow = Forcing(t,t+STEP,period.outdoor,period.boundary,heat,period.internal_kw)
        result = advance(plant[x.reduced_kw_k],state,flow)
        received += result.solar
        state = result.state
        if i==191:
            before = state.air
        if i>=192:
            after += max(0.,low-state.air)/12
        points.append((t+STEP,state.air))
    summary = discomfort(points,lower=low,upper=high)
    # Explicit sensitivity to one further review window at terminal conditions.
    reserve = 2.*max(0.,low-state.air, low-state.mass)
    cold, hot = summary['cold_k_hours'], summary['hot_k_hours']
    return dict(cold=cold,hot=hot,late_cold=after,end_air=state.air,end_mass=state.mass,
                terminal_penalty=reserve, final_eight_hour_cooling=before-state.air,
                total=cold+hot+reserve, heat=received, points=tuple(x for _,x in points))


def compare(hold, alt):
    return dict(benefit_f_hours=1.8*(hold['total']-alt['total']),
                avoided_cold_f_hours=1.8*(hold['cold']-alt['cold']),
                avoided_hot_f_hours=1.8*(hold['hot']-alt['hot']),
                late_cold_improvement_f_hours=1.8*(hold['late_cold']-alt['late_cold']),
                terminal_improvement_f_hours=1.8*(hold['terminal_penalty']-alt['terminal_penalty']),
                cooling_avoided_f=1.8*(hold['final_eight_hour_cooling']-alt['final_eight_hour_cooling']),
                max_air_difference_f=1.8*max(abs(x-y) for x,y in zip(hold['points'],alt['points'],strict=True)),
                end_air_change_f=1.8*(alt['end_air']-hold['end_air']),
                end_mass_change_f=1.8*(alt['end_mass']-hold['end_mass']),
                change_in_admitted_kwh_th=alt['heat']-hold['heat'])


def _accepted(delta, required):
    return (delta['benefit_f_hours']>=MATERIAL_F_HOURS and delta['max_air_difference_f']>=max(.2,required)
            and delta['avoided_hot_f_hours']+delta['avoided_cold_f_hours']>=MATERIAL_F_HOURS
            and min(delta[k] for k in ('avoided_hot_f_hours','avoided_cold_f_hours',
                'late_cold_improvement_f_hours','terminal_improvement_f_hours')) >= -1e-8)


def _stable_first(best, alternatives, minimum):
    """Check the first move separately under each plausible realization.

    The worst-case leader can beat hold yet be materially worse than a
    different action under a second sky. Compare matched realizations only.
    Later timing differences with the same first step are for re-review.
    """
    for choice, effects in alternatives:
        changed = (choice['target_open_pct'], choice['groups'][0]) != (
            best['target_open_pct'], best['groups'][0])
        if not changed:
            continue
        for leader, rival in zip(best['_effects'], effects, strict=True):
            if (_accepted(rival, minimum) and
                    rival['benefit_f_hours'] - leader['benefit_f_hours'] >= MATERIAL_F_HOURS):
                return False
    return True


def _finish(base):
    body = canonical(base)
    if len(body)>128*1024:
        raise ValueError('bounded study output exceeded')
    return dict(base,review_id=identity(base))


def study(glass, evidence, limits, skies, fabrics, plant, initial, *, now, guard):
    """Worst-case improvement over hold. No trade of privacy for thermal gain."""
    guard()
    if (not isinstance(plant,Plant) or not isinstance(initial,State) or not 1<=len(skies)<=4 or
            not 1<=len(fabrics)<=3 or any(not isinstance(s,Weather) for s in skies)
            or any(not isinstance(f,Fabric) for f in fabrics)):
        raise ValueError('bounded declared fixture ensemble required')
    origin = clock(evidence['origin'])
    variant = identity(dict(weather=weather_digest(skies),plant=asdict(plant),initial=asdict(initial),
                            fabrics=[asdict(f) for f in fabrics]))
    if (evidence['experiment']!=variant or any(w.origin != origin for w in skies) or
            len(set(x.resource_id for x in skies)) != len(skies)):
        raise ValueError('compared inputs or frozen weather identity changed')
    frame = prepare(glass,evidence,limits,now=now)
    base = dict(schema=SCOPE,as_of=now,issue_id=evidence['issue_id'],experiment=variant,
                scenarios=[x.resource_id for x in skies],status='withheld',first=None,
                manual_only=True,automatic_actuation=False,training_allowed=False,commands=0,
                installation_effects_qualified=False,confidence='unqualified_sensitivity',
                electrical_effect=None,alternatives=[],hold=None)
    if frame is None:
        return _finish(dict(base,reason='unknown_reference'))
    if clock(now) >= frame['review']:
        return _finish(dict(base,reason='review_due'))
    base.update(binding=frame['binding'],review_at=frame['review'].isoformat(),expires=frame['expires'].isoformat(),
                excluded=frame['excluded'],position_evidence=frame['provenance'])
    layout = frame['layout']
    if layout.revision is not None:
        base.update(coverage_revision=layout.revision, position_sources=layout.by_window)
    policy = frame['policy']
    lower, upper = [(policy['comfort_'+k+'_f']-32)*5/9 for k in ('min','max')]
    cache, spaces, losses = {}, {}, {}
    def evaluate(target, groups):
        shapes, cost = profile(glass,frame['held'],target,groups,layout=layout)
        out = []
        for j,f in enumerate(fabrics):
            planes = []
            for shape in shapes:
                key = (j,shape)
                if key not in spaces:
                    positions = {a.shade_id:p for a,p in zip(glass.apertures,shape,strict=True)}
                    x = spaces[key] = exposure(glass,f,positions)
                    if x.reduced_kw_k>plant.hao:
                        raise ValueError('insulation exceeds total air loss')
                    losses[x.reduced_kw_k] = replace(plant,hao=plant.hao-x.reduced_kw_k)
                planes.append(spaces[key])
            signature = tuple((x.direct_m2,x.diffuse_m2,x.reduced_kw_k) for x in planes)
            for sky in skies:
                tag = (sky.resource_id,signature)
                if tag not in cache:
                    cache[tag] = response(sky,planes,losses,initial,lower,upper,guard)
                out.append(cache[tag])
        return out,cost
    held,_ = evaluate(None,())
    base['hold'] = [{k:v for k,v in h.items() if k!='points'} for h in held]
    results, plans = [], set()
    def add(target, groups):
        guard()
        if (target,groups) in plans or not layout.complete(groups):
            return
        if len(plans)>=MAX_PLANS:
            raise ValueError('too many zone schedules')
        plans.add((target,groups))
        outcomes,cost = evaluate(target,groups)
        effects = [compare(h,x) for h,x in zip(held,outcomes,strict=True)]
        robust = all(_accepted(d,policy['minimum_temperature_delta_f']) for d in effects)
        span = {k:[min(x[k] for x in effects),max(x[k] for x in effects)] for k in effects[0]}
        results.append(dict(target_open_pct=target,groups=groups,**cost,range=span,robust=robust,_effects=effects))

    for target, groups in schedules(glass,frame,limits):
        add(target,groups)

    def rank(v):
        low, high = v['range']['benefit_f_hours']
        return (not v['robust'],-low,high-low,v['direction_changes'],v['travel_pct_points'],-v['groups'][0][0])

    # Refine the leading direction with each pair of available zones.
    if results:
        leader = min(results,key=rank)
        target = leader['target_open_pct']
        pairs = [v['groups'][0][1] for v in results if v['target_open_pct']==target and len(v['groups'])==1
                 and v['groups'][0][0]==0 and v['windows'] < max(r['windows'] for r in results
                                                                  if r['target_open_pct']==target)]
        for i,a in enumerate(pairs):
            for b in pairs[i+1:]:
                add(target,((leader['groups'][0][0],a+b),))
    results.sort(key=rank)
    stable = bool(results and results[0]['robust'] and _stable_first(
        results[0], ((r,r['_effects']) for r in results[1:]), policy['minimum_temperature_delta_f']))
    for r in results:
        del r['_effects']
    base.update(stable_first=stable, plausible_cases=len(skies)*len(fabrics),
                material_difference_f_hours=MATERIAL_F_HOURS)
    base.update(rollouts=len(cache),schedules=len(results),position_profiles=len(spaces),
                hold_assumption=('constant_shared_travel' if len(set(layout.by_window.values()))<len(layout.by_window)
                                 else 'constant_independent_positions'), horizon_hours=24, contrast_hours=2,
                next_steps='reconsider_only',reference_units='c_k_hours_and_kwh_thermal',
                alternatives=results)
    if not results:
        return _finish(dict(base,reason='no_permitted_contrast'))
    best = results[0]
    if not best['robust']:
        favorable = any(r['range']['benefit_f_hours'][1]>=MATERIAL_F_HOURS for r in results)
        return _finish(dict(base,status='withheld' if favorable else 'hold_preferred',
                            reason='sensitive_or_tradeoff' if favorable else 'no_material_gain'))
    if not stable:
        return _finish(dict(base, reason='first_move_depends_on_assumption'))
    first, members = best['groups'][0]
    zones = [z for z in ZONES if any(a.zone==z and a.shade_id in members for a in glass.apertures)]
    # Times beyond the current review are illustrative only. Never retain for execution.
    change = dict(at=(origin+first*HOUR).isoformat(),windows=members,zones=zones,
                  target_open_pct=best['target_open_pct'],versus_hold=best['range'])
    return _finish(dict(base,status='illustration_only',first=change,reason='consistent_fixture_benefit'))
