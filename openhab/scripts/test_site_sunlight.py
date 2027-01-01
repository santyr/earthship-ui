"""The owner must share work, even under races and after an interrupted read."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from math import fsum

import pytest

from household import solar_resource as site
from household.solar_planes import Plane, Irradiance, transpose
from household_pv_components import project_window_components
from native_solar_fixtures import ARRAY, HORIZON, geometry
from test_component_pv_model import ORIGIN, forecast

ARRAY_PLANE = Plane(180., 30.)
GLASS = Plane(165., 64.5)


def check():
    pass


def inputs(*, hours=2, direct=1080000):
    return dict(forecast=forecast(hours=hours, direct=direct), positions=geometry(count=60),
                start=ORIGIN, end=ORIGIN+timedelta(hours=hours), timezone_name="UTC",
                horizon_profile=HORIZON, guard=check)


def test_cold_parallel_pv_glass_retries_and_replay(monkeypatch):
    calls, planes = [], []
    reconstruct, project = site.reconstruct_hour, site.transpose

    def counted(**kwargs):
        calls.append(kwargs["end"])
        return reconstruct(**kwargs)

    def projected(*args, **kwargs):
        planes.append(args[3])
        return project(*args, **kwargs)

    monkeypatch.setattr(site, "reconstruct_hour", counted)
    monkeypatch.setattr(site, "transpose", projected)
    owner = site.SolarResource()
    args = inputs()
    prefix = owner.prepare(**dict(args, end=ORIGIN+timedelta(minutes=47)))
    first = owner.project(prefix, GLASS, guard=check)
    before = prefix.manifest

    def request(i):
        window = owner.prepare(**args)
        plane = ARRAY_PLANE if i % 2 else GLASS
        return window, owner.project(window, plane, guard=check)

    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(request, range(12)))
    window = results[0][0]
    assert prefix.manifest == before
    assert all(current is window for current, _ in results)
    assert results[0][1][:len(first)] == first
    assert len(calls) == len(set(calls)) == 3
    assert len(planes) == 2*len(window.intervals)
    pv = project_window_components(**args, array=ARRAY, solar=owner)
    assert [r["poa_wm2"] for r in pv["segments"]] == [p.total for p in results[1][1]]
    assert len(calls) == 3 and len(planes) == 2*len(window.intervals)
    assert owner.resolve(window.reference(), guard=check) is window
    other = site.SolarResource()
    with pytest.raises(ValueError):
        other.project(window, GLASS, guard=check)
    same = other.prepare(**args)
    assert same.manifest == window.manifest
    assert same.intervals == window.intervals
    assert len(calls) == 6
    broken = window.reference()
    broken["blocks"][0]["source"] = "0"*64
    with pytest.raises(ValueError):
        owner.resolve(broken, guard=check)


def test_same_hour_conserved_at_arbitrary_cut_and_shifted_source_bins():
    owner = site.SolarResource()
    args = inputs()
    args["positions"] = geometry(start=ORIGIN-timedelta(hours=1)+timedelta(seconds=15), count=60)
    stop = ORIGIN+timedelta(minutes=33, seconds=7)
    whole = owner.prepare(**args)
    left = owner.prepare(**dict(args, end=stop))
    right = owner.prepare(**dict(args, start=stop))

    def integral(rows):
        return fsum(p.sun.raw.ghi*p.seconds for p in rows)

    assert integral(whole.intervals) == pytest.approx(integral(left.intervals)+integral(right.intervals))
    assert integral(whole.intervals) == pytest.approx(3600000)
    assert owner.counts()["reconstructions"] == 3
    assert all(a.end == b.start for a, b in zip(whole.intervals, whole.intervals[1:]))
    assert sum(x.seconds for x in whole.intervals) == 7200
    assert owner.project(left, GLASS, guard=check)[-1] is owner.project(right, GLASS, guard=check)[0]


def test_failure_gap_and_deadline_never_substitute_a_previous_window():
    owner = site.SolarResource()
    args = inputs()
    selected = owner.prepare(**args)
    checks = []

    def stop():
        checks.append(True)
        if len(checks) == 2:
            raise TimeoutError("expired")

    with pytest.raises(TimeoutError):
        owner.prepare(**dict(args, guard=stop))
    with pytest.raises(ValueError):
        owner.prepare(**dict(args, positions=args["positions"][:22]+args["positions"][23:]))
    with pytest.raises(ValueError):
        owner.prepare(**dict(args, positions=list(reversed(args["positions"]))))
    assert owner.prepare(**args) is selected
    assert owner.counts()["reconstructions"] == 3


def test_shared_irradiance_not_double_corrected():
    owner = site.SolarResource()
    from test_household_weather_scenarios import POLICY
    from weather_learning.scenarios import stress_cases
    args = inputs(hours=1)
    args["horizon_profile"] = [dict(p, elevation_degrees=30.) for p in HORIZON]
    selected = owner.prepare(**args)
    assert all(not p.sun.visible and p.sun.local.dni == 0. and
               p.sun.local.ghi == p.sun.raw.dhi and p.sun.terrain_loss_wm2 > 0
               for p in selected.intervals)
    _, reduced, warm = stress_cases(forcing=args["forecast"], policy=POLICY)
    cloudy = owner.prepare(**dict(args, forecast=reduced))
    bright = owner.prepare(**dict(args, forecast=warm))
    assert selected.solar_resource_id != cloudy.solar_resource_id
    for plane in (ARRAY_PLANE, GLASS):
        old = owner.project(selected, plane, guard=check)
        new = owner.project(cloudy, plane, guard=check)
        assert all(a.beam == b.beam == 0 and a.total > 0 and b.total == .5*a.total
                   for a, b in zip(old, new))
    assert bright.intervals[0].sun.temperature_f == pytest.approx(selected.intervals[0].sun.temperature_f + 5.4)
    assert owner.counts()["reconstructions"] == 6


def test_direct_unavailable_is_explicit_and_reference_has_no_probabilities():
    owner = site.SolarResource()
    window = owner.prepare(**inputs(direct=None))
    assert {x.sun.fallback for x in window.intervals} == {"native_direct_unavailable"}
    assert window.reference()["calibration_qualified"] is False
    assert all(p.total > 0 for p in owner.project(window, GLASS, guard=check))


def test_grazing_rear_and_night_projection():
    south = Plane(180., 90.)
    assert transpose(Irradiance(500., 1000., 0.), 30., 0., south).beam == 0
    assert transpose(Irradiance(0., 0., 0.), -1., 100., south).total == 0
    with pytest.raises(ValueError):
        transpose(Irradiance(500., 1000., 0.), -1., 100., south)


def test_resource_and_existing_graph_share_the_same_limits(monkeypatch):
    import household.forecast_graph as graph
    cache = graph.NumericalCache()
    owner = site.SolarResource.for_cache(cache)
    assert owner is site.SolarResource.for_cache(cache)
    cache["earlier"] = b"already evaluated"
    args = inputs(hours=1)
    with monkeypatch.context() as patch:
        patch.setattr(graph, "MAX_NUMERICAL_CACHE_ENTRIES", 3)
        with pytest.raises(graph.NumericalCacheExhausted):
            owner.prepare(**args)
    assert cache.component_entries == 2
    window = owner.prepare(**args)
    assert cache.component_entries == 3
    with monkeypatch.context() as patch:
        patch.setattr(graph, "MAX_NUMERICAL_CACHE_BYTES", cache.component_bytes+len(cache["earlier"]))
        with pytest.raises(graph.NumericalCacheExhausted):
            owner.project(window, GLASS, guard=check)
        with pytest.raises(graph.NumericalCacheExhausted):
            graph._check_cache_capacity(cache, added_bytes=1)
    assert owner.counts()["transpositions"] == 0
