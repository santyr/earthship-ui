"""Alter one radiation assumption at a time on retained issue geometry.

Only this offline sensitivity needs the optional development wheels. The site
resource and forecasts retain their original weather. No observed condition,
thermal fit or current meter sample enters the reconstruction.
"""
from dataclasses import replace
from math import fsum, isclose
import argparse
import os
from pathlib import Path
from time import monotonic

from household.codec import canonical, identity
from household.glazing import collect
from household.solar_planes import transpose
from household.solar_resource import SolarResource
from household.weather_originals import retained_input_reads
from household_pv_model import electrical_response, array_plane
from household_pv_components import array_projection
from review_clear_day import incidence
from review_heat_transfer import specification_at_review
from review_solar_resource import inputs, require


def open_horizon(parts, plane):
    return [transpose(p.sun.raw,p.sun.elevation,p.sun.azimuth,plane,
                      total_fallback=p.sun.fallback is not None) for p in parts]


def sky_only(parts, plane, native):
    """Replace only the sky. Keep the direction cosine, terrain, beam and ground fixed."""
    import pandas as pd
    import pvlib
    require(pvlib.__version__=='0.16.2', 'expected the pinned diagnostic library')
    active = [i for i,p in enumerate(parts) if p.sun.elevation>0]
    if not active:
        return native
    selected = [parts[i].sun for i in active]
    require(all(p.optical_support is None for p in selected), 'unsupported low-sun decomposition')
    times = pd.DatetimeIndex([p.end for p in selected])
    sun = pd.DataFrame(dict(apparent_zenith=[90.-p.elevation for p in selected],
                            azimuth=[p.azimuth for p in selected]),index=times)
    light = pd.DataFrame({f:[getattr(p.raw,f) for p in selected] for f in ('dni','ghi','dhi')}, index=times)
    adjusted = incidence(plane,sun,light,[p.visible for p in selected])['terrain']
    rows = list(native)
    for i, alternative in zip(active, adjusted, strict=True):
        rows[i] = replace(rows[i],sky=alternative.sky*plane.sky_view)
    return rows


def integrate(parts, windows, panels, glass, raw):
    # A true gap withholds the complete total. Keep the available integral.
    masked = []
    watts, heat, array_flux, admitted = [],[],[],[]
    for x,w,p in zip(parts,windows,panels,strict=True):
        sun = x.sun
        if sun.optical_support:
            masked.append(x.seconds)
            continue
        h = x.seconds / 3_600_000
        energy = collect(glass,w)
        watts.append(electrical_response(raw['array'],raw['assumptions'],p.total,
                                          sun.temperature_f,sun.wind_mph)['potential_dc_w']*h)
        heat.append(energy.unshaded_w_th_m2*glass.area_m2*h)
        admitted.append(energy.incident_w_m2*h)
        array_flux.append(p.total*h)
    seconds = fsum(v.seconds for v in parts)
    gaps = fsum(masked)
    supported = dict(glass_kwh_m2=fsum(admitted), array_kwh_m2=fsum(array_flux),
                     raw_kwh_dc=fsum(watts), potential_kwh_th=fsum(heat))
    return dict(covered_seconds=seconds-gaps, unsupported_seconds=gaps,
                complete=None if gaps else supported, on_supported=supported if seconds>gaps else None)


def assess(case, glass, guard, *, anisotropic=True):
    engine = SolarResource()
    raw = case['selected_raw']
    panel = array_plane(raw['array'], raw['assumptions'])
    trials, sources = {}, {}
    for total in (False,True):
        guard()
        name = 'total_only' if total else 'native'
        w = engine.prepare(**case['near'], guard=guard, force_total_only=total)
        data = w.intervals
        pv = array_projection(engine, w, array=raw['array'], assumptions=raw['assumptions'], guard=guard)
        if not total:
            require(canonical(pv)==canonical(raw),'selected original projection differs')
        pair = (glass.plane,panel)
        panes, array = [engine.project(w,plane,guard=guard) for plane in pair]
        result = integrate(data,panes,array,glass,raw)
        if result['complete']:
            require(isclose(result['complete']['raw_kwh_dc'],pv['potential_pv_kwh'],abs_tol=1e-9,rel_tol=0.),
                    'receiver response changed')
        trials[name] = result
        sources[name] = dict(solar=w.solar_resource_id, raw_pv=pv['projection_sha256'],
            horizontal_kwh_m2=fsum(p.sun.horizontal_input*p.seconds for p in data)/3_600_000,
            pre_mask_kwh_m2=fsum(p.sun.raw.ghi*p.seconds for p in data)/3_600_000,
            local_kwh_m2=fsum(p.sun.local.ghi*p.seconds for p in data)/3_600_000,
            darkness_kwh_m2=fsum(p.sun.dark_residual_w_m2*p.seconds for p in data)/3_600_000,
            fallback_seconds=fsum(p.seconds for p in data if p.sun.fallback))
        if not total:
            guard()
            trials['without_terrain'] = integrate(data,*(open_horizon(data,f) for f in pair),glass,raw)
            if anisotropic:
                guard()
                trials['hay_davies'] = integrate(data,sky_only(data,glass.plane,panes),
                                                  sky_only(data,panel,array),glass,raw)
    counts = engine.counts()
    require(counts['windows']==2 and sources['total_only']['solar']!=sources['native']['solar'],
            'case identity lost')
    guard()
    result = dict(schema='earthship-sky-method-review/v1', state=case['state'], bundle=case['bundle'],
                  sources=sources, trials=trials, owner_counts=counts, glazing=glass.configuration_id,
                  authority='sensitivity_only', measured=False, automatic_actuation=False)
    return dict(result, digest=identity(result))


def main():
    from household_cycle_pressure import PublicationHeadroom
    from household_cycle import CycleGuard
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('store',type=Path)
    p.add_argument('state')
    args = p.parse_args()
    require(os.statvfs(args.store).f_flag & os.ST_RDONLY,'expected mounted originals')
    guard = CycleGuard(PublicationHeadroom().check,deadline=monotonic()+24)
    guard()
    with retained_input_reads():
        case = inputs(args.store,args.state,lambda _path=None:guard())
    body = canonical(assess(case,specification_at_review(),guard))
    require(len(body)<16384,'bounded output required')
    guard()
    print(body.decode())


if __name__ == '__main__':
    main()
