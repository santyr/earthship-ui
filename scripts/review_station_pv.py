"""Offline association of measured PV input with daylight station buckets."""
from collections import defaultdict
from datetime import timedelta
from math import isfinite
from statistics import correlation, mean

from household.charge_learning import retrospective_phase_windows
from household.state_fields import clock
from review_pv_exclusions import validated_hours


def summarize(pairs):
    light, power = zip(*pairs)
    variable = len(set(light)) > 1 and len(set(power)) > 1
    return dict(count=len(light), mean_wm2=mean(light), mean_input_w=mean(power),
                pearson=correlation(light, power) if variable and len(light) >= 4 else None)


def compare(lines, daylight, events, through):
    """One contiguous daylight session, with verified station medians indexed by UTC start."""
    hours = validated_hours(lines)
    start, stop = min(hours), max(hours) + timedelta(hours=1)
    if stop - start != timedelta(hours=len(hours)) or len(hours) > 24 or len(events) > 40000:
        raise ValueError('one contiguous session and bounded phase history required')
    windows = iter(retrospective_phase_windows(events, start=start.isoformat(),
                   end=stop.isoformat(), through=through))
    window = next(windows)
    groups = defaultdict(list)
    for hour in sorted(hours):
        for at, row in sorted(hours[hour][1].items()):
            sun = daylight.get(at)
            if type(sun) not in (float, int) or not isfinite(sun) or not 0 <= sun <= 1600:
                raise ValueError('missing or invalid daylight measurement')
            while clock(window['end']) <= at:
                window = next(windows)
            bracket = window['bracket']
            phase = 'unknown'
            if bracket:
                phase = ('transition' if clock(bracket['right']) < at + timedelta(minutes=5)
                         else bracket['phase'])
            pair = (sun, row['input_w'])
            groups['all'].append(pair)
            groups[phase].append(pair)
    return {key: summarize(pairs) for key, pairs in groups.items()}
