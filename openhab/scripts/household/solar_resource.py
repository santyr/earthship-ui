"""One bounded, issue-scoped WeatherNext sunlight owner.

Callers supply the selected forecast and original right-endpoint Astro bins.
No network, policy, browser, mutable clock, model selection or equipment calls.
The issue reference binds provenance separately from the numerical hour keys.
"""
from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from datetime import datetime, timedelta
from threading import RLock
from zoneinfo import ZoneInfo

from .codec import canonical, identity, loads
from .forecast_graph import NumericalCache
from .solar_planes import Irradiance, Plane, transpose, total_only, number
from household_solar_horizon import horizon_height
from weather_learning.contracts import instant
from weather_learning.evidence import utc
from weather_learning.solar_components import BIN, METHOD, _geometry, reconstruct_hour
from weather_learning.solar_experiment import validate_component_input

SCHEMA = "earthship-site-sunlight/v1"
ALGORITHM = (METHOD, "erbs_spencer_fallback/v1", "isotropic/v1", "terrain_direct_and_ground/v1")
HOUR = timedelta(hours=1)
# One origin, near and extended inputs, three sensitivities and a total-only
# reference. Limit both the number of independent requests and actual work.
MAX_PLANES = 8
MAX_WINDOWS = 96


@dataclass(frozen=True, slots=True)
class Sun:
    start: datetime
    end: datetime
    elevation: float
    azimuth: float
    horizon: float | None
    raw: Irradiance
    local: Irradiance
    horizontal_input: float
    fallback: str | None
    temperature_f: float
    wind_mph: float | None

    @property
    def visible(self):
        return self.elevation > (self.horizon or 0.)

    @property
    def terrain_loss_wm2(self):
        return self.raw.ghi - self.local.ghi if self.horizon is not None and not self.visible else 0.

    @property
    def optical_support(self):
        if self.raw.dni > 2000:
            return "low_sun_fallback_outside_component_support"
        return None

    @property
    def dark_residual_w_m2(self):
        """Keep the original total-only night residual out of either receiver."""
        return self.horizontal_input if self.elevation <= 0 else 0.


@dataclass(frozen=True, slots=True)
class Slice:
    start: datetime
    end: datetime
    sun: Sun
    block: str

    @property
    def seconds(self):
        return (self.end - self.start).total_seconds()


@dataclass(frozen=True, slots=True)
class Window:
    solar_resource_id: str
    manifest: bytes
    intervals: tuple[Slice, ...]

    def reference(self):
        return dict(loads(self.manifest), solar_resource_id=self.solar_resource_id)


def point_weather(rows, times, at):
    """Original point interpolation at the unsliced bin endpoint."""
    index = bisect_left(times, at)
    if index == 0 or index == len(times):
        raise ValueError("original point weather bracket required")
    left, right = rows[index-1], rows[index]
    weight = (at-times[index-1]).total_seconds()/3600
    temp = number(left["tempF"], -150, 180)*(1-weight) + number(right["tempF"], -150, 180)*weight
    wind = None if left["windMph"] is None or right["windMph"] is None else (
        number(left["windMph"], 0, 250)*(1-weight) + number(right["windMph"], 0, 250)*weight)
    return temp, wind


def _next_hour(at):
    return at.replace(minute=0, second=0, microsecond=0) + HOUR


