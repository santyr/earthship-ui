"""A diagnostic air and accessible-mass balance, distinct from the learned hallway model.

Temperatures are degrees C, conductance kW/K, capacity kWh/K and elapsed
time hours. The wall thermometer is an observation, never an energy meter.
The state is propagated without reference to later observations.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from math import fsum, isfinite

SCHEMA = 'earthship-heat-balance/v1'
LEADS = (1, 3, 6, 12, 24, 48, 72)
MAX_STEPS = 72 * 12


def quantity(x):
    if type(x) not in (int, float) or not isfinite(x):
        raise ValueError('finite quantity required')
    return x


def instant(t):
    if not isinstance(t, datetime) or t.utcoffset() is None:
        raise ValueError('absolute time required')
    return t.astimezone(timezone.utc)


@dataclass(frozen=True, slots=True)
class State:
    air: float
    mass: float

    def __post_init__(self):
        if min(map(quantity, (self.air, self.mass))) < -273.15:
            raise ValueError('invalid absolute temperature')


@dataclass(frozen=True, slots=True)
class Wall:
    """Linear observation operator. Its parameters are explicit study assumptions."""
    air_fraction: float
    offset_c: float

    def __post_init__(self):
        if not 0 <= quantity(self.air_fraction) < 1:
            raise ValueError('observation must retain some mass sensitivity')
        quantity(self.offset_c)

    def predicted(self, state):
        return self.offset_c + self.air_fraction * state.air + (1-self.air_fraction) * state.mass

    def inverse(self, air, measured):
        return State(air, (quantity(measured) - self.offset_c - self.air_fraction * quantity(air)) /
                     (1-self.air_fraction))


@dataclass(frozen=True, slots=True)
class Plant:
    ca: float
    cm: float
    ham: float
    hao: float
    hmb: float
    air_share: float

    def __post_init__(self):
        if min(map(quantity, (self.ca, self.cm))) <= 0 or min(map(quantity, (self.ham, self.hao, self.hmb))) < 0:
            raise ValueError('positive capacities and nonnegative conductances required')
        if not 0 <= quantity(self.air_share) <= 1:
            raise ValueError('solar allocation must conserve heat')

    def relative_heat(self, state, reference_c):
        """Signed *rough* energy relative to uniform temperature, not deliverable heat."""
        return self.ca*(state.air-quantity(reference_c)) + self.cm*(state.mass-reference_c)


@dataclass(frozen=True, slots=True)
class Forcing:
    start: datetime
    end: datetime
    outdoor: float
    boundary: float
    admitted_kw: float
    internal_kw: float
    extra_loss_kw_k: float = 0.

    def __post_init__(self):
        if not timedelta(0) < instant(self.end)-instant(self.start) <= timedelta(hours=1):
            raise ValueError('one positive interval up to one hour required')
        if min(map(quantity, (self.outdoor, self.boundary))) < -273.15:
            raise ValueError('nonphysical boundary')
        if min(map(quantity, (self.admitted_kw, self.internal_kw, self.extra_loss_kw_k))) < 0:
            raise ValueError('nonnegative inputs required')

    @property
    def hours(self):
        return (instant(self.end)-instant(self.start)).total_seconds()/3600


@dataclass(frozen=True, slots=True)
class Balance:
    state: State
    solar: float
    internal: float
    mass_to_air: float
    outside_loss: float
    boundary_loss: float
    air_change: float
    mass_change: float
    residual: float


def advance(plant, initial, forcing):
    """Backward Euler in increments. Solve the two equations together.

    A common exchange appears with opposite signs. Exterior flows are signed,
    so a warmer outdoors represents a gain. Check closure before any reset.
    """
    p, a, m, h = plant, initial.air, initial.mass, forcing.hours
    exchange = p.ham*h
    outside = (p.hao + forcing.extra_loss_kw_k)*h
    boundary = p.hmb*h
    left = p.ca + outside
    right = p.cm + boundary
    det = left*right + exchange*(left+right)
    solar = h*forcing.admitted_kw
    internal = h*forcing.internal_kw
    one = p.air_share*solar + internal + outside*(forcing.outdoor-a) + exchange*(m-a)
    two = (1-p.air_share)*solar + boundary*(forcing.boundary-m) + exchange*(a-m)
    da = ((right+exchange)*one + exchange*two)/det
    dm = ((left+exchange)*two + exchange*one)/det
    end = State(a+da, m+dm)
    wall = outside*(end.air-forcing.outdoor)
    base = boundary*(end.mass-forcing.boundary)
    release = exchange*(end.mass-end.air)
    air, mass = p.ca*(end.air-a), p.cm*(end.mass-m)
    e1 = fsum((p.air_share*solar, internal, -wall, release, -air))
    e2 = fsum(((1-p.air_share)*solar, -base, -release, -mass))
    if max(abs(quantity(e1)),abs(quantity(e2))) > 1e-9*max(1., solar+internal+abs(wall)+abs(base)):
        raise ArithmeticError('unclosed node energy')
    return Balance(end, solar, internal, release, wall, base, air, mass, e1+e2)


def reset_energy(plant, forecast, observed):
    """Increment due only to reinitialization. Never include it in solar gain."""
    return dict(air=plant.ca*(observed.air-forecast.air), mass=plant.cm*(observed.mass-forecast.mass))


def rollout(plant, initial, intervals, *, start, limit_hours=72):
    origin = previous = instant(start)
    if type(limit_hours) is not int or limit_hours not in LEADS:
        raise ValueError('unsupported elapsed horizon')
    state = initial
    result = []
    for forcing in intervals:
        if (len(result) >= MAX_STEPS or instant(forcing.start) != previous or
                instant(forcing.end) > origin + timedelta(hours=limit_hours)):
            raise ValueError('discontinuous or excessive heat horizon')
        row = advance(plant, state, forcing)
        result.append((instant(forcing.end), row))
        previous, state = instant(forcing.end), row.state
    if not result:
        raise ValueError('no supported weather')
    return tuple(result)


def _positive_part(a, b):
    """Duration fraction, area and entry fraction above zero on a linear segment."""
    if max(a,b) <= 0:
        return 0., 0., None
    if min(a,b) >= 0:
        return 1., (a+b)/2, 0.
    t = a/(a-b)
    return (t, a*t/2, 0.) if a > 0 else (1-t, b*(1-t)/2, t)


def discomfort(points, *, lower, upper):
    """Integrate a supported piecewise-linear air trace. Gaps are never filled."""
    if quantity(lower) >= quantity(upper) or not 2 <= len(points) <= MAX_STEPS+1:
        raise ValueError('ordered comfort band and bounded support required')
    cold = hot = cold_hours = hot_hours = 0.
    first_cold = first_hot = None
    start = previous = instant(points[0][0])
    old = quantity(points[0][1])
    low = high = (previous, old)
    for t, air in points[1:]:
        end, v = instant(t), quantity(air)
        elapsed = end-previous
        if not timedelta(0) < elapsed <= timedelta(hours=1) or end-start > timedelta(hours=72):
            raise ValueError('unsupported comfort interval')
        h = elapsed.total_seconds()/3600
        if v < low[1]:
            low = end, v
        if v > high[1]:
            high = end, v
        d, area, onset = _positive_part(lower-old, lower-v)
        cold += h*area
        cold_hours += h*d
        if first_cold is None and onset is not None:
            first_cold = previous + elapsed*onset
        d, area, onset = _positive_part(old-upper, v-upper)
        hot += h*area
        hot_hours += h*d
        if first_hot is None and onset is not None:
            first_hot = previous + elapsed*onset
        previous, old = end, v
    return dict(start=start, through=previous, first_below=first_cold, first_above=first_hot,
                low=low, high=high, cold_k_hours=cold, hot_k_hours=hot, hours_below=cold_hours,
                hours_above=hot_hours, interpolation='linear_between_supported_points',
                thermal_soc=None, accessible_kwh=None, physical_calibration_qualified=False)
