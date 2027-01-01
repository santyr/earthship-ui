"""Native and benchmark PV responses to a common sunlight window.

The source-hour reconstruction conserves SSRD/FDIR before terrain. Every
consumer uses the same five-minute/hour-boundary segments and interpolated
point weather. This path supplies potential array DC, never device authority.
"""
from collections import Counter
from datetime import datetime, time, timedelta
from math import fsum
from types import MappingProxyType
from zoneinfo import ZoneInfo

from household.evidence import utc
from household.codec import identity
from household_pv_model import (
    ASSUMPTIONS as LEGACY_ASSUMPTIONS, _array, _assumptions, _number,
    array_plane, electrical_response, simulate_storage,
)
from household.solar_planes import Irradiance, transpose
from household.solar_resource import SolarResource, point_weather as _point
from weather_learning.solar_components import BIN, METHOD

__all__ = ["ASSUMPTIONS", "MODEL_RULE", "BENCHMARK_RULE", "array_power_components",
           "project_window_components", "array_projection", "storage_from_components", "interval_baseline_components",
           "integrate_array_components", "_point"]

MODEL_RULE='native_fdir_ssrd_isotropic_faiman_proxy_pvwatts_dc_v2'
BENCHMARK_RULE='ending_hour_erbs_isotropic_faiman_interpolated_point_weather_v2'
ASSUMPTIONS=MappingProxyType(dict(LEGACY_ASSUMPTIONS,model=MODEL_RULE))


def _parameters(value):
    if not isinstance(value,dict) and not isinstance(value,type(ASSUMPTIONS)):
        raise ValueError('explicit component PV assumptions required')
    if value.get('model')!=MODEL_RULE:raise ValueError('component PV method identity required')
    return _assumptions(dict(value,model=LEGACY_ASSUMPTIONS['model']))


def array_power_components(*,array,ghi_wm2,dni_wm2,dhi_wm2,elevation_degrees,
                           azimuth_degrees,temp_f,wind_mph,assumptions=ASSUMPTIONS):
    """Transpose already terrain-masked components with incumbent electrical rules."""
    array=_array(array);p=_parameters(assumptions)
    ghi=_number(ghi_wm2,0,2000);dni=_number(dni_wm2,0,2000);dhi=_number(dhi_wm2,0,2000)
    elevation=_number(elevation_degrees,-90,90);azimuth=_number(azimuth_degrees,0,360)
    incident=transpose(Irradiance(ghi,dni,dhi),elevation,azimuth,array_plane(array,p))
    return dict(electrical_response(array,p,incident.total,temp_f,wind_mph),
                dni_wm2=dni,dhi_wm2=dhi)


def project_window_components(*,array,forecast,positions,start,end,timezone_name,horizon_profile=None,
                              assumptions=ASSUMPTIONS,force_total_only=False,solar=None,guard=lambda:None):
    """Integrate a complete requested window; missing full source hours fall back.

    Point weather uses each original geometry bin's right endpoint, split at
    source hours. Slicing a segment never changes that segment's power. This
    makes training intervals and fractional daily/serving windows comparable.
    force_total_only is the matched experiment benchmark on exactly this grid.
    """
    # A standalone historical query owns one independent cold opportunity.
    if solar is None:
        solar = SolarResource()
    start, end = utc(start), utc(end)
    window = solar.prepare(forecast=forecast, positions=positions, start=start, end=end,
                           timezone_name=timezone_name, horizon_profile=horizon_profile,
                           force_total_only=force_total_only, guard=guard)
    return array_projection(solar, window, array=array, assumptions=assumptions, guard=guard)


