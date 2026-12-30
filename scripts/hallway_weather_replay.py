"""Offline weather substitutions for a previously verified hallway issue."""

from hallway_curves import STEP, NativeHallway, WeatherStep
from thermal_model.installed_shade_dynamics import _utc


def compare_weather(model, *, origin, air_f, mass_f, issued, measured, published, assessed_at, guard):
    """Replay an exact published prefix before substituting later observations.

    Callers verify the archive records, clocks, sensor epochs and coverage and
    align the observed buckets to the forecast steps. Both inputs use the same
    geometry, five-minute endpoint labels and model. No fitting or scoring of
    a forecast against information that arrived after issuance occurs here.
    """
    guard()
    issue = _utc(origin)
    assessed = _utc(assessed_at)
    if (type(model) is not NativeHallway or type(issued) is not tuple
            or type(measured) is not tuple or len(issued) not in range(12, 289, 12)
            or len(issued) != len(measured) or assessed < issue + len(issued) * STEP):
        raise ValueError('paired, mature hours of native weather required')
    hours = len(issued) // 12
    if (type(published) is not tuple or len(published) != hours
            or any(type(p) is not tuple or len(p) != 2
                   or any(type(x) not in (float, int) for x in p) for p in published)):
        raise ValueError('complete published air and wall endpoints required')

    def run(rows):
        guard()
        result = model.rollout(origin_at=issue, air_f=air_f, mass_f=mass_f,
                               forcings=rows, guard=guard)
        return result.states[11::12]

    original = run(issued)
    if original != published:
        raise ValueError('original prediction does not reproduce')

    # The native rollout also checks contiguity and the units' physical range.
    both = run(measured)
    outside = tuple(WeatherStep(f.at, obs.outdoor_f, f.radiation_wm2)
                    for f, obs in zip(issued, measured, strict=True))
    sunlight = tuple(WeatherStep(f.at, f.outdoor_f, obs.radiation_wm2)
                     for f, obs in zip(issued, measured, strict=True))
    paths = dict(issued=original, outdoor=run(outside), irradiance=run(sunlight), both=both)
    guard()
    return dict(replay_kind='retrospective_weather_substitution', hours=hours,
                issue=issue.isoformat(), assessment=assessed.isoformat(), paths=paths,
                automatic_actuation=False, promotion_allowed=False)
