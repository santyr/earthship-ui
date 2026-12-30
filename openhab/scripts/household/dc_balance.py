"""Study a constrained DC bus downstream of the frozen potential forecast.

Each step uses one declared bus voltage and optional phase-specific limits.
The measured BMS gauge is not a physical energy inventory. A positive
finishing current can be accounted for at a full gauge without counting
it as newly accessible energy. No battery model or controller is configured
by this module. There are no default curves inferred from equipment names.
"""
from dataclasses import asdict, dataclass
from datetime import timedelta
from math import fsum, isfinite
from .codec import identity
from .state_fields import clock

SCHEMA = 'earthship-conditional-dc-bus/v1'
LIMIT = 72*24


def nonnegative(x):
    if type(x) not in (int,float) or not isfinite(x) or x < 0:
        raise ValueError('finite nonnegative quantity required')
    return x


def efficiency(x):
    if not 0 < nonnegative(x) <= 1:
        raise ValueError('efficiency must be positive and no greater than unity')
    return x


@dataclass(frozen=True, slots=True)
class Bank:
    epoch: str
    kwh: float
    floor_pct: float
    controller_efficiency: float
    inverter_efficiency: float
    charge_efficiency: float
    discharge_efficiency: float
    auxiliary_kw: float
    basis: str

    def __post_init__(self):
        if (not isinstance(self.epoch,str) or not 0 < len(self.epoch) <= 128 or
                not 0 < nonnegative(self.kwh) or nonnegative(self.floor_pct) >= 100):
            raise ValueError('declared bank, capacity and planning endpoint required')
        for v in (self.controller_efficiency,self.inverter_efficiency,self.charge_efficiency,
                  self.discharge_efficiency):
            efficiency(v)
        nonnegative(self.auxiliary_kw)
        if self.basis not in ('conditional', 'fixture'):
            raise ValueError('simulation only')


@dataclass(frozen=True, slots=True)
class Limits:
    # None denotes no *modeled* constraint. It never describes hardware.
    phase: str
    bus_v: float | None = None
    controller_input_kw: float | None = None
    output_a: float | None = None
    battery_charge_a: float | None = None
    terminal_kw: float | None = None
    taper: tuple = ()
    finishing_kw: float | None = None

    def __post_init__(self):
        if self.phase not in ('unknown','other','bulk','absorption','float','off','fault'):
            raise ValueError('unrecognized phase')
        for v in (self.bus_v,self.controller_input_kw,self.output_a,self.battery_charge_a,
                  self.terminal_kw,self.finishing_kw):
            if v is not None:
                nonnegative(v)
        if self.bus_v == 0 or self.bus_v is None and (self.output_a is not None or self.battery_charge_a is not None):
            raise ValueError('current limits require a supported bus voltage')
        if self.phase in ('unknown','off','fault') and (self.taper or self.finishing_kw is not None):
            raise ValueError('no inferred finishing or taper when phase lacks support')
        if self.finishing_kw is not None and self.phase not in ('absorption','float'):
            raise ValueError('separate finishing evidence required')
        if type(self.taper) is not tuple or len(self.taper)>16:
            raise ValueError('small immutable taper curve required')
        previous = -1
        for knot in self.taper:
            if (type(knot) is not tuple or len(knot)!=2 or not previous < nonnegative(knot[0]) <= 100):
                raise ValueError('ordered taper points required')
            nonnegative(knot[1])
            previous = knot[0]
        if self.taper and (self.taper[0][0]!=0 or previous!=100):
            raise ValueError('do not extrapolate an unsupported acceptance curve')

    def acceptance(self, pct):
        maximum = float('inf') if self.terminal_kw is None else self.terminal_kw
        if self.battery_charge_a is not None:
            maximum = min(maximum, self.battery_charge_a*self.bus_v/1000)
        for (a,u),(b,v) in zip(self.taper,self.taper[1:]):
            if a <= pct <= b:
                return min(maximum, u + (v-u)*(pct-a)/(b-a))
        if self.taper:
            raise ValueError('taper outside support')
        return maximum


@dataclass(frozen=True, slots=True)
class Supply:
    start: str
    end: str
    potential_kwh: float
    load_ac_kwh: float
    other_dc_kwh: float | None
    limits: Limits
    supplemental: str

    def __post_init__(self):
        if not timedelta(0) < clock(self.end)-clock(self.start) <= timedelta(hours=1):
            raise ValueError('positive bounded interval required')
        nonnegative(self.potential_kwh)
        nonnegative(self.load_ac_kwh)
        if not isinstance(self.limits,Limits):
            raise ValueError('explicit limit assumptions required')
        if self.supplemental == 'unknown':
            if self.other_dc_kwh is not None:
                raise ValueError('unknown external sources cannot assert energy')
        elif self.supplemental in ('assumed_absent','verified_absent','measured_dc','conditional_dc'):
            nonnegative(self.other_dc_kwh)
            if self.supplemental.endswith('absent') and self.other_dc_kwh:
                raise ValueError('unexplained external input')
        else:
            raise ValueError('state the boundary of any other supply')