def array_projection(solar, window, *, array, assumptions=ASSUMPTIONS, guard):
    """Respond to one owned window, with no path back to weather selection."""
    array = _array(array)
    p = _parameters(assumptions)
    projected = solar.project(window, array_plane(array, p), guard=guard)
    reference = window.reference()
    start, end = window.intervals[0].start, window.intervals[-1].end
    timezone_name = reference["policy"]["timezone"]
    force_total_only = reference["policy"]["total_only"]
    evidence_class = reference["evidence"]
    zone = ZoneInfo(timezone_name)
    midnight = datetime.combine(start.astimezone(zone).date()+timedelta(days=1),
                                time.min, zone).astimezone(start.tzinfo)
    fallbacks = Counter(b["fallback"] for b in reference["blocks"] if b["fallback"] is not None)
    native = len(reference["blocks"]) - sum(fallbacks.values())
    steps, details, energies, horizontal, today = [], [], [], [], []
    missing_wind = False
    blocked = 0
    sun_windows = []
    sun_start = None
    for part, plane in zip(window.intervals, projected, strict=True):
        sun, at, right = part.sun, part.start, part.end
        if sun.visible and sun_start is None:
            sun_start = at
        if not sun.visible and sun_start is not None:
            sun_windows.append(dict(start=sun_start.isoformat(), end=at.isoformat()))
            sun_start = None
        if sun.horizon is not None and 0 < sun.elevation <= sun.horizon:
            blocked += 1
        power = electrical_response(array, p, plane.total, sun.temperature_f, sun.wind_mph)
        elapsed = part.seconds/3600000
        energy = power["potential_dc_w"]*elapsed
        steps.append(dict(start=at.isoformat(), end=right.isoformat(), potential_pv_kwh=energy))
        details.append(dict(start=at.isoformat(), end=right.isoformat(),
            method="native_components" if sun.fallback is None else "total_only_fallback",
            reason=sun.fallback, raw_ghi_w_m2=sun.horizontal_input,
            potential_dc_w=power["potential_dc_w"], dni_wm2=sun.local.dni,
            dhi_wm2=sun.local.dhi, poa_wm2=plane.total))
        energies.append(energy)
        horizontal.append(sun.horizontal_input*elapsed)
        if at < midnight:
            today.append(power["potential_dc_w"]*max(0., (min(right, midnight)-at).total_seconds())/3600000)
        missing_wind = missing_wind or power["missing_wind_assumption_used"]
    if sun_start is not None:sun_windows.append(dict(start=sun_start.isoformat(),end=end.isoformat()))
    out=dict(schema='earthship-household-component-pv/v1',model_rule=BENCHMARK_RULE if force_total_only else MODEL_RULE,reconstruction_method=METHOD,
        benchmark='total_only' if force_total_only else 'native_with_total_only_fallback',
        evidence_class=evidence_class,prospective_score=False,
        origin=start.isoformat(),through=end.isoformat(),horizon_hours=(end-start).total_seconds()/3600,
        timezone=timezone_name,forecast_sha256=reference['forecast_sha256'],geometry_sha256=reference['geometry_sha256'],
        horizon_sha256=reference['policy']['terrain'],array=array,assumptions=dict(assumptions),
        potential_pv_kwh=fsum(energies),remaining_today_potential_kwh=fsum(today),
        forecast_horizontal_irradiation_kwh_m2=fsum(horizontal),steps=steps,segments=details,
        source_support=dict(native_hours=native,fallback_hours=sum(fallbacks.values()),fallback_reasons=dict(fallbacks)),
        direct_sun_windows=sun_windows,terrain_blocked_geometry_steps=blocked,
        terrain_rule='direct_beam_and_direct_ground_reflection_mask_diffuse_sky_view_unmodeled',
        missing_wind_assumption_used=missing_wind,
        prediction_target='modeled_potential_array_DC_after_assumed_losses_before_acceptance',
        measured_irradiance_used=False,physical_calibration_qualified=False,captured_pv_kwh=None,automatic_actuation=False)
    out['projection_sha256']=identity(out)
    return out


def integrate_array_components(*,array,forecast,positions,origin,horizon_hours,timezone_name,horizon_profile=None,
                               assumptions=ASSUMPTIONS,force_total_only=False):
    if type(horizon_hours) is not int or not 1<=horizon_hours<=24:raise ValueError('bounded storage/PV horizon required')
    return project_window_components(array=array,forecast=forecast,positions=positions,start=origin,
        end=utc(origin)+timedelta(hours=horizon_hours),timezone_name=timezone_name,horizon_profile=horizon_profile,
        assumptions=assumptions,force_total_only=force_total_only)


def interval_baseline_components(*,array,forecast,positions,start,end,horizon_profile=None,timezone_name='UTC',
                                 assumptions=ASSUMPTIONS,force_total_only=False):
    if not timedelta(0)<utc(end)-utc(start)<=BIN:raise ValueError('bounded historical pair interval required')
    result=project_window_components(array=array,forecast=forecast,positions=positions,start=start,end=end,
        timezone_name=timezone_name,horizon_profile=horizon_profile,assumptions=assumptions,force_total_only=force_total_only)
    return dict(baseline_w=result['potential_pv_kwh']*3600000/(utc(end)-utc(start)).total_seconds(),
        baseline_rule=result['model_rule'],benchmark=result['benchmark'],forecast_sha256=result['forecast_sha256'],projection_sha256=result['projection_sha256'],
        source_support=result['source_support'],physical_calibration_qualified=False,automatic_actuation=False)


def storage_from_components(pv_projection,*,initial_soc_pct,nominal_bank_kwh,load_ac_w):
    if (not isinstance(pv_projection,dict) or pv_projection.get('schema')!='earthship-household-component-pv/v1' or
            pv_projection.get('model_rule') not in (MODEL_RULE,BENCHMARK_RULE) or
            pv_projection.get('projection_sha256')!=identity({k:v for k,v in pv_projection.items() if k!='projection_sha256'})):
        raise ValueError('original component PV projection required')
    result=simulate_storage(steps=pv_projection['steps'],initial_soc_pct=initial_soc_pct,
        nominal_bank_kwh=nominal_bank_kwh,load_ac_w=load_ac_w)
    result.update(pv_model_rule=pv_projection['model_rule'],pv_projection_sha256=pv_projection['projection_sha256'],
        source_support=pv_projection['source_support'],end_soc_pct=result['trajectory'][-1]['nominal_soc_pct'])
    return result
