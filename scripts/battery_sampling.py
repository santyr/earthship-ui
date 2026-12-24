"""Offline sampling sensitivity using validated BMS persistence intervals."""
from datetime import timedelta
from math import fsum, isfinite
import re

from review_multiday_scores import stamp
from multiday_minima import percent


def audit(hours):
    """Input comes from validate_source and build_soc_intervals for each UTC hour."""
    if not 1 <= len(hours) <= 336:
        raise ValueError('bounded hourly review required')
    origin = stamp(hours[0]['at'])
    if origin.minute or origin.second or origin.microsecond:
        raise ValueError('whole UTC hours required')
    identity = set()
    samples, lows, durations, conserve = {}, {}, [], []
    for index, hour in enumerate(hours):
        at = origin + timedelta(hours=index)
        if stamp(hour['at']) != at:
            raise ValueError('explicitly mark every missing hour')
        if hour.get('missing') is True:
            if set(hour) != {'missing', 'at'}:
                raise ValueError('ambiguous missing hour')
            continue
        if len(hour['segments']) > 1000 or not re.fullmatch('[a-f0-9]{64}', hour['source']):
            raise ValueError('expected bounded original source')
        last = 0
        for start, end, soc, stream in hour['segments']:
            if (any(type(v) not in (float, int) or not isfinite(v) for v in (start, end))
                    or not last <= start < end <= 3600 or not re.fullmatch('[a-f0-9]{64}', stream)):
                raise ValueError('invalid persisted interval')
            last = end
            identity.add((hour['item'], stamp(hour['bank']), stream))
            if len(identity) != 1 or stamp(hour['bank']) > at + timedelta(seconds=start):
                raise ValueError('review one bank and stream at a time')
            percent(soc)
            durations.append(end-start)
            if soc < 30:
                conserve.append(end-start)
            if start <= 15 < end:
                samples[index] = soc
            # The first 15 seconds belong to the preceding sample window.
            if start < 15:
                lows[index-1] = min(soc, lows.get(index-1, soc))
            if end > 15:
                lows[index] = min(soc, lows.get(index, soc))
    differences = [min(v, samples[i+1])-lows[i] for i, v in samples.items() if i+1 in samples]
    return dict(hours=len(hours), segments=len(durations), sampled=len(samples),
                uncovered_seconds=round(len(hours)*3600-fsum(durations), 6),
                observed_conserve_seconds=fsum(conserve),
                observed_min=min(lows.values(), default=None), hourly_min=min(samples.values(), default=None),
                paired_hours=len(differences), lower_between_samples=sum(x > 0 for x in differences),
                largest_hidden_drop=max((max(0, x) for x in differences), default=None))
