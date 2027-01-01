"""Independent, offline seasonal sensitivities using the common glass and DC response.

Use the issuing runtime's verified archived native site and terrain. Print
only aggregate diagnostics, never coordinates. The clear sky and Hay-Davies
transposition are diagnostic assumptions, separate from live weather and
native geometry. No model is trained or selected.
"""
from dataclasses import replace
from datetime import datetime, timedelta
from math import fsum, isfinite
from zoneinfo import ZoneInfo
from pathlib import Path
import argparse
import os

from household.codec import loads, canonical, identity
from household.glazing import specification, collect
from household.solar_planes import Incident
from household_solar_horizon import horizon_height
from household_pv_model import electrical_response, ASSUMPTIONS, array_plane

DATES = ('2026-03-20', '2026-06-21', '2026-09-22', '2026-12-21')
POLICY = dict(altitude_m=1950, linke=2.309, wind_m_s=2., air_c=(-5, 5), minutes=1, sky='ineichen',
              high_reflectance=0.60, transposition='haydavies', terrain='direct_and_horizontal_beam_reflection_only')


def weather(site, day, profile):
    import pvlib
    import pandas as pd

    if day not in DATES or site['timezone'] != 'America/Denver':
        raise ValueError('one named local reference day required')
    location = pvlib.location.Location(site['latitude'], site['longitude'], tz=site['timezone'],
                                       altitude=POLICY['altitude_m'])
    tz = ZoneInfo(site['timezone'])
    d = datetime.fromisoformat(day).replace(tzinfo=tz)
    times = pd.date_range(d, d+timedelta(days=1), inclusive='left', freq='min')
    sun = location.get_solarposition(times)
    sky = location.get_clearsky(times, model=POLICY['sky'], solar_position=sun, linke_turbidity=POLICY['linke'])
    return sun, sky, [el > horizon_height(profile, float(az))
                      for el, az in zip(sun.apparent_elevation, sun.azimuth, strict=True)]


def incidence(plane, sun, sky, visible):
    """Keep identical diffuse sky in both calculations, even behind the ridge."""
    import pvlib.irradiance as pv

    az = sun.azimuth
    zenith = sun.apparent_zenith
    angles = plane.tilt, plane.azimuth
    poa = pv.get_total_irradiance(*angles, zenith, az, sky.dni, sky.ghi, sky.dhi,
                                  dni_extra=pv.get_extra_radiation(sun.index), albedo=plane.albedo,
                                  model=POLICY['transposition'])
    blocked_ground = pv.get_ground_diffuse(plane.tilt, sky.dhi, albedo=plane.albedo)
    cosine = pv.aoi_projection(*angles, zenith, az)
    opened, terrain = [], []
    for ok, cos, beam, diffuse, ground, ground_diffuse in zip(
            visible, cosine, poa.poa_direct, poa.poa_sky_diffuse, poa.poa_ground_diffuse,
            blocked_ground, strict=True):
        if not all(isfinite(v) for v in (cos, beam, diffuse, ground, ground_diffuse)):
            raise ValueError('nonfinite reference support')
        normal = min(1., max(float(cos), 0.))
        full = Incident(normal, float(beam), float(diffuse), float(ground))
        opened.append(full)
        terrain.append(full if ok else Incident(normal, 0., float(diffuse), float(ground_diffuse)))
    return dict(open_horizon=opened, terrain=terrain)


def reflected(rows, base, alternative):
    """Vary ground reflectance only. Keep direct and sky flux fixed."""
    if not 0 < base <= 1 or not 0 <= alternative <= 1:
        raise ValueError('bounded known albedo required')
    return [replace(row, ground=row.ground*alternative/base) for row in rows]


def summarize(glass, array, windows, panels, times, *, guard):
    if not len(windows) == len(panels) == len(times) == 1440:
        raise ValueError('one complete representative day required')
    heat_parts = []
    gain = []
    incoming = []
    potential = {t: [] for t in POLICY['air_c']}
    for i, (aperture, panel) in enumerate(zip(windows, panels, strict=True)):
        if i % 120 == 0:
            guard()
        heat = collect(glass, aperture)
        if not 0 <= heat.unshaded_w_th_m2 <= heat.incident_w_m2 + 1e-8:
            raise ValueError('impossible optical gain')
        heat_parts.append(heat)
        gain.append(heat.unshaded_w_th_m2*glass.area_m2)
        incoming.append(heat.incident_w_m2*glass.area_m2)
        for temp in potential:
            watts = electrical_response(array, ASSUMPTIONS, panel.total, temp*9/5+32,
                                        POLICY['wind_m_s']/.44704)['potential_dc_w']
            potential[temp].append(watts)
    peak = max(gain)
    parts = {term: fsum(getattr(h, term+'_w_th_m2') for h in heat_parts)*glass.area_m2/60000
             for term in ('direct', 'diffuse', 'ground')}
    return dict(components_kwh_th=parts, incident_kwh=fsum(incoming)/60000, heat_kwh_th=fsum(gain)/60000,
                peak_kw_th=peak/1000, peak_at=times[gain.index(peak)].isoformat(),
                array_kwh_m2=fsum(p.total for p in panels)/60000,
                potential_kwh_dc={str(t): fsum(v)/60000 for t, v in potential.items()})


def assess(site, profile, array, glass, guard):
    import pvlib
    if pvlib.__version__ != '0.16.2':
        raise ValueError('pvlib 0.16.2 comparison runtime required')
    report = dict(schema='earthship-clear-day-reference/v1', pvlib=pvlib.__version__, policy=POLICY,
                  glazing_id=glass.configuration_id, array_id=identity(array), terrain_id=identity(profile),
                  days={}, authority='illustration_only', automatic_actuation=False)
    for day in DATES:
        guard()
        sun, sky, visible = weather(site, day, profile)
        w = incidence(glass.plane, sun, sky, visible)
        panel = array_plane(array, ASSUMPTIONS)
        p = incidence(panel, sun, sky, visible)
        for samples, plane in ((p, panel), (w, glass.plane)):
            samples['terrain_high_reflectance'] = reflected(samples['terrain'], plane.albedo,
                                                             POLICY['high_reflectance'])
        report['days'][day] = {k:summarize(glass, array, w[k], p[k], sun.index, guard=guard) for k in w}
    guard()
    return report


def main():
    from review_solar_resource import inputs, CONFIG
    from household.weather_originals import retained_input_reads
    from household_cycle_pressure import PublicationHeadroom
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('store', type=Path)
    p.add_argument('state_id')
    args = p.parse_args()
    if not os.statvfs(args.store).f_flag & os.ST_RDONLY:
        raise ValueError('read-only original issue mount required')
    resources = PublicationHeadroom()

    def guard(_path=None):
        resources.check()

    with retained_input_reads():
        original = inputs(args.store, args.state_id, guard)
    near = original['near']
    panel = original['selected_raw']['array']
    glass = specification(loads((CONFIG/'household-glazing.json').read_bytes()),
                          loads((CONFIG/'shade-observation-inventory.json').read_bytes()))
    result = assess(near['forecast']['site'], near['horizon_profile'], panel, glass, guard)
    print(canonical(result).decode())


if __name__ == '__main__':
    main()
