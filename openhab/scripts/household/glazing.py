"""Incident, potential and conditional solar heat. No inference of actual storage."""
from dataclasses import dataclass
from datetime import date
from math import acos, degrees, fsum
from .codec import canonical, identity
from .solar_planes import Plane, Incident, number
from .state_fields import clock

ZONES = ("kitchen", "living", "bathroom", "bedroom")


def _closed(value, fields):
    if not isinstance(value, dict) or set(value) != set(fields.split()):
        raise ValueError("closed glazing specification required")


def geometry(value):
    """Accept the strict historical advice shape without inventing an overhang."""
    fields = "schema azimuth_degrees tilt_from_horizontal_degrees basis"
    if isinstance(value, dict) and value.get("schema") == "earthship-advice-glazing/v2":
        fields += " front_overhang"
        if value.get("front_overhang") is not False:
            raise ValueError("only confirmed no-overhang geometry is supported")
    _closed(value, fields)
    if value["schema"] not in ("earthship-advice-glazing/v1", "earthship-advice-glazing/v2") or value["basis"] != "operator_report":
        raise ValueError("explicit operator glazing geometry required")
    return (number(value["azimuth_degrees"], 0, 360), number(value["tilt_from_horizontal_degrees"], 0, 90))


@dataclass(frozen=True, slots=True)
class Aperture:
    shade_id: str
    zone: str
    area_m2: float


@dataclass(frozen=True, slots=True)
class Glass:
    configuration_id: str
    effective_at: str
    apertures: tuple[Aperture, ...]
    plane: Plane
    beam_shgc: tuple[float, ...]
    diffuse_shgc: float
    daylight_open_pct_estimate: float
    covered_heat_fraction: float | None

    @property
    def area_m2(self):
        return fsum(a.area_m2 for a in self.apertures)

    def shgc(self, cosine):
        angle = degrees(acos(number(cosine, 0, 1)))
        i = min(int(angle/10), 8)
        f = (angle - i*10) / 10
        return self.beam_shgc[i]*(1-f) + self.beam_shgc[i+1]*f


def specification(config, inventory, *, observed_geometry=None):
    """Bind the version and uncommissioned slots. No channels are discovered here."""
    _closed(config, "schema effective_at confirmed_on source inventory geometry clear_opening individual_openings "
                    "glazing albedo albedo_basis daylight_open_pct_estimate covered_heat_fraction "
                    "physical_calibration_qualified automatic_actuation")
    _closed(inventory, "schema hardware_expectation automatic_actuation slots")
    if (config["schema"] != "earthship-glazing-assumptions/v1" or
            inventory["schema"] != "earthship-shade-observation-inventory/v1" or
            config["inventory"] != inventory["schema"] or config["physical_calibration_qualified"] is not False or
            inventory["automatic_actuation"] is not False or config["automatic_actuation"] is not False):
        raise ValueError("versioned analysis-only physical assumptions required")
    if clock(config["effective_at"]).date() < date.fromisoformat(config["confirmed_on"]):
        raise ValueError("cannot precede confirmation")
    azimuth, tilt = geometry(config["geometry"])
    if observed_geometry is not None:
        geometry(observed_geometry)
        if canonical(observed_geometry) != canonical(config["geometry"]):
            raise ValueError("installed advice geometry and glazing assumptions differ")
    if config["geometry"].get("front_overhang") is not False:
        raise ValueError("overhang unknown")
    plane = Plane(azimuth, tilt, config["albedo"])
    curve = config["glazing"]
    _closed(curve, "source angle_step_degrees beam_shgc hemispherical_shgc uncertainty")
    if any(not isinstance(text, str) or not 1 <= len(text) <= 128 for text in (
            curve["source"], curve["uncertainty"], config["source"], config["albedo_basis"])):
        raise ValueError("documented optical sources and uncertainty required")
    if (curve["angle_step_degrees"] != 10 or not isinstance(curve["beam_shgc"], list)
            or len(curve["beam_shgc"]) != 10 or curve["beam_shgc"][-1] != 0):
        raise ValueError("complete ten degree SHGC table through grazing required")
    angles = tuple(number(x, 0, 1) for x in curve["beam_shgc"])
    diffuse = number(curve["hemispherical_shgc"], 0, 1)
    default, individual = config["clear_opening"], config["individual_openings"]
    slots = inventory["slots"]
    if not isinstance(slots, list) or len(slots) != 26 or not isinstance(individual, dict):
        raise ValueError("all 26 window slots required")
    apertures = []
    for i, row in enumerate(slots, 1):
        _closed(row, "shade_id zone commissioned device_mapping")
        key = row["shade_id"]
        if key != f"shade-{i}" or row["zone"] not in ZONES or row["commissioned"] is not False or row["device_mapping"] is not None:
            raise ValueError("one uncommissioned slot for each physical aperture required")
        spec = individual.get(key, default)
        _closed(spec, "width_in slope_length_in includes_frames uncertainty")
        if spec["includes_frames"] is not False or not isinstance(spec["uncertainty"], str) or not spec["uncertainty"]:
            raise ValueError("clear area and its uncertainty required")
        area = number(spec["width_in"], .1, 300) * number(spec["slope_length_in"], .1, 300) * .0254**2
        apertures.append(Aperture(key, row["zone"], area))
    if set(individual) - {a.shade_id for a in apertures} or {a.zone for a in apertures} != set(ZONES):
        raise ValueError("unmatched opening or missing zone")
    through = config["covered_heat_fraction"]
    pin = identity(dict(config=config, inventory=inventory))
    return Glass(pin, config["effective_at"], tuple(apertures), plane, angles, diffuse,
                 number(config["daylight_open_pct_estimate"], 0, 100),
                 None if through is None else number(through, 0, 1))


