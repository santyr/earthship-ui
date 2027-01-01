"""Distinguish unsupported source radiation from geometric darkness on HOME."""
import argparse
from collections import Counter, defaultdict
from datetime import timedelta
from math import fsum, isclose
import os
from pathlib import Path
from time import perf_counter

from household.codec import canonical, loads
from household.glazing import aperture_flux, specification
from household.solar_resource import SolarResource
from household.state_fields import clock
from household.weather_originals import retained_input_reads
from review_solar_resource import inputs, require, CONFIG

HOUR = timedelta(hours=1)


def support(forecast, window, flux):
    hours = {clock(r['at']):r for r in forecast['rows']}
    selected = defaultdict(list)
    times = Counter()
    beam_j = diffuse_j = 0.
    for p,x in zip(window.intervals,flux,strict=True):
        sun = p.sun
        end = p.start.replace(minute=0,second=0,microsecond=0)+HOUR
        selected[end].append((p,x))
        times[sun.fallback or 'full_components'] += p.seconds
        times['night' if sun.elevation<=0 else 'blocked' if not sun.visible else 'unblocked'] += p.seconds
        times['optics_supported' if x else 'optics_gap'] += p.seconds
        if sun.elevation<=0:
            require((not x or x.unshaded_w_th_m2 == 0) and sun.local.ghi == 0, 'nonzero night projection')
        beam_j += (sun.raw.ghi-sun.raw.dhi)*p.seconds
        diffuse_j += sun.raw.dhi*p.seconds
    rows = []
    for end, pairs in selected.items():
        sec = fsum(p.seconds for p,_ in pairs)
        raw = hours[end]['solar']
        integral = fsum(p.sun.raw.ghi*p.seconds for p,_ in pairs)
        reasons = sorted(set(p.sun.fallback or 'components' for p,_ in pairs))
        if reasons == ['components'] and sec == 3600:
            require(isclose(integral,raw['total_j_m2'],abs_tol=.001,rel_tol=1e-9),
                    'component hour lost horizontal energy')
        rows.append(dict(end=end,seconds=sec,source_j_m2=raw['total_j_m2'],
                         direct_j_m2=raw['direct_j_m2'],total_input_w_m2=hours[end]['radiationWm2'],
                         reconstructed_j_m2=integral,methods=reasons,
                         dark_seconds=fsum(p.seconds for p,_ in pairs if p.sun.elevation<=0),
                         dark_raw_j_m2=fsum(p.seconds*p.sun.horizontal_input for p,_ in pairs if p.sun.elevation<=0),
                         unsupported_seconds=fsum(p.seconds for p,x in pairs if x is None)))
    return dict(resource=window.solar_resource_id,times=dict(times),hours=rows,beam_j_m2=beam_j,
                diffuse_j_m2=diffuse_j,automatic_actuation=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('store',type=Path)
    p.add_argument('state')
    args = p.parse_args()
    end = perf_counter()+15

    def guard(_path=None):
        if perf_counter()>=end:
            raise TimeoutError('solar support study')
    require(os.statvfs(args.store).f_flag & os.ST_RDONLY,'originals must be mounted read-only')
    with retained_input_reads():
        case = inputs(args.store,args.state,guard)
    owner = SolarResource()
    glass = specification(loads((CONFIG/'household-glazing.json').read_bytes()),
                          loads((CONFIG/'shade-observation-inventory.json').read_bytes()))
    w = owner.prepare(**case['near'],guard=guard)
    flux = aperture_flux(owner,w,glass,guard=guard,reconstruction=True)
    result = support(case['near']['forecast'],w,flux)
    result.update(state=case['state'], parent=case['bundle'], glazing=glass.configuration_id)
    guard()
    print(canonical(result).decode())


if __name__ == '__main__':
    main()
