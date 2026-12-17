"""Hourly empirical air and mass response. No action inputs or action-effect predictions."""
from dataclasses import dataclass
from datetime import datetime, timedelta
from math import isfinite
from statistics import mean

RULE='observed-hallway-hourly-response/v1'
STEP=timedelta(minutes=5)
HOUR=timedelta(hours=1)

def hourly(steps):
    """One elapsed hour of 5-minute outdoor F, horizontal W/m² and native daylight."""
    if len(steps)!=12:raise ValueError('twelve five-minute steps required')
    air=[];sun=[];light=[]
    for outside,radiation,lit in steps:
        if type(lit) not in (bool,int) or lit not in (0,1):raise ValueError('daylight required')
        light.append(lit)
        if outside is not None:
            if type(outside) not in (int,float) or not -80<=outside<=150:raise ValueError('invalid outdoor temperature')
            air.append(outside)
        if radiation is not None:
            if type(radiation) not in (int,float) or not 0<=radiation<=1600:raise ValueError('invalid measured irradiance')
            sun.append(radiation if lit else 0.)
    if min(len(air),len(sun))<10:return None
    return mean(air),mean(sun)/1000,mean(light)

def transition(p,a,m,x):
    outside,solar,daylight=x
    return (a+p[0]*(outside-a)+p[1]*(m-a)+p[2]*solar+p[3]*daylight+p[4],
            m+p[5]*(outside-m)+p[6]*(a-m)+p[7]*solar+p[8]*daylight+p[9])

def predict(p,air,mass,weather):
    if len(p)!=10 or not 1<=len(weather)<=24 or not all(isfinite(v) for v in [*p,air,mass]):
        raise ValueError('bounded original inputs required')
    if any(min(p[i:i+3])<0 or sum(p[i:i+2])>=1 for i in (0,5)):
        raise ValueError('unstable thermal response')
    path=[]
    for step in weather:
        if step is None or len(step)!=3 or not (-80<=step[0]<=150 and 0<=step[1]<=1.6 and 0<=step[2]<=1):
            raise ValueError('complete hourly forcing required')
        air,mass=transition(p,air,mass,step)
        if not (-40<=air<=140 and -40<=mass<=140):raise ValueError('unsupported thermal state')
        path.append((air,mass))
    return path

def windows(table):
    # Use only hourly origins and actual endpoints, never imputed temperatures.
    features={}
    for t in sorted(table):
        if t.minute or t.second or t.microsecond:continue
        rows=[table.get(t+i*STEP) for i in range(12)]
        if None not in rows:features[t]=hourly([r[2:] for r in rows])
    examples=[]
    for t in sorted(features):
        a,m=table[t][:2]
        if a is None or m is None:continue
        context=[]
        for h in range(1,25):
            x=features.get(t+(h-1)*HOUR)
            if x is None:break
            context.append(x)
            target=table.get(t+h*HOUR)
            if target and None not in target[:2] and h in (1,3,6,9,12,18,24):
                examples.append((t,(a,m),tuple(context),target[:2]))
    return examples

def fit(examples, *, deadline, guard):
    from time import monotonic
    from thermal_model.offline_training import require_fitting_optin
    require_fitting_optin()

    def check():
        guard()
        if not isfinite(deadline) or monotonic() >= deadline:
            raise ValueError('curve fitting deadline reached')

    check()
    import numpy as np
    from scipy.optimize import least_squares
    residual = residual_function(examples, check)
    result=least_squares(residual,INITIAL,
        bounds=(LOWER,UPPER),loss='soft_l1',max_nfev=100)
    check()
    if not result.success:raise ValueError('no converged fit')
    return result.x.tolist()


def window_weighted_irradiance(horizontal, elevation, azimuth, *, facing, tilt):
    """Empirical heating predictor, not an estimate of transmitted watts.

    A horizontal sensor measures both direct and diffuse radiation. Weighting
    by the front window's incidence cosine avoids dividing by a near-zero
    elevation at sunrise. The response must be fitted for this feature.
    """
    from household.advice.anticipatory import solar_access
    access = solar_access(elevation, azimuth, facing, tilt)
    if horizontal is None:
        return None
    if type(horizontal) not in (float, int) or not 0 <= horizontal <= 1600:
        raise ValueError('invalid horizontal radiation')
    return horizontal * access