@dataclass(frozen=True, slots=True)
class Collection:
    incident_w_m2: float
    direct_w_th_m2: float
    diffuse_w_th_m2: float
    ground_w_th_m2: float

    @property
    def unshaded_w_th_m2(self):
        return self.direct_w_th_m2 + self.diffuse_w_th_m2 + self.ground_w_th_m2


def collect(glass, light):
    """One optical evaluation per distinct plane. Isotropic diffuse includes no separate sun disk."""
    if not isinstance(light, Incident):
        raise ValueError("one original glass-plane projection required")
    return Collection(light.total, light.beam*glass.shgc(light.cosine),
                      light.sky*glass.diffuse_shgc, light.ground*glass.diffuse_shgc)


def effective_area(glass, positions, *, covered_fraction):
    """Transmitting area per zone for an explicit hypothetical cover state.

    An unmeasured covered fraction is never interpreted as black or transparent.
    The caller can deliberately supply both endpoints for a sensitivity bound.
    """
    if not isinstance(positions, dict) or set(positions) != {a.shade_id for a in glass.apertures}:
        raise ValueError("one declared opening per aperture required")
    if covered_fraction is not None:
        covered_fraction = number(covered_fraction, 0, 1)
    terms = {key: [] for key in ZONES}
    for a in glass.apertures:
        pct = positions[a.shade_id]
        if pct is None:
            terms[a.zone].append(None)
            continue
        fraction = number(pct, 0, 100)/100
        if fraction == 1.:
            terms[a.zone].append(a.area_m2)
        elif covered_fraction is None:
            terms[a.zone].append(None)
        else:
            terms[a.zone].append(a.area_m2*(fraction+(1-fraction)*covered_fraction))
    return {k: None if None in values else fsum(values) for k, values in terms.items()}


def aperture_flux(owner, window, glass, *, guard, reconstruction):
    """No SHGC or weather re-evaluation inside a shade search."""
    if type(reconstruction) is not bool or not reconstruction and window.intervals[0].start < clock(glass.effective_at):
        raise ValueError("later glazing assumptions require a labeled reconstruction")
    surface = owner.project(window, glass.plane, guard=guard)
    outputs = []
    for part, plane in zip(window.intervals, surface, strict=True):
        reason = part.sun.optical_support
        outputs.append(None if reason else collect(glass, plane))
    guard()
    return tuple(outputs)
