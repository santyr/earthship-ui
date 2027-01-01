"""Bind each receiving surface to one selected, immutable solar resource."""
from datetime import timedelta
from math import fsum
from .codec import identity
from .glazing import aperture_flux, effective_area
from .solar_resource import Window


def summarize_heat(window, fluxes, glass, *, reconstruction):
    """Hour totals from elapsed seconds. Report any unsupported glass coverage."""
    if not isinstance(window, Window) or len(fluxes) != len(window.intervals) or type(reconstruction) is not bool:
        raise ValueError("one glass calculation per solar segment required")
    first = window.intervals[0].start
    final = window.intervals[-1].end
    openings = {a.shade_id: glass.daylight_open_pct_estimate for a in glass.apertures}
    low_area = fsum(effective_area(glass, openings, covered_fraction=0.).values())
    cursor = first
    hours = []
    i = 0
    while cursor < final:
        end = min(cursor+timedelta(hours=1), final)
        at = cursor
        values = []
        dark = []
        gaps = set()
        while at < end:
            part, flux = window.intervals[i], fluxes[i]
            if not part.start <= at < part.end:
                raise ValueError("solar interval gap or duplication")
            right = min(end, part.end)
            seconds = (right-at).total_seconds()
            if part.sun.elevation <= 0:
                if flux is None or flux.incident_w_m2 != 0 or flux.unshaded_w_th_m2 != 0:
                    raise ValueError("nighttime receiver must have zero incident and transmitted sunlight")
                dark.append((seconds, seconds*part.sun.dark_residual_w_m2))
            if flux is None:
                gaps.add(part.sun.optical_support or "unknown_glass_support")
            else:
                values.append((seconds, flux, part.sun.terrain_loss_wm2))
            at = right
            if at == part.end:
                i += 1

        def integrate(name, area=1.):
            return fsum(elapsed*getattr(flux, name)*area for elapsed, flux, _ in values)/3_600_000

        hour = dict(start=cursor, end=end, coverage_seconds=fsum(s for s, _, _ in values),
                    night_seconds=fsum(s for s, _ in dark),
                    unallocated_dark_j_m2=fsum(j for _, j in dark),
                    gaps=sorted(gaps), totals=None)
        if not gaps:
            hour["totals"] = dict(
                glass_poa=integrate("incident_w_m2"),
                incident_kwh=integrate("incident_w_m2", glass.area_m2),
                beam_kwh_th=integrate("direct_w_th_m2", glass.area_m2),
                sky_kwh_th=integrate("diffuse_w_th_m2", glass.area_m2),
                ground_kwh_th=integrate("ground_w_th_m2", glass.area_m2),
                terrain_loss_kwh_m2=fsum(s*w for s, _, w in values)/3_600_000,
                unshaded_heat=integrate("unshaded_w_th_m2", glass.area_m2),
                shade_low=integrate("unshaded_w_th_m2", low_area))
        hours.append(hour)
        cursor = end
    return dict(schema="earthship-glass-potential/v1", solar_resource_id=window.solar_resource_id,
                glazing_id=glass.configuration_id, reconstruction=reconstruction,
                shade_open_pct_assumption=glass.daylight_open_pct_estimate, hours=hours,
                shade_low_definition="specified_opening_and_full_rejection_on_covered_fraction",
                admitted_heat_kwh_th=None, stored_heat_kwh_th=None, automatic_actuation=False)


def glazing_response(owner, window, glass, *, guard, reconstruction):
    flux = aperture_flux(owner, window, glass, guard=guard, reconstruction=reconstruction)
    result = summarize_heat(window, flux, glass, reconstruction=reconstruction)
    result["response_id"] = identity(result)
    return result


def join_resources(near, extension, *, boundary):
    """Trace a common forecast selection without stretching an old run across a seam."""
    windows = [near] if extension is None else [near, extension]
    if any(type(w) is not Window or not w.intervals for w in windows):
        raise ValueError("owned near and extended sunlight windows required")
    if near.intervals[-1].end != boundary:
        raise ValueError("original prefix boundary required")
    first = near.reference()
    if extension is not None:
        other = extension.reference()
        if (extension.intervals[0].start != boundary or any(
                other[k] != first[k] for k in ("origin", "policy", "evidence"))):
            raise ValueError("solar issue, numerical policy, or seam differs")
    lineage = dict(schema="earthship-shared-solar-selection/v1", origin=first["origin"],
                   start=near.intervals[0].start, until=windows[-1].intervals[-1].end, seam=boundary,
                   near=near.solar_resource_id, extended=extension.solar_resource_id if extension else None,
                   automatic_actuation=False)
    lineage["selection_id"] = identity(lineage)
    return lineage