def _reconstruct(hour, positions, rows, skyline, zone, benchmark):
    """Reconstruct before clipping. Never renormalize a partial source hour."""
    times = [instant(r["at"]) for r in rows]
    solar = rows[-1]["solar"]
    if tuple(times) != (hour-HOUR, hour):
        raise ValueError("unique original ending-hour point brackets required")
    if benchmark:
        result = {"reason": "total_only_benchmark"}
    else:
        result = reconstruct_hour(start=hour-HOUR, end=hour,
            total_j_m2=solar["total_j_m2"], direct_j_m2=solar["direct_j_m2"],
            positions=positions, horizon_profile=skyline, include_horizon=True)
    reason = result["reason"]
    pieces = []
    for i, position in enumerate(positions):
        stop = instant(position["at"])
        start, end = max(hour-HOUR, stop-BIN), min(hour, stop)
        if end <= start:
            raise ValueError("non-overlapping original solar position")
        temp, wind = point_weather(rows, times, end)
        elevation = position["elevation_degrees"]
        azimuth = position["azimuth_degrees"]
        if reason is None:
            p = result["segments"][i]
            if start != instant(p["start"]) or end != instant(p["end"]):
                raise ValueError("original solar bin differs")
            horizon = p["horizon_degrees"]
            raw = Irradiance(p["raw_ghi_w_m2"], p["raw_dni_w_m2"], p["raw_dhi_w_m2"])
            local = Irradiance(p["ghi_w_m2"], p["dni_w_m2"], p["dhi_w_m2"])
            original = raw.ghi
        else:
            horizon = None if skyline is None else horizon_height(skyline, azimuth)
            original = rows[-1]["radiationWm2"]
            raw, local = total_only(original, elevation, end.astimezone(zone).timetuple().tm_yday,
                                    horizon is not None and elevation <= horizon)
        pieces.append(Sun(start, end, elevation, azimuth, horizon, raw, local, original,
                          reason, temp, wind))
    return tuple(pieces)


