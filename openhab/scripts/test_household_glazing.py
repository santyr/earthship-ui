from pathlib import Path
import json
from math import fsum

import pytest

from household.glazing import aperture_flux, geometry, specification, effective_area, collect
from household.solar_planes import Incident
from household.solar_resource import SolarResource
from test_site_sunlight import inputs, check

ROOT = Path(__file__).resolve().parents[1]


def load():
    return tuple(json.loads((ROOT / (name + ".json")).read_bytes())
                 for name in ("household-glazing", "shade-observation-inventory"))


def test_individual_clear_area_heat_and_diffuse_reference():
    config, inventory = load()
    glass = specification(config, inventory, observed_geometry=config["geometry"])
    assert glass.area_m2 == pytest.approx(47.23603456, abs=1e-10)
    normal = collect(glass, Incident(1., 1000., 0., 0.))
    assert normal.incident_w_m2 == 1000
    assert normal.unshaded_w_th_m2*glass.area_m2/1000 == pytest.approx(35.8994, abs=.00005)
    assert normal.unshaded_w_th_m2*glass.area_m2/12000 == pytest.approx(2.9916, abs=.00005)
    diffuse = collect(glass, Incident(0., 0., 100., 0.))
    assert diffuse.unshaded_w_th_m2*glass.area_m2/1000 == pytest.approx(3.1129, abs=.00005)
    assert glass.shgc(0.) == 0
    assert glass.shgc(.5) == pytest.approx(.639)
    config["glazing"]["beam_shgc"][0] = .71
    config["individual_openings"]["shade-2"] = dict(config["clear_opening"], width_in=16.)
    revised = specification(config, inventory)
    assert revised.area_m2 == pytest.approx(glass.area_m2 - 1.81677056/2)
    assert revised.shgc(1.) == .71
    assert revised.configuration_id != glass.configuration_id and glass.shgc(1.) == .760


def test_four_zones_add_without_double_counting_or_imputing_motion():
    glass = specification(*load())
    positions = {a.shade_id: 100 for a in glass.apertures}
    opened = effective_area(glass, positions, covered_fraction=None)
    assert sum(opened.values()) == pytest.approx(glass.area_m2)
    for zone, count in zip(("kitchen", "living", "bathroom", "bedroom"), (8, 9, 4, 5)):
        assert opened[zone] == pytest.approx(count*1.81677056)
    positions["shade-1"] = 75.
    partial = effective_area(glass, positions, covered_fraction=None)
    assert partial["kitchen"] is None and partial["living"] == opened["living"]
    assert effective_area(glass, positions, covered_fraction=0.)["kitchen"] == pytest.approx(7.75*1.81677056)
    assert effective_area(glass, positions, covered_fraction=1.) == opened
    positions["shade-1"] = None
    assert effective_area(glass, positions, covered_fraction=0.)["kitchen"] is None
    del positions["shade-2"]
    with pytest.raises(ValueError):
        effective_area(glass, positions, covered_fraction=0.)


def test_private_geometry_remains_closed_and_duplicate_slots_are_refused():
    config, inventory = load()
    v2 = config["geometry"]
    v1 = dict(v2, schema="earthship-advice-glazing/v1")
    with pytest.raises(ValueError):
        geometry(v1)
    del v1["front_overhang"]
    assert geometry(v1) == geometry(v2) == (165., 64.5)
    with pytest.raises(ValueError):
        specification(config, inventory, observed_geometry=dict(v2, azimuth_degrees=175.))
    with pytest.raises(ValueError):
        specification(dict(config, geometry=v1), inventory)
    inventory["slots"][5] = inventory["slots"][0]
    with pytest.raises(ValueError):
        specification(config, inventory)


def test_historical_glazing_requires_explicit_reconstruction():
    owner = SolarResource()
    resource = owner.prepare(**inputs())
    glass = specification(*load())
    with pytest.raises(ValueError):
        aperture_flux(owner, resource, glass, guard=check, reconstruction=False)
    rows = aperture_flux(owner, resource, glass, guard=check, reconstruction=True)
    assert fsum(x.unshaded_w_th_m2 for x in rows) > 0
    assert owner.counts()["planes"] == 1


def test_extended_retains_prefix_and_aperture_heat_balance():
    from datetime import timedelta
    from household.solar_receivers import glazing_response, join_resources
    glass = specification(*load())
    owner = SolarResource()
    args = inputs()
    boundary = args["start"]+timedelta(hours=1)
    near = owner.prepare(**dict(args, end=boundary))
    ref = near.reference()
    forecast = glazing_response(owner, near, glass, guard=check, reconstruction=True)
    ext = owner.prepare(**dict(args, start=boundary))
    later = glazing_response(owner, ext, glass, guard=check, reconstruction=True)
    original = join_resources(near, None, boundary=boundary)
    extended = join_resources(near, ext, boundary=boundary)
    assert original["near"] == extended["near"] == near.solar_resource_id
    assert ref == near.reference()
    assert owner.counts()["reconstructions"] == 3
    for data, window in ((forecast, near), (later, ext)):
        assert data["solar_resource_id"] == window.solar_resource_id
        assert data["stored_heat_kwh_th"] is data["admitted_heat_kwh_th"] is None
        h, = data["hours"]
        assert not h["gaps"] and h["coverage_seconds"] == 3600
        t = h["totals"]
        assert t["unshaded_heat"] == pytest.approx(t["beam_kwh_th"] + t["sky_kwh_th"] + t["ground_kwh_th"])
        assert t["shade_low"] == pytest.approx(.75*t["unshaded_heat"])
        assert t["incident_kwh"] > t["unshaded_heat"]
    with pytest.raises(ValueError):
        join_resources(near, near, boundary=boundary)
    with pytest.raises(ValueError):
        join_resources(near, ext, boundary=boundary+timedelta(seconds=1))


def test_optical_support_rejects_unsupported_beam_and_any_nonzero_night_heat():
    from dataclasses import replace
    from household.solar_receivers import summarize_heat
    from native_solar_fixtures import geometry
    owner = SolarResource()
    window = owner.prepare(**dict(inputs(), positions=geometry(count=60, elevation=-15)))
    sun = window.intervals[0].sun
    assert sun.dark_residual_w_m2 > 0
    assert replace(sun, elevation=2., raw=replace(sun.raw, dni=2001.)).optical_support
    glass = specification(*load())
    fluxes = list(aperture_flux(owner, window, glass, guard=check, reconstruction=True))
    fluxes[0] = replace(fluxes[0], direct_w_th_m2=1.)
    with pytest.raises(ValueError, match='nighttime'):
        summarize_heat(window, fluxes, glass, reconstruction=True)
