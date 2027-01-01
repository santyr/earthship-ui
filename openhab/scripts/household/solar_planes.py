"""Site horizontal irradiance and receiver projection. All angles are degrees.

Raw WeatherNext direct is horizontal energy. Only the separately identified
total-only fallback below uses the incumbent Erbs/Spencer decomposition.
"""
from dataclasses import dataclass
from math import cos, pi, sin, isfinite


def number(value, low, high):
    if type(value) not in (float, int) or not isfinite(value) or not low <= value <= high:
        raise ValueError("finite physical quantity outside supported bounds")
    return float(value)


@dataclass(frozen=True, slots=True)
class Plane:
    azimuth: float
    tilt: float
    albedo: float = .20
    beam_visibility: float = 1.
    sky_view: float = 1.
    ground_view: float = 1.

    def __post_init__(self):
        number(self.azimuth, 0, 360)
        number(self.tilt, 0, 90)
        for value in (self.albedo, self.beam_visibility, self.sky_view, self.ground_view):
            number(value, 0, 1)


@dataclass(frozen=True, slots=True)
class Irradiance:
    """W/m² after the common skyline. Unmasked values are retained separately."""
    ghi: float
    dni: float
    dhi: float


@dataclass(frozen=True, slots=True)
class Incident:
    cosine: float
    beam: float
    sky: float
    ground: float

    @property
    def total(self):
        return self.beam + self.sky + self.ground


NIGHT = Irradiance(0., 0., 0.)


def total_only(ghi, elevation, day_of_year, blocked):
    """Return pre-terrain and local irradiance using the original PV fallback."""
    ghi = number(ghi, 0, 2000)
    elevation = number(elevation, -90, 90)
    doy = number(day_of_year, 1, 366)
    if type(blocked) is not bool:
        raise ValueError("explicit terrain visibility required")
    if elevation <= 0:
        return NIGHT, NIGHT
    zenith_cos = sin(elevation * (pi / 180))
    angle = 2 * pi * (doy - 1) / 365
    extra = 1366.1 * (1.00011 + .034221*cos(angle) + .00128*sin(angle)
                      + .000719*cos(2*angle) + .000077*sin(2*angle))
    kt = min(1., max(0., ghi / (extra * max(zenith_cos, .065))))
    if kt <= .22:
        diffuse = 1 - .09*kt
    elif kt <= .8:
        diffuse = .9511 - .1604*kt + 4.388*kt**2 - 16.638*kt**3 + 12.336*kt**4
    else:
        diffuse = .165
    dhi = diffuse*ghi
    dni = (ghi - dhi) / zenith_cos
    if elevation < 3 or dni < 0:
        dni, dhi = 0., ghi
    raw = Irradiance(ghi, dni, dhi)
    if blocked:
        dni = 0.
    return raw, Irradiance(dhi + dni*zenith_cos, dni, dhi)


def incidence(elevation, azimuth, facing, tilt, *, component_rounding=False):
    """Cosine on a front face. Tilts are from horizontal, azimuths clockwise."""
    def angle(degrees):
        return degrees * pi / 180 if component_rounding else degrees * (pi / 180)

    el, beta = angle(elevation), angle(tilt)
    if elevation <= 0:
        return 0.
    return max(0., sin(el)*cos(beta) + cos(el)*sin(beta)*cos(angle(azimuth-facing)))


def transpose(light, elevation, azimuth, plane, *, total_fallback=False):
    """One isotropic transposition for every distinct receiving surface.

    Preserve the order of degree conversion in both audited numerical paths.
    Visibility factors are local to the receiver and cannot alter the sky.
    """
    if not isinstance(plane, Plane) or not isinstance(light, Irradiance) or type(total_fallback) is not bool:
        raise ValueError("declared receiving plane and horizontal components required")
    elevation = number(elevation, -90, 90)
    azimuth = number(azimuth, 0, 360)
    ghi = number(light.ghi, 0, 2000 + 1e-6)
    dhi = number(light.dhi, 0, 2000)
    # Preserve the unqualified low-sun Erbs reference in the incumbent only.
    dni = number(light.dni, 0, 40000 if total_fallback else 2000)
    if elevation <= 0:
        if ghi or dni or dhi:
            raise ValueError("nighttime components must be zero")
        return Incident(0., 0., 0., 0.)

    def angle(degrees):
        return degrees * (pi/180) if total_fallback else degrees * pi/180

    el, beta = angle(elevation), angle(plane.tilt)
    projection = max(0., sin(el))
    if abs(ghi - (dhi + dni*projection)) > max(1e-6, ghi*1e-9):
        raise ValueError("consistent horizontal components required")
    mu = incidence(elevation, azimuth, plane.azimuth, plane.tilt, component_rounding=not total_fallback)
    return Incident(max(0., min(1., mu)),
                    max(0., dni*mu)*plane.beam_visibility,
                    dhi*(1+cos(beta))/2*plane.sky_view,
                    ghi*plane.albedo*(1-cos(beta))/2*plane.ground_view)