class SolarResource:
    """Disposed with the opportunity. Cache hits still need source and clock checks."""

    @classmethod
    def for_cache(cls, cache):
        """All selected component owners of the same opportunity share one sky."""
        if not isinstance(cache, NumericalCache):
            raise ValueError("the numerical opportunity cache is required")
        resource = vars(cache).get("_solar_resource")
        if resource is None:
            resource = vars(cache).setdefault("_solar_resource", cls(cache=cache))
        if type(resource) is not cls or resource._cache is not cache:
            raise ValueError("different solar opportunity")
        return resource

    def __init__(self, *, cache=None):
        if cache is not None and not isinstance(cache, NumericalCache):
            raise ValueError("one bounded household opportunity cache required")
        self._cache = NumericalCache() if cache is None else cache
        self._lock = RLock()
        self._issue = None
        self._hours = {}
        self._planes = set()
        self._windows = {}
        self._projection_count = 0

    def counts(self):
        with self._lock:
            return dict(reconstructions=len(self._hours), planes=len(self._planes),
                        transpositions=self._projection_count, windows=len(self._windows),
                        component_bytes=self._cache.component_bytes, component_entries=self._cache.component_entries)

    def prepare(self, *, forecast, positions, start, end, timezone_name, horizon_profile,
                guard, force_total_only=False):
        guard()
        if type(force_total_only) is not bool:
            raise ValueError("explicit weather case and benchmark required")
        forecast, evidence = validate_component_input(forecast)
        start, end = utc(start), utc(end)
        origin = instant(forecast["origin"])
        if not origin <= start < end <= origin+timedelta(hours=forecast["horizon_hours"]):
            raise ValueError("requested window outside original forecast horizon")
        if _geometry(positions, start, end) is None:
            raise ValueError("complete requested native geometry required")
        zone = ZoneInfo(timezone_name)
        issue = (origin, identity(forecast["site"]))
        position_times = [instant(r["at"]) for r in positions]
        rows = forecast["rows"]
        times = [instant(r["at"]) for r in rows]
        horizon_id = None if horizon_profile is None else identity(horizon_profile)
        policy = dict(algorithm=ALGORITHM, site=issue[1], timezone=timezone_name,
                      terrain=horizon_id, total_only=force_total_only, weather_case=forecast.get("recipe"),
                      scenario_policy=forecast.get("policy", {}).get("policy_sha256"))
        parent = forecast.get("original_forecast", forecast)
        refs = []
        pieces = []
        at = start
        with self._lock:
            if self._issue is not None and self._issue != issue:
                raise ValueError("one original solar issue and site required")
            self._issue = issue
            while at < end:
                guard()
                hour = _next_hour(at)
                i = bisect_left(times, hour)
                bracket = rows[i-1:i+1]
                pos = positions[bisect_right(position_times, hour-HOUR):bisect_left(position_times, hour+BIN)]
                key = identity(dict(policy=policy, points=bracket, positions=pos))
                if key not in self._hours:
                    pieces_in_hour = _reconstruct(hour, pos, bracket, horizon_profile, zone,
                                                  force_total_only)
                    # Charge an entire source block and its lazily added planes.
                    # Conservative allowances cover slotted rows, floats, UTC
                    # endpoints, dict slots and repeated references.
                    self._cache.charge_components(entries=1, storage_bytes=1024+1280*len(pieces_in_hour))
                    self._hours[key] = (pieces_in_hour, {})
                block, _ = self._hours[key]
                stop = min(hour, end)
                for sun in block:
                    lo, hi = max(at, sun.start), min(stop, sun.end)
                    if lo >= hi:
                        continue
                    if lo != at:
                        raise ValueError("solar source gap or overlap")
                    pieces.append(Slice(lo, hi, sun, key))
                    at = hi
                if at != stop:
                    raise ValueError("missing original solar segment")
                solar = bracket[1]["solar"]
                refs.append(dict(block=key, end=hour, source=solar["source_digest"],
                                 grid=solar["grid_sha256"], total_j_m2=solar["total_j_m2"],
                                 direct_j_m2=solar["direct_j_m2"], fallback=block[0].fallback))
            receipt = dict(schema=SCHEMA, start=start, end=end, origin=origin,
                evidence=evidence, forecast_sha256=forecast["forecast_sha256"],
                geometry_sha256=identity(positions),
                weather_selection=forecast["snapshot_sha256"], issued_at=forecast["issued_at"],
                captured_at=forecast["captured_at"], available_by=parent.get("available_by"),
                parent_forecast=parent["forecast_sha256"],
                policy=policy, blocks=refs, source_seconds=3600, integration_seconds=300,
                units="J/m2 source, W/m2 flux, deg, degF, mph, elapsed seconds",
                correction="none", terrain="unobstructed_sensitivity" if horizon_id is None else "direct_only",
                calibration_qualified=False, automatic_actuation=False)
            pin = identity(receipt)
            if pin not in self._windows:
                if len(self._windows) >= MAX_WINDOWS:
                    raise ValueError("solar opportunity window budget exhausted")
                raw = canonical(receipt)
                self._cache.charge_components(entries=1, storage_bytes=len(raw)+512+256*len(pieces))
                self._windows[pin] = Window(pin, raw, tuple(pieces))
            result = self._windows[pin]
        guard()
        return result

    def selected(self, *, origin, end, forecast, geometry, terrain, guard):
        """Resolve the exact original energy window without acquisition or inference."""
        guard()
        with self._lock:
            accepted = []
            for window in self._windows.values():
                ref = window.reference()
                if (ref['start'] == ref['origin'] == origin and ref['end'] == end
                        and ref['forecast_sha256'] == forecast and ref['geometry_sha256'] == geometry
                        and ref['policy']['terrain'] == terrain and ref['policy']['total_only'] is False):
                    accepted.append(window)
            if len(accepted) != 1:
                raise ValueError('unique original sunlight window unavailable')
        guard()
        return accepted[0]

    def resolve(self, reference, *, guard):
        guard()
        with self._lock:
            if not isinstance(reference, dict) or not isinstance(reference.get("solar_resource_id"), str):
                raise ValueError("original solar reference required")
            selected = self._windows.get(reference["solar_resource_id"])
            if selected is None or canonical(reference) != canonical(selected.reference()):
                raise ValueError("stale or mismatched original solar reference")
        guard()
        return selected

    def project(self, window, plane, *, guard):
        guard()
        if type(plane) is not Plane or type(window) is not Window:
            raise ValueError("one owned solar window and plane required")
        result = []
        with self._lock:
            if self._windows.get(window.solar_resource_id) is not window:
                raise ValueError("different or unverified solar resource")
            if plane not in self._planes and len(self._planes) >= MAX_PLANES:
                raise ValueError("receiving plane budget exhausted")
            self._planes.add(plane)
            for part in window.intervals:
                sun = part.sun
                projections = self._hours[part.block][1]
                if plane not in projections:
                    self._cache.charge_components(entries=0, storage_bytes=384)
                    projections[plane] = {}
                cache = projections[plane]
                if sun.start not in cache:
                    incident = transpose(sun.local, sun.elevation, sun.azimuth, plane,
                                         total_fallback=sun.fallback is not None)
                    self._cache.charge_components(entries=0, storage_bytes=288)
                    cache[sun.start] = incident
                    self._projection_count += 1
                result.append(cache[sun.start])
        guard()
        return tuple(result)
