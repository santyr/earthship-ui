"""Align one verified glass projection with the shade study, without a new sky."""
from math import fsum
from .glazing import Collection
from .shade_search import Period, Weather, HOUR, STEP
from .solar_resource import Window

TERMS = ('incident_w_m2', 'direct_w_th_m2', 'diffuse_w_th_m2', 'ground_w_th_m2')


def study_weather(window, light, *, internal_kw, guard):
    """Use complete, unscaled intervals. Known outdoor temperature on both boundaries.

    The local rule for this simulation is a constant incidental heat gain
    and an exposed envelope. It does not identify the ground temperature.
    Energy and exterior forcing are averaged over the exact overlaps first.
    """
    if (not isinstance(window, Window) or not window.intervals or
            not 288 <= len(light) == len(window.intervals) <= 576):
        raise ValueError('complete bounded daylight and night intervals required')
    start = window.intervals[0].start
    stop = start + 24*HOUR
    if window.intervals[-1].end != stop:
        raise ValueError('one elapsed day of weather required')
    periods = []
    j = 0
    for i in range(288):
        if i % 24 == 0:
            guard()
        t = start + i*STEP
        end = t + STEP
        rows = []
        while t < end:
            if j >= len(light) or not isinstance(light[j], Collection):
                raise ValueError('unsupported optics')
            s = window.intervals[j]
            if (not s.start <= t < s.end or j and s.start != window.intervals[j-1].end
                    or not s.sun.start <= s.start < s.end <= s.sun.end):
                raise ValueError('missing or overlapping glass intervals')
            up_to = min(end, s.end)
            rows.append(((up_to-t)/STEP, light[j], s.sun.temperature_f))
            if up_to == s.end:
                j += 1
            t = up_to
        light_mean = Collection(*(fsum(part*getattr(value, name) for part, value, _ in rows) for name in TERMS))
        outdoor = (fsum(part*temp for part, _, temp in rows)-32)*5/9
        periods.append(Period(light_mean, outdoor, outdoor, internal_kw))
    if j != len(light):
        raise ValueError('unconsumed sunlight interval')
    return Weather(start, window.solar_resource_id, tuple(periods))