def step(bank, initial_kwh, x):
    """Allocate known DC supply to DC demand, then to the battery.

    Measured external DC is injected first. A surplus that cannot be
    explained by the given constraints is explicit. We never curtail or
    relabel that observed flow as unused array power.
    """
    if not isinstance(bank,Bank) or not isinstance(x,Supply) or nonnegative(initial_kwh)>bank.kwh:
        raise ValueError('one interval and an initial nominal energy in range required')
    if x.other_dc_kwh is None:
        raise ValueError('no closed balance with unknown external supply')
    lim = x.limits
    pct = min(100.,100*initial_kwh/bank.kwh)
    h = (clock(x.end)-clock(x.start)).total_seconds()/3600
    floor = bank.kwh*bank.floor_pct/100
    demand = x.load_ac_kwh/bank.inverter_efficiency + bank.auxiliary_kw*h
    ceiling = x.potential_kwh if lim.phase not in ('off','fault') else 0.
    if lim.controller_input_kw is not None:
        ceiling = min(ceiling,lim.controller_input_kw*h)
    bus = ceiling*bank.controller_efficiency
    if lim.output_a is not None:
        bus = min(bus,lim.output_a*lim.bus_v*h/1000)
    charge_room = (bank.kwh-initial_kwh)/bank.charge_efficiency
    uptake = min(lim.acceptance(pct)*h,charge_room+(lim.finishing_kw or 0.)*h)
    delivered = min(bus,max(0.,demand+uptake-x.other_dc_kwh))
    net = fsum((delivered,x.other_dc_kwh,-demand))
    charged = min(max(0.,net),uptake)
    useful = min(charge_room,charged)
    finishing = charged-useful
    discharged = min(max(0.,-net),max(0.,initial_kwh-floor)*bank.discharge_efficiency)
    unmet = max(0.,-net-discharged)
    extra = max(0.,net-charged)
    final = initial_kwh + useful*bank.charge_efficiency - discharged/bank.discharge_efficiency
    if abs(final-bank.kwh)<1e-12:
        final = bank.kwh
    if abs(final-floor)<1e-12 and initial_kwh >= floor:
        final = floor
    accepted = min(x.potential_kwh,delivered/bank.controller_efficiency)
    error = fsum((delivered,x.other_dc_kwh,discharged,unmet,-demand,-charged,-extra))
    if (not 0 <= final <= bank.kwh or charged*discharged or abs(error)>1e-9 or
            not isfinite(error) or initial_kwh >= floor and final < floor):
        raise ArithmeticError('unclosed DC bus')
    return dict(start=x.start,end=x.end,phase=lim.phase,source=x.supplemental,
        potential_kwh=x.potential_kwh,accepted_mppt_kwh=accepted,controller_output_kwh=delivered,
        controller_loss_kwh=max(0.,accepted-delivered),unused_potential_kwh=x.potential_kwh-accepted,
        ac_kwh=x.load_ac_kwh,auxiliary_kwh=bank.auxiliary_kw*h,demand_dc_kwh=demand,
        external_dc_kwh=x.other_dc_kwh,terminal_charge_kwh=charged,terminal_discharge_kwh=discharged,
        finishing_unassigned_kwh=finishing,unmet_dc_kwh=unmet,external_residual_kwh=extra,
        bus_closure_error_kwh=error,nominal_kwh=final,nominal_pct=min(100.,100*final/bank.kwh),
        gauge_pct=None)


def simulate(bank, initial_pct, steps, *, origin, parent_id):
    """Report earliest sampled crossings even if a later interval recovers."""
    if (not isinstance(bank,Bank) or nonnegative(initial_pct)>100 or not 1<=len(steps)<=LIMIT or
            not isinstance(parent_id,str) or not 1<=len(parent_id)<=128):
        raise ValueError('bounded, identified study required')
    t = clock(origin)
    first = minimum = (t,initial_pct)
    low = t if initial_pct <= bank.floor_pct else None
    deficit = recharge = None
    readings = []
    energy = bank.kwh*(initial_pct/100)
    end = t
    assumption = identity(dict(parent=parent_id,origin=origin,bank=asdict(bank),initial=initial_pct,
                               inputs=[asdict(x) for x in steps]))
    reason = None
    for x in steps:
        if clock(x.start)!=end or clock(x.end)>t+timedelta(hours=72):
            raise ValueError('one contiguous issue required')
        if x.other_dc_kwh is None:
            reason='other_dc_supply_unknown'
            break
        row=step(bank,energy,x)
        end,energy=clock(x.end),row['nominal_kwh']
        if row['nominal_pct'] < minimum[1]:
            minimum=(end,row['nominal_pct'])
            recharge=None
        if low is None and energy <= bank.kwh*bank.floor_pct/100:
            low=end
        if deficit is None and row['unmet_dc_kwh'] > 1e-12:
            deficit=end
        if end>minimum[0] and row['nominal_pct']>minimum[1] and recharge is None:
            recharge=end
        readings.append(row)
    return dict(schema=SCHEMA,study_id=assumption,parent_id=parent_id,initial=first,
        through=end,partial_reason=reason,trajectory=readings,minimum=minimum,first_floor_endpoint=low,
        first_unmet_endpoint=deficit,first_recharge_after_minimum=recharge,
        assumptions=asdict(bank),unmodeled_phase_intervals=sum(r['phase']=='unknown' for r in readings),
        qualified=False,action_effects_qualified=False,automatic_actuation=False)
