"""Exploratory identification of effective rates, using completed past hours only.

All physical magnitudes are conditional on the supplied solar scale, relative
capacity and wall observation operator. No fitted artifact or runtime selection.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta
from math import isfinite
from zoneinfo import ZoneInfo

from .heat_balance import Plant, Forcing, Wall, advance, quantity, instant
from .offline_training import require_fitting_optin

HOUR = timedelta(hours=1)
ZONE = ZoneInfo('America/Denver')


@dataclass(frozen=True, slots=True)
class Sample:
    """A geographically and temporally matched complete training hour."""
    start: datetime
    available_at: datetime
    air: float
    wall: float
    end_air: float
    end_wall: float
    outdoor: float
    boundary: float
    heat: float
    night: bool

    def __post_init__(self):
        if instant(self.available_at) < instant(self.start) + HOUR:
            raise ValueError('hour not complete at knowledge time')
        if type(self.night) is not bool or quantity(self.heat) < 0 or (self.night and self.heat != 0):
            raise ValueError('invalid solar exposure')
        for v in (self.air, self.wall, self.end_air, self.end_wall, self.outdoor, self.boundary):
            if quantity(v) < -273.15:
                raise ValueError('nonphysical temperature')


@dataclass(frozen=True, slots=True)
class Estimate:
    plant: Plant
    assumed_internal_kw: float
    operator: Wall
    support: dict

    def simulate(self, initial, sample):
        """Diagnostic only. Do not read the sample's observed endpoints."""
        a = instant(sample.start)
        return advance(self.plant, initial, Forcing(a,a+HOUR,sample.outdoor,sample.boundary,
                       sample.heat,self.assumed_internal_kw))


def _fit(matrix, target):
    # Local imports keep scipy outside the numerical forecast implementation.
    import numpy as np
    from scipy.optimize import nnls
    x = np.asarray(matrix, dtype=float)
    y = np.asarray(target, dtype=float)
    if len(x.shape) != 2 or len(y) < len(x[0]) or not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError('incomplete equations')
    scale = np.linalg.norm(x,axis=0)
    if min(scale) == 0:
        raise ValueError('unobserved rate')
    scaled = x / scale
    cond = float(np.linalg.cond(scaled))
    if not isfinite(cond) or cond > 1 / np.sqrt(np.finfo(float).eps):
        raise ValueError('unidentified heat rates')
    raw, cost = nnls(scaled,y)
    beta = (raw/scale).tolist()
    return beta, dict(condition=cond, zeros=[i for i,v in enumerate(beta) if v == 0.],
                      residual_norm=float(cost), design_correlation=(scaled.T@scaled).tolist())


def fit(samples, *, ratio, operator, from_time, through, cutoff, mass_boundary, guard):
    """Night first. Fit temperature responses per kWh of daylight residuals.

    The rate ham/ca occurs in both equations. Specifying cm/ca fixes its
    relative magnitude in the mass equation without inventing a second
    exchange. A separate irradiance scale cannot be learned from these two
    temperatures. The day slopes define the corresponding capacity *scale*.
    """
    require_fitting_optin()
    guard()
    a, b, known = map(instant,(from_time,through,cutoff))
    if (not timedelta(days=42) <= b-a <= timedelta(days=70) or b > known-timedelta(days=1)
            or not 1 <= len(samples) <= 24*70 or type(mass_boundary) is not bool
            or not isinstance(operator, Wall) or quantity(ratio) <= 0):
        raise ValueError('compatible training window and pre-target embargo required')
    days = set()
    matrix, targets, day = [], [], []
    last = None
    for i,x in enumerate(samples):
        if i%96 == 0:
            guard()
        t = instant(x.start)
        if (not a <= t <= b-HOUR or instant(x.available_at) > known
                or last is not None and t < last + HOUR):
            raise ValueError('unavailable, duplicate or out-of-window measurement')
        last = t
        days.add(t.astimezone(ZONE).date())
        before = operator.inverse(x.air, x.wall)
        after = operator.inverse(x.end_air,x.end_wall)
        da, dm = after.air-before.air, after.mass-before.mass
        outside, d, base = x.outdoor-after.air, after.mass-after.air, x.boundary-after.mass
        # Rates per hour: hao/ca, ham/ca, internal/ca, optionally hmb/cm.
        air_row = [outside, d, 1.] + ([0.] if mass_boundary else [])
        mass_row = [0., -d/ratio, 0.] + ([base] if mass_boundary else [])
        if x.night:
            matrix.extend((air_row,mass_row))
            targets.extend((da,dm))
        elif x.heat > 0:
            day.append((x.heat,air_row,mass_row,da,dm))
    if len(days) < 28 or not day or not matrix:
        raise ValueError('insufficient distinct measured days, night cooling or daylight')
    guard()
    rates, night_fit = _fit(matrix, targets)
    guard()
    sky = []
    residuals = []
    for light,air,mass,da,dm in day:
        sky.extend(([light,0.],[0.,light]))
        residuals.extend((v-sum(a*r for a,r in zip(row,rates,strict=True)) for row,v in ((air,da),(mass,dm))))
    (u,v), gain_fit = _fit(sky,residuals)
    if not isfinite(u+ratio*v) or u+ratio*v <= 0:
        raise ValueError('no identifiable positive temperature response to sun')
    ca = 1 / (u + ratio*v)
    cm = ratio*ca
    plant = Plant(ca,cm,rates[1]*ca,rates[0]*ca,rates[3]*cm if mass_boundary else 0.,min(1.,ca*u))
    guard()
    support = dict(start=a, through=b, known_at=known, hours=len(samples), measured_days=len(days),
                   nights=len(matrix)//2, lit=len(day), cooling=night_fit, daylight=gain_fit,
                   air_gain_k_per_kwh=u, mass_gain_k_per_kwh=v, capacity_identified=False,
                   qualified=False, automatic_actuation=False)
    return Estimate(plant,rates[2]*ca,operator,support)