def residual_function(examples, check):
    import numpy as np
    if not examples or len(examples)>20000:raise ValueError('bounded measured windows required')
    batches=[]
    for h in (1,3,6,9,12,18,24):
        group=[r for r in examples if len(r[2])==h]
        if not group:raise ValueError('missing horizon')
        batches.append((np.array([r[1] for r in group]).T,np.array([r[2] for r in group]).transpose(1,2,0),
                        np.array([r[3] for r in group]).T))
    def residual(p):
        check()
        errors=[]
        for initial,x,target in batches:
            a,m=initial
            for row in x:a,m=transition(p,a,m,row)
            errors.extend([a-target[0],m-target[1]])
        return np.concatenate(errors)
    return residual


# The live model uses horizontal irradiance. The azimuth-weighted transform
# remains a separate offline comparison until there is seasonal evidence.
FIT_SCHEMA = 'earthship-hallway-curve-fit/v1'
CANDIDATE_SCHEMA = 'earthship-hallway-curve-candidate/v1'
EVIDENCE_SCHEMA = 'earthship-hallway-curve-evidence/v1'
LOWER = (0., 0., 0., -4., -4.) * 2
UPPER = (.4, .59, 50., 4., 4.) * 2
INITIAL = (.02, .12, 10., 0., 0., .002, .02, 1., 0., 0.)


def solar_feature_contract():
    from astro_geometry import SOLAR_RULE
    return dict(rule='native-hourly-horizontal-daylight/v1', geometry_rule=SOLAR_RULE,
                input_units='W/m2', solar_feature_units='kW/m2',
                night_when_elevation_degrees_lte=0., daylight='lit_fraction_of_elapsed_hour',
                observed_source='original_station_radiation', action_effects=False)


@dataclass(frozen=True)
class WeatherStep:
    at: datetime
    outdoor_f: float
    radiation_wm2: float


@dataclass(frozen=True)
class CurvePath:
    states: tuple


@dataclass(frozen=True)
class NativeHallway:
    coefficients: tuple
    geometry: object
    expected_series_sha256: str

    def __post_init__(self):
        from astro_geometry_series import NativeGeometrySeries
        if (type(self.geometry) is not NativeGeometrySeries or
                self.geometry.sha256 != self.expected_series_sha256):
            raise ValueError('original native hallway geometry required')
        validate_coefficients(self.coefficients)

    def rollout(self, *, origin_at, air_f, mass_f, forcings, guard=lambda: None):
        """Advance at hourly boundaries. Integrate partial hours for the private trace."""
        from thermal_model.installed_shade_dynamics import _temperature, _utc
        at = _utc(origin_at)
        air, mass = _temperature(air_f), _temperature(mass_f)
        if type(forcings) is not tuple or len(forcings) not in range(12, 289, 12):
            raise ValueError('one to twenty-four complete forecast hours required')
        states = []
        for start in range(0, len(forcings), 12):
            steps = []
            for row in forcings[start:start+12]:
                guard()
                at += STEP
                if type(row) is not WeatherStep or _utc(row.at) != at:
                    raise ValueError('contiguous weather-only series required')
                if type(row.radiation_wm2) not in (float, int) or not 0 <= row.radiation_wm2 <= 1600:
                    raise ValueError('complete original radiation required')
                steps.append((_temperature(row.outdoor_f), row.radiation_wm2,
                              self.geometry.elevation_sin(at) > 0))
            # Each substep contributes one twelfth of the response at the
            # start of this hour. Never look ahead for a partial-hour trace.
            a, m = air, mass
            for outside, sun, lit in steps[:-1]:
                x, y = transition(self.coefficients, air, mass, (outside, sun/1000 if lit else 0., lit))
                a += (x-air)/12
                m += (y-mass)/12
                states.append((_temperature(a), _temperature(m)))
            air, mass = predict(self.coefficients, air, mass, [hourly(steps)])[0]
            states.append((air, mass))
        return CurvePath(tuple(states))


def validate_coefficients(values):
    if (type(values) is not tuple or len(values) != 10 or
            any(type(x) not in (float, int) or not lo <= x <= hi
                for x, lo, hi in zip(values, LOWER, UPPER))):
        raise ValueError('bounded fitted hallway response required')
